# Load libraries
import hashlib
import logging
import os

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.utils import utcnow
from backend.models.character import Character, FicCharacter
from backend.models.dialogue import ChapterNlpStatus, DialogueAttribution, GenderedVoiceConfig
from backend.models.fic import Chapter, Fic

logger = logging.getLogger(__name__)

_processing_chapter_ids: set[int] = set()


# Runs NLP dialogue detection on a chapter and stores attributions
async def process_chapter_dialogue(
    db: AsyncSession,
    chapter_id: int,
    force: bool = False,
) -> dict:
    logger.info("Dialogue processing started for chapter %d", chapter_id)
    result = await db.execute(
        select(ChapterNlpStatus).where(ChapterNlpStatus.chapter_id == chapter_id)
    )
    status_row = result.scalar_one_or_none()

    if status_row and status_row.status == "complete" and not force:
        return {"status": "complete", "chapter_id": chapter_id}

    if status_row and status_row.status == "processing":
        return {"status": "processing", "chapter_id": chapter_id}

    if chapter_id in _processing_chapter_ids:
        return {"status": "processing", "chapter_id": chapter_id}

    ch_result = await db.execute(select(Chapter).where(Chapter.id == chapter_id))
    chapter = ch_result.scalar_one_or_none()

    if chapter is None or not chapter.html_path:
        return {"status": "failed", "chapter_id": chapter_id, "error": "Chapter not found or has no content"}

    if not os.path.exists(chapter.html_path):
        return {"status": "failed", "chapter_id": chapter_id, "error": "Chapter HTML file not found on disk"}

    if status_row is None:
        status_row = ChapterNlpStatus(chapter_id=chapter_id, status="processing")
        db.add(status_row)

    else:
        status_row.status = "processing"
        status_row.error_message = None

    await db.commit()
    _processing_chapter_ids.add(chapter_id)

    try:
        with open(chapter.html_path, "r", encoding="utf-8") as f:
            html_content = f.read()

        from backend.tts.edge_tts_engine import extract_paragraph_texts

        paragraphs = extract_paragraph_texts(html_content)

        if not paragraphs:
            status_row.status = "complete"
            status_row.processed_at = utcnow()
            await db.commit()
            return {"status": "complete", "chapter_id": chapter_id, "paragraph_count": 0}

        fic_result = await db.execute(select(Chapter).where(Chapter.id == chapter_id))
        ch = fic_result.scalar_one_or_none()
        fic_id = ch.fic_id if ch else None

        characters = []

        if fic_id:
            char_result = await db.execute(
                select(Character)
                .join(FicCharacter, FicCharacter.character_id == Character.id)
                .where(FicCharacter.fic_id == fic_id)
            )
            chars = char_result.scalars().all()
            characters = [{"id": c.id, "name": c.name, "gender": c.gender} for c in chars]

        from backend.tts.dialogue_detector import get_detector, load_speaker_aliases

        load_speaker_aliases()
        detector = get_detector()
        engine_name = type(detector).__name__.replace("Detector", "").lower()
        attributions = await detector.detect(paragraphs, characters)
        status_row.engine = engine_name

        manual_edits: dict[int, DialogueAttribution] = {}

        if force:
            existing = await db.execute(
                select(DialogueAttribution).where(
                    DialogueAttribution.chapter_id == chapter_id,
                    DialogueAttribution.is_manual_edit == True,  # noqa: E712
                )
            )

            for row in existing.scalars().all():
                manual_edits[row.paragraph_index] = row

        await db.execute(
            delete(DialogueAttribution).where(
                DialogueAttribution.chapter_id == chapter_id,
                DialogueAttribution.is_manual_edit == False,  # noqa: E712
            )
        )

        if not force:
            await db.execute(
                delete(DialogueAttribution).where(
                    DialogueAttribution.chapter_id == chapter_id
                )
            )

        if force and manual_edits:
            char_map = {c["id"]: c for c in characters}

            for row in manual_edits.values():
                if row.character_id and row.character_id in char_map:
                    gender = (char_map[row.character_id].get("gender") or "").lower()

                    if gender == "male" and row.segment_type != "narration":
                        row.segment_type = "male_dialogue"
                        
                    elif gender == "female" and row.segment_type != "narration":
                        row.segment_type = "female_dialogue"

        for attr in attributions:
            if force and attr.paragraph_index in manual_edits:
                continue

            matched_char = None

            if attr.speaker_name and characters:
                from backend.tts.dialogue_detector import _match_speaker_to_character

                matched_char = _match_speaker_to_character(attr.speaker_name, characters)

            row = DialogueAttribution(
                chapter_id=chapter_id,
                paragraph_index=attr.paragraph_index,
                segment_type=attr.segment_type,
                speaker_name=attr.speaker_name,
                character_id=matched_char["id"] if matched_char else None,
                is_manual_edit=False,
            )
            db.add(row)

        status_row.status = "complete"
        status_row.processed_at = utcnow()
        await db.commit()

        dialogue_count = sum(1 for a in attributions if a.segment_type != "narration")

        from backend.services.system_log_service import create_log
        await create_log(
            db, "success", "dialogue",
            f"Dialogue processing complete: chapter={chapter_id}, {len(attributions)} paragraphs, {dialogue_count} dialogue",
        )
        await db.commit()

        return {
            "status": "complete",
            "chapter_id": chapter_id,
            "paragraph_count": len(attributions),
            "dialogue_count": dialogue_count,
        }

    except Exception as e:
        logger.exception("Dialogue processing failed for chapter %d", chapter_id)
        status_row.status = "failed"
        status_row.error_message = str(e)[:500]
        from backend.services.system_log_service import create_log
        await create_log(db, "error", "dialogue", f"Dialogue processing failed: chapter={chapter_id}: {str(e)[:200]}")
        await db.commit()
        return {"status": "failed", "chapter_id": chapter_id, "error": str(e)[:500]}

    finally:
        _processing_chapter_ids.discard(chapter_id)


