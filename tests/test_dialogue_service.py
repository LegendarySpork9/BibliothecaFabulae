import os
import tempfile

import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from unittest.mock import patch

from backend.models.character import Character, FicCharacter
from backend.models.dialogue import (
    ChapterNlpStatus,
    DialogueAttribution,
    GenderedVoiceConfig,
)
from backend.models.fic import Chapter, Fic
from backend.models.settings import Settings
from backend.services.dialogue_service import (
    bulk_update_attributions,
    compute_voice_config_hash,
    get_chapter_attributions,
    get_chapter_nlp_status,
    get_voice_config,
    process_chapter_dialogue,
    update_paragraph_attribution,
    update_voice_config,
)


async def _setup_fic(db: AsyncSession) -> tuple[Fic, Chapter, str]:
    settings = Settings(
        id=1,
        storage_path=tempfile.mkdtemp(),
        setup_complete=True,
    )
    db.add(settings)
    await db.flush()

    fic = Fic(
        source_site="ao3",
        source_id="ds_1",
        source_url="https://example.com/1",
        title="Service Test",
        import_method="manual_url",
    )
    db.add(fic)
    await db.flush()

    html_dir = os.path.join(settings.storage_path, "fics_html", "ao3", "ds_1")
    os.makedirs(html_dir, exist_ok=True)
    html_path = os.path.join(html_dir, "chapter_001.html")
    with open(html_path, "w") as f:
        f.write("""<html><body>
<p>The morning was bright and clear.</p>
<p>"Good morning," said Clark.</p>
<p>"Good morning," Martha replied with a smile.</p>
<p>They sat down for breakfast.</p>
</body></html>""")

    chapter = Chapter(fic_id=fic.id, chapter_number=1, title="Ch1", html_path=html_path)
    db.add(chapter)
    await db.flush()

    clark = Character(name="Clark Kent", source_site="ao3", gender="Male")
    martha = Character(name="Martha Kent", source_site="ao3", gender="Female")
    db.add(clark)
    db.add(martha)
    await db.flush()

    db.add(FicCharacter(fic_id=fic.id, character_id=clark.id))
    db.add(FicCharacter(fic_id=fic.id, character_id=martha.id))
    await db.flush()

    return fic, chapter, settings.storage_path


# --- process_chapter_dialogue ---


@pytest.mark.asyncio
async def test_process_chapter_creates_attributions(db_session: AsyncSession):
    fic, chapter, _ = await _setup_fic(db_session)

    result = await process_chapter_dialogue(db_session, chapter.id)

    assert result["status"] == "complete"
    assert result["paragraph_count"] == 4

    attrs = await get_chapter_attributions(db_session, chapter.id)
    assert len(attrs) == 4


@pytest.mark.asyncio
async def test_process_chapter_creates_nlp_status(db_session: AsyncSession):
    fic, chapter, _ = await _setup_fic(db_session)

    await process_chapter_dialogue(db_session, chapter.id)

    status = await get_chapter_nlp_status(db_session, chapter.id)
    assert status is not None
    assert status["status"] == "complete"
    assert status["processed_at"] is not None


@pytest.mark.asyncio
async def test_process_chapter_skips_if_complete(db_session: AsyncSession):
    fic, chapter, _ = await _setup_fic(db_session)

    result1 = await process_chapter_dialogue(db_session, chapter.id)
    assert result1["status"] == "complete"

    result2 = await process_chapter_dialogue(db_session, chapter.id)
    assert result2["status"] == "complete"


@pytest.mark.asyncio
async def test_process_chapter_force_reprocesses(db_session: AsyncSession):
    fic, chapter, _ = await _setup_fic(db_session)

    await process_chapter_dialogue(db_session, chapter.id)
    result = await process_chapter_dialogue(db_session, chapter.id, force=True)
    assert result["status"] == "complete"


@pytest.mark.asyncio
async def test_process_chapter_preserves_manual_edits(db_session: AsyncSession):
    fic, chapter, _ = await _setup_fic(db_session)

    await process_chapter_dialogue(db_session, chapter.id)

    await update_paragraph_attribution(
        db_session, chapter.id, 0, "female_dialogue", speaker_name="Custom"
    )
    await db_session.flush()

    await process_chapter_dialogue(db_session, chapter.id, force=True)

    attrs = await get_chapter_attributions(db_session, chapter.id)
    manual = [a for a in attrs if a["is_manual_edit"]]
    assert len(manual) == 1
    assert manual[0]["paragraph_index"] == 0
    assert manual[0]["segment_type"] == "female_dialogue"


@pytest.mark.asyncio
async def test_process_chapter_missing_chapter(db_session: AsyncSession):
    result = await process_chapter_dialogue(db_session, 99999)
    assert result["status"] == "failed"


@pytest.mark.asyncio
async def test_process_chapter_no_html_path(db_session: AsyncSession):
    fic = Fic(
        source_site="ao3", source_id="ds_no_html",
        source_url="https://example.com/x", title="No HTML",
        import_method="manual_url",
    )
    db_session.add(fic)
    await db_session.flush()
    chapter = Chapter(fic_id=fic.id, chapter_number=1, title="Ch1")
    db_session.add(chapter)
    await db_session.flush()

    result = await process_chapter_dialogue(db_session, chapter.id)
    assert result["status"] == "failed"


