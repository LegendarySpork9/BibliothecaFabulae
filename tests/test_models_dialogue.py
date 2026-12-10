import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.audio import AudioCache
from backend.models.character import Character
from backend.models.dialogue import (
    ChapterNlpStatus,
    DialogueAttribution,
    GenderedVoiceConfig,
)
from backend.models.fic import Chapter, Fic


async def _make_fic_and_chapter(db: AsyncSession) -> tuple:
    fic = Fic(
        source_site="ao3",
        source_id="dial_1",
        source_url="https://example.com/1",
        title="Dialogue Test",
        import_method="manual_url",
    )
    db.add(fic)
    await db.flush()
    chapter = Chapter(fic_id=fic.id, chapter_number=1, title="Ch1")
    db.add(chapter)
    await db.flush()
    return fic, chapter


@pytest.mark.asyncio
async def test_dialogue_attribution_create(db_session: AsyncSession):
    fic, chapter = await _make_fic_and_chapter(db_session)

    attr = DialogueAttribution(
        chapter_id=chapter.id,
        paragraph_index=0,
        segment_type="male_dialogue",
        speaker_name="Clark Kent",
        is_manual_edit=False,
    )
    db_session.add(attr)
    await db_session.flush()

    assert attr.id is not None
    assert attr.segment_type == "male_dialogue"
    assert attr.speaker_name == "Clark Kent"
    assert attr.is_manual_edit is False


@pytest.mark.asyncio
async def test_dialogue_attribution_unique_constraint(db_session: AsyncSession):
    fic, chapter = await _make_fic_and_chapter(db_session)

    attr1 = DialogueAttribution(
        chapter_id=chapter.id, paragraph_index=0, segment_type="narration"
    )
    db_session.add(attr1)
    await db_session.flush()

    attr2 = DialogueAttribution(
        chapter_id=chapter.id, paragraph_index=0, segment_type="male_dialogue"
    )
    db_session.add(attr2)

    with pytest.raises(Exception):
        await db_session.flush()


@pytest.mark.asyncio
async def test_dialogue_attribution_with_character(db_session: AsyncSession):
    fic, chapter = await _make_fic_and_chapter(db_session)
    char = Character(name="Clark Kent", source_site="ao3", gender="Male")
    db_session.add(char)
    await db_session.flush()

    attr = DialogueAttribution(
        chapter_id=chapter.id,
        paragraph_index=0,
        segment_type="male_dialogue",
        character_id=char.id,
    )
    db_session.add(attr)
    await db_session.flush()

    assert attr.character_id == char.id


@pytest.mark.asyncio
async def test_chapter_nlp_status_create(db_session: AsyncSession):
    fic, chapter = await _make_fic_and_chapter(db_session)

    status = ChapterNlpStatus(
        chapter_id=chapter.id, status="complete", engine="heuristic"
    )
    db_session.add(status)
    await db_session.flush()

    assert status.id is not None
    assert status.status == "complete"
    assert status.engine == "heuristic"
    assert status.error_message is None


@pytest.mark.asyncio
async def test_chapter_nlp_status_defaults(db_session: AsyncSession):
    fic, chapter = await _make_fic_and_chapter(db_session)

    status = ChapterNlpStatus(chapter_id=chapter.id)
    db_session.add(status)
    await db_session.flush()

    assert status.status == "pending"
    assert status.engine == "heuristic"


@pytest.mark.asyncio
async def test_gendered_voice_config_global(db_session: AsyncSession):
    config = GenderedVoiceConfig(
        fic_id=None,
        narrator_voice="en-US-AriaNeural",
        male_voice="en-US-GuyNeural",
        female_voice="en-US-JennyNeural",
    )
    db_session.add(config)
    await db_session.flush()

    assert config.id is not None
    assert config.fic_id is None
    assert config.narrator_voice == "en-US-AriaNeural"
    assert config.unknown_voice is None


@pytest.mark.asyncio
async def test_gendered_voice_config_per_fic(db_session: AsyncSession):
    fic, _ = await _make_fic_and_chapter(db_session)

    config = GenderedVoiceConfig(
        fic_id=fic.id,
        narrator_voice="en-GB-RyanNeural",
        male_voice="en-GB-ThomasNeural",
        female_voice="en-GB-SoniaNeural",
        unknown_voice="en-US-AriaNeural",
    )
    db_session.add(config)
    await db_session.flush()

    assert config.fic_id == fic.id
    assert config.unknown_voice == "en-US-AriaNeural"


@pytest.mark.asyncio
async def test_audio_cache_voice_config_hash(db_session: AsyncSession):
    fic, chapter = await _make_fic_and_chapter(db_session)

    cache = AudioCache(
        fic_id=fic.id,
        chapter_id=chapter.id,
        audio_type="gendered",
        voice_short_name="en-US-AriaNeural",
        paragraph_count=10,
        file_size_bytes=1024,
        directory_path="/tmp/audio",
        voice_config_hash="abc123def456",
    )
    db_session.add(cache)
    await db_session.flush()

    assert cache.voice_config_hash == "abc123def456"


@pytest.mark.asyncio
async def test_audio_cache_voice_config_hash_nullable(db_session: AsyncSession):
    fic, chapter = await _make_fic_and_chapter(db_session)

    cache = AudioCache(
        fic_id=fic.id,
        chapter_id=chapter.id,
        audio_type="basic",
        voice_short_name="en-US-AriaNeural",
        paragraph_count=10,
        file_size_bytes=1024,
        directory_path="/tmp/audio",
    )
    db_session.add(cache)
    await db_session.flush()

    assert cache.voice_config_hash is None