# Processes dialogue attribution for all chapters in a fic
async def process_fic_dialogue(
    db: AsyncSession,
    fic_id: int,
    force: bool = False,
) -> dict:
    result = await db.execute(
        select(Chapter).where(Chapter.fic_id == fic_id).order_by(Chapter.chapter_number)
    )
    chapters = result.scalars().all()

    results = []

    for chapter in chapters:
        r = await process_chapter_dialogue(db, chapter.id, force=force)
        results.append(r)

    return {
        "fic_id": fic_id,
        "total_chapters": len(chapters),
        "processed": sum(1 for r in results if r["status"] == "complete"),
        "failed": sum(1 for r in results if r["status"] == "failed"),
    }


# Returns all dialogue attributions for a chapter
async def get_chapter_attributions(
    db: AsyncSession,
    chapter_id: int,
) -> list[dict]:
    result = await db.execute(
        select(DialogueAttribution)
        .where(DialogueAttribution.chapter_id == chapter_id)
        .order_by(DialogueAttribution.paragraph_index)
    )
    rows = result.scalars().all()

    return [
        {
            "paragraph_index": r.paragraph_index,
            "segment_type": r.segment_type,
            "speaker_name": r.speaker_name,
            "character_id": r.character_id,
            "is_manual_edit": r.is_manual_edit,
        }
        for r in rows
    ]


# Updates or creates a manual attribution override for a paragraph
async def update_paragraph_attribution(
    db: AsyncSession,
    chapter_id: int,
    paragraph_index: int,
    segment_type: str,
    speaker_name: str | None = None,
    character_id: int | None = None,
) -> dict:
    result = await db.execute(
        select(DialogueAttribution).where(
            DialogueAttribution.chapter_id == chapter_id,
            DialogueAttribution.paragraph_index == paragraph_index,
        )
    )
    row = result.scalar_one_or_none()

    if row is None:
        row = DialogueAttribution(
            chapter_id=chapter_id,
            paragraph_index=paragraph_index,
            segment_type=segment_type,
            speaker_name=speaker_name,
            character_id=character_id,
            is_manual_edit=True,
        )
        db.add(row)

    else:
        row.segment_type = segment_type
        row.speaker_name = speaker_name
        row.character_id = character_id
        row.is_manual_edit = True

    await db.flush()

    return {
        "paragraph_index": row.paragraph_index,
        "segment_type": row.segment_type,
        "speaker_name": row.speaker_name,
        "character_id": row.character_id,
        "is_manual_edit": row.is_manual_edit,
    }


# Applies multiple attribution updates to a chapter in one batch
async def bulk_update_attributions(
    db: AsyncSession,
    chapter_id: int,
    updates: list[dict],
) -> dict:
    updated = 0

    for upd in updates:
        await update_paragraph_attribution(
            db,
            chapter_id=chapter_id,
            paragraph_index=upd["paragraph_index"],
            segment_type=upd["segment_type"],
            speaker_name=upd.get("speaker_name"),
            character_id=upd.get("character_id"),
        )
        updated += 1

    await db.flush()
    return {"updated": updated}