# --- get_chapter_attributions ---


@pytest.mark.asyncio
async def test_get_attributions_empty(db_session: AsyncSession):
    attrs = await get_chapter_attributions(db_session, 99999)
    assert attrs == []


@pytest.mark.asyncio
async def test_get_attributions_ordered(db_session: AsyncSession):
    fic, chapter, _ = await _setup_fic(db_session)
    await process_chapter_dialogue(db_session, chapter.id)

    attrs = await get_chapter_attributions(db_session, chapter.id)
    indices = [a["paragraph_index"] for a in attrs]
    assert indices == sorted(indices)


# --- update_paragraph_attribution ---


@pytest.mark.asyncio
async def test_update_attribution_creates_if_missing(db_session: AsyncSession):
    fic, chapter, _ = await _setup_fic(db_session)

    result = await update_paragraph_attribution(
        db_session, chapter.id, 0, "male_dialogue", speaker_name="Clark"
    )

    assert result["segment_type"] == "male_dialogue"
    assert result["speaker_name"] == "Clark"
    assert result["is_manual_edit"] is True


@pytest.mark.asyncio
async def test_update_attribution_updates_existing(db_session: AsyncSession):
    fic, chapter, _ = await _setup_fic(db_session)
    await process_chapter_dialogue(db_session, chapter.id)

    result = await update_paragraph_attribution(
        db_session, chapter.id, 0, "female_dialogue"
    )

    assert result["segment_type"] == "female_dialogue"
    assert result["is_manual_edit"] is True


# --- bulk_update_attributions ---


@pytest.mark.asyncio
async def test_bulk_update(db_session: AsyncSession):
    fic, chapter, _ = await _setup_fic(db_session)
    await process_chapter_dialogue(db_session, chapter.id)

    result = await bulk_update_attributions(db_session, chapter.id, [
        {"paragraph_index": 0, "segment_type": "male_dialogue"},
        {"paragraph_index": 1, "segment_type": "female_dialogue"},
    ])

    assert result["updated"] == 2

    attrs = await get_chapter_attributions(db_session, chapter.id)
    manual = [a for a in attrs if a["is_manual_edit"]]
    assert len(manual) == 2


# --- get_chapter_nlp_status ---


@pytest.mark.asyncio
async def test_get_nlp_status_none(db_session: AsyncSession):
    result = await get_chapter_nlp_status(db_session, 99999)
    assert result is None


# --- voice config ---


@pytest.mark.asyncio
async def test_get_voice_config_default(db_session: AsyncSession):
    config = await get_voice_config(db_session)
    assert config["narrator_voice"] == "en-US-AriaNeural"
    assert config["male_voice"] == "en-US-GuyNeural"
    assert config["female_voice"] == "en-US-JennyNeural"
    assert config["fic_id"] is None


@pytest.mark.asyncio
async def test_get_voice_config_per_fic_fallback(db_session: AsyncSession):
    config = await get_voice_config(db_session, fic_id=999)
    assert config["fic_id"] is None


@pytest.mark.asyncio
async def test_update_voice_config_global(db_session: AsyncSession):
    result = await update_voice_config(
        db_session, narrator_voice="en-GB-RyanNeural"
    )
    assert result["narrator_voice"] == "en-GB-RyanNeural"
    assert result["male_voice"] == "en-US-GuyNeural"


@pytest.mark.asyncio
async def test_update_voice_config_per_fic(db_session: AsyncSession):
    fic, _, _ = await _setup_fic(db_session)

    result = await update_voice_config(
        db_session, fic_id=fic.id,
        narrator_voice="en-GB-RyanNeural",
        male_voice="en-GB-ThomasNeural",
        female_voice="en-GB-SoniaNeural",
    )
    assert result["fic_id"] == fic.id
    assert result["narrator_voice"] == "en-GB-RyanNeural"

    config = await get_voice_config(db_session, fic.id)
    assert config["narrator_voice"] == "en-GB-RyanNeural"


@pytest.mark.asyncio
async def test_update_voice_config_overrides_existing(db_session: AsyncSession):
    await update_voice_config(db_session, narrator_voice="voice-a")
    result = await update_voice_config(db_session, narrator_voice="voice-b")
    assert result["narrator_voice"] == "voice-b"


# --- compute_voice_config_hash ---


def test_compute_hash_deterministic():
    config = {"narrator_voice": "a", "male_voice": "b", "female_voice": "c"}
    h1 = compute_voice_config_hash(config)
    h2 = compute_voice_config_hash(config)
    assert h1 == h2
    assert len(h1) == 64


def test_compute_hash_different_configs():
    c1 = {"narrator_voice": "a", "male_voice": "b", "female_voice": "c"}
    c2 = {"narrator_voice": "x", "male_voice": "b", "female_voice": "c"}
    assert compute_voice_config_hash(c1) != compute_voice_config_hash(c2)
