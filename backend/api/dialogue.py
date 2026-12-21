# Load libraries
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.dependencies import get_current_user
from backend.core.database import get_db
from backend.models.user import User

router = APIRouter(prefix="/api/dialogue", tags=["dialogue"])


# Request body for updating a single paragraph attribution
class AttributionUpdate(BaseModel):
    segment_type: str
    speaker_name: str | None = None
    character_id: int | None = None


# Request body for bulk-updating multiple paragraph attributions
class BulkAttributionUpdate(BaseModel):
    updates: list[dict]


# Request body for assigning a voice profile to a character
class VoiceAssignmentRequest(BaseModel):
    voice_profile_id: int


# Request body for mapping a speaker name to a character
class SpeakerAliasRequest(BaseModel):
    speaker_name: str
    character_id: int


# Runs NLP dialogue attribution for a single chapter
@router.post("/process/{chapter_id}")
async def process_chapter(
    chapter_id: int,
    force: bool = False,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.dialogue_service import process_chapter_dialogue

    result = await process_chapter_dialogue(db, chapter_id, force=force)
    await db.commit()
    return result


# Runs NLP dialogue attribution for all chapters in a fic
@router.post("/process/fic/{fic_id}")
async def process_fic(
    fic_id: int,
    force: bool = False,
    background_tasks: BackgroundTasks = None,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.dialogue_service import process_fic_dialogue

    result = await process_fic_dialogue(db, fic_id, force=force)
    await db.commit()
    return result


# Returns dialogue attributions for a chapter
@router.get("/attributions/{chapter_id}")
async def get_attributions(
    chapter_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.dialogue_service import get_chapter_attributions

    return await get_chapter_attributions(db, chapter_id)


# Updates the attribution for a single paragraph
@router.patch("/attributions/{chapter_id}/{paragraph_index}")
async def update_attribution(
    chapter_id: int,
    paragraph_index: int,
    body: AttributionUpdate,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.dialogue_service import update_paragraph_attribution

    result = await update_paragraph_attribution(
        db,
        chapter_id=chapter_id,
        paragraph_index=paragraph_index,
        segment_type=body.segment_type,
        speaker_name=body.speaker_name,
        character_id=body.character_id,
    )
    await db.commit()
    return result


# Bulk-updates attributions for multiple paragraphs in a chapter
@router.patch("/attributions/{chapter_id}")
async def bulk_update(
    chapter_id: int,
    body: BulkAttributionUpdate,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.dialogue_service import bulk_update_attributions

    result = await bulk_update_attributions(db, chapter_id, body.updates)
    await db.commit()
    return result


# Returns the NLP processing status for a chapter
@router.get("/status/{chapter_id}")
async def get_nlp_status(
    chapter_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.dialogue_service import get_chapter_nlp_status

    result = await get_chapter_nlp_status(db, chapter_id)

    if result is None:
        return {"chapter_id": chapter_id, "status": "pending"}

    return result


# Returns all characters across all fics with their voice assignments
@router.get("/characters/all")
async def get_all_character_voices(
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.voice_profile_service import get_character_voice_assignments

    return await get_character_voice_assignments(db, fic_id=None)


# Returns characters in a fic with their voice assignments
@router.get("/characters/{fic_id}/voices")
async def get_fic_character_voices(
    fic_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.voice_profile_service import get_character_voice_assignments

    return await get_character_voice_assignments(db, fic_id=fic_id)


# Assigns a voice profile to a character
@router.post("/characters/{character_id}/voice")
async def assign_character_voice(
    character_id: int,
    body: VoiceAssignmentRequest,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.voice_profile_service import assign_voice_to_character

    result = await assign_voice_to_character(db, character_id, body.voice_profile_id)
    await db.commit()
    return result


# Removes the voice profile assignment from a character
@router.delete("/characters/{character_id}/voice")
async def remove_character_voice(
    character_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.voice_profile_service import remove_voice_assignment

    removed = await remove_voice_assignment(db, character_id)

    if not removed:
        raise HTTPException(status_code=404, detail="No voice assignment found for this character")

    await db.commit()
    return {"removed": True}


# Returns all speaker name to character mappings
@router.get("/speaker-aliases")
async def list_speaker_aliases(
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from sqlalchemy import select
    from backend.models.voice_profile import SpeakerNameAlias
    from backend.models.character import Character

    result = await db.execute(
        select(
            SpeakerNameAlias.id,
            SpeakerNameAlias.speaker_name,
            SpeakerNameAlias.character_id,
            Character.name.label("character_name"),
        )
        .join(Character, Character.id == SpeakerNameAlias.character_id)
        .order_by(SpeakerNameAlias.speaker_name)
    )

    return [
        {
            "id": row.id,
            "speaker_name": row.speaker_name,
            "character_id": row.character_id,
            "character_name": row.character_name,
        }
        for row in result.all()
    ]


# Creates or replaces a speaker name to character mapping
@router.post("/speaker-aliases")
async def create_speaker_alias(
    body: SpeakerAliasRequest,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from sqlalchemy import delete
    from backend.models.voice_profile import SpeakerNameAlias

    await db.execute(
        delete(SpeakerNameAlias).where(
            SpeakerNameAlias.speaker_name == body.speaker_name
        )
    )

    alias = SpeakerNameAlias(
        speaker_name=body.speaker_name,
        character_id=body.character_id,
    )
    db.add(alias)
    await db.commit()

    return {"speaker_name": body.speaker_name, "character_id": body.character_id}


# Deletes a speaker name alias by ID
@router.delete("/speaker-aliases/{alias_id}")
async def delete_speaker_alias(
    alias_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from sqlalchemy import select
    from backend.models.voice_profile import SpeakerNameAlias

    result = await db.execute(
        select(SpeakerNameAlias).where(SpeakerNameAlias.id == alias_id)
    )
    alias = result.scalar_one_or_none()

    if alias is None:
        raise HTTPException(status_code=404, detail="Alias not found")

    await db.delete(alias)
    await db.commit()
    return {"deleted": True}


# Returns speaker names in a chapter that have no character mapping
@router.get("/unresolved-speakers/{chapter_id}")
async def get_unresolved_speakers(
    chapter_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from sqlalchemy import select, distinct
    from backend.models.dialogue import DialogueAttribution

    result = await db.execute(
        select(distinct(DialogueAttribution.speaker_name))
        .where(
            DialogueAttribution.chapter_id == chapter_id,
            DialogueAttribution.character_id.is_(None),
            DialogueAttribution.speaker_name.isnot(None),
            DialogueAttribution.segment_type != "narration",
        )
    )

    seen: dict[str, str] = {}
    for (name,) in result.all():
        if name:
            key = name.lower().strip()
            if key not in seen:
                seen[key] = name

    return list(seen.values())