# Returns the NLP processing status for a chapter
async def get_chapter_nlp_status(
    db: AsyncSession,
    chapter_id: int,
) -> dict | None:
    result = await db.execute(
        select(ChapterNlpStatus).where(ChapterNlpStatus.chapter_id == chapter_id)
    )
    row = result.scalar_one_or_none()

    if row is None:
        return None

    return {
        "chapter_id": row.chapter_id,
        "status": row.status,
        "engine": row.engine,
        "error_message": row.error_message,
        "processed_at": row.processed_at.isoformat() if row.processed_at else None,
    }


# Returns the gendered voice configuration for a fic or the global default
async def get_voice_config(
    db: AsyncSession,
    fic_id: int | None = None,
) -> dict:
    if fic_id is not None:
        result = await db.execute(
            select(GenderedVoiceConfig).where(GenderedVoiceConfig.fic_id == fic_id)
        )
        config = result.scalar_one_or_none()

        if config is not None:
            return _voice_config_to_dict(config)

    result = await db.execute(
        select(GenderedVoiceConfig).where(GenderedVoiceConfig.fic_id == None)  # noqa: E711
    )
    config = result.scalar_one_or_none()

    if config is None:
        return {
            "fic_id": None,
            "narrator_voice": "en-US-AriaNeural",
            "male_voice": "en-US-GuyNeural",
            "female_voice": "en-US-JennyNeural",
            "unknown_voice": None,
        }

    return _voice_config_to_dict(config)


# Updates the gendered voice configuration for a fic or the global default
async def update_voice_config(
    db: AsyncSession,
    fic_id: int | None = None,
    narrator_voice: str | None = None,
    male_voice: str | None = None,
    female_voice: str | None = None,
    unknown_voice: str | None = None,
) -> dict:
    if fic_id is not None:
        result = await db.execute(
            select(GenderedVoiceConfig).where(GenderedVoiceConfig.fic_id == fic_id)
        )

    else:
        result = await db.execute(
            select(GenderedVoiceConfig).where(GenderedVoiceConfig.fic_id == None)  # noqa: E711
        )

    config = result.scalar_one_or_none()

    if config is None:
        defaults = await get_voice_config(db)
        config = GenderedVoiceConfig(
            fic_id=fic_id,
            narrator_voice=narrator_voice or defaults["narrator_voice"],
            male_voice=male_voice or defaults["male_voice"],
            female_voice=female_voice or defaults["female_voice"],
            unknown_voice=unknown_voice,
        )
        db.add(config)

    else:
        if narrator_voice is not None:
            config.narrator_voice = narrator_voice

        if male_voice is not None:
            config.male_voice = male_voice

        if female_voice is not None:
            config.female_voice = female_voice

        if unknown_voice is not None:
            config.unknown_voice = unknown_voice
            
        config.updated_at = utcnow()

    await db.flush()
    return _voice_config_to_dict(config)


# Computes a hash of the gendered voice config for cache invalidation
def compute_voice_config_hash(config: dict) -> str:
    parts = f"{config['narrator_voice']}|{config['male_voice']}|{config['female_voice']}"
    return hashlib.sha256(parts.encode()).hexdigest()


# Computes a hash of voice config plus character assignments for cache invalidation
async def compute_character_voice_config_hash(db: AsyncSession, fic_id: int) -> str:
    config = await get_voice_config(db, fic_id)
    parts = f"{config['narrator_voice']}|{config['male_voice']}|{config['female_voice']}"

    from backend.services.voice_profile_service import get_character_voice_assignments
    assignments = await get_character_voice_assignments(db, fic_id=fic_id)

    for a in sorted(assignments, key=lambda x: x["character_id"]):
        if a["voice_profile_id"]:
            parts += f"|{a['character_id']}:{a['voice_profile_id']}"

    return hashlib.sha256(parts.encode()).hexdigest()


# Converts a gendered voice config to a serialisable dictionary
def _voice_config_to_dict(config: GenderedVoiceConfig) -> dict:
    return {
        "fic_id": config.fic_id,
        "narrator_voice": config.narrator_voice,
        "male_voice": config.male_voice,
        "female_voice": config.female_voice,
        "unknown_voice": config.unknown_voice,
    }
