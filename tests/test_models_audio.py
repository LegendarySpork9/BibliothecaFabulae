import pytest
from sqlalchemy.ext.asyncio import AsyncSession

import backend.models.audio  # noqa: F401
from backend.models.audio import AudioCache, AudioJob, AudioStorageConfig


@pytest.mark.asyncio
async def test_audio_job_create(db_session: AsyncSession):
    from backend.models.fic import Chapter, Fic

    fic = Fic(
        source_site="ao3",
        source_id="job_1",
        source_url="https://example.com/1",
        title="Job Test Fic",
        import_method="manual_url",
    )
    db_session.add(fic)
    await db_session.flush()

    chapter = Chapter(fic_id=fic.id, chapter_number=1, title="Ch1")
    db_session.add(chapter)
    await db_session.flush()

    job = AudioJob(
        fic_id=fic.id,
        chapter_id=chapter.id,
        voice_short_name="en-US-JennyNeural",
        audio_type="basic",
        status="queued",
    )
    db_session.add(job)
    await db_session.flush()

    assert job.id is not None
    assert job.fic_id == fic.id
    assert job.chapter_id == chapter.id
    assert job.voice_short_name == "en-US-JennyNeural"
    assert job.audio_type == "basic"
    assert job.status == "queued"
    assert job.completed_paragraphs == 0
    assert job.total_paragraphs is None
    assert job.status_message is None
    assert job.completed_at is None


@pytest.mark.asyncio
async def test_audio_job_status_update(db_session: AsyncSession):
    from backend.models.fic import Chapter, Fic

    fic = Fic(
        source_site="ao3",
        source_id="job_2",
        source_url="https://example.com/2",
        title="Job Status Fic",
        import_method="manual_url",
    )
    db_session.add(fic)
    await db_session.flush()

    chapter = Chapter(fic_id=fic.id, chapter_number=1, title="Ch1")
    db_session.add(chapter)
    await db_session.flush()

    job = AudioJob(
        fic_id=fic.id,
        chapter_id=chapter.id,
        voice_short_name="en-US-JennyNeural",
    )
    db_session.add(job)
    await db_session.flush()

    job.status = "generating"
    job.total_paragraphs = 10
    job.completed_paragraphs = 5
    job.status_message = "In progress"
    await db_session.flush()

    assert job.status == "generating"
    assert job.total_paragraphs == 10
    assert job.completed_paragraphs == 5
    assert job.status_message == "In progress"


@pytest.mark.asyncio
async def test_audio_cache_create(db_session: AsyncSession):
    from backend.models.fic import Chapter, Fic

    fic = Fic(
        source_site="ao3",
        source_id="cache_1",
        source_url="https://example.com/3",
        title="Cache Test Fic",
        import_method="manual_url",
    )
    db_session.add(fic)
    await db_session.flush()

    chapter = Chapter(fic_id=fic.id, chapter_number=1, title="Ch1")
    db_session.add(chapter)
    await db_session.flush()

    cache = AudioCache(
        fic_id=fic.id,
        chapter_id=chapter.id,
        audio_type="basic",
        voice_short_name="en-US-JennyNeural",
        paragraph_count=5,
        file_size_bytes=102400,
        directory_path="/storage/audio/1/1",
    )
    db_session.add(cache)
    await db_session.flush()

    assert cache.id is not None
    assert cache.fic_id == fic.id
    assert cache.chapter_id == chapter.id
    assert cache.audio_type == "basic"
    assert cache.voice_short_name == "en-US-JennyNeural"
    assert cache.paragraph_count == 5
    assert cache.file_size_bytes == 102400
    assert cache.directory_path == "/storage/audio/1/1"
    assert cache.is_favourite_fic is False
    assert cache.last_listened is None


@pytest.mark.asyncio
async def test_audio_cache_defaults(db_session: AsyncSession):
    from backend.models.fic import Chapter, Fic

    fic = Fic(
        source_site="ao3",
        source_id="cache_2",
        source_url="https://example.com/4",
        title="Defaults Fic",
        import_method="manual_url",
    )
    db_session.add(fic)
    await db_session.flush()

    chapter = Chapter(fic_id=fic.id, chapter_number=1, title="Ch1")
    db_session.add(chapter)
    await db_session.flush()

    cache = AudioCache(
        fic_id=fic.id,
        chapter_id=chapter.id,
        voice_short_name="en-US-GuyNeural",
        paragraph_count=3,
        directory_path="/storage/audio/2/1",
    )
    db_session.add(cache)
    await db_session.flush()

    assert cache.audio_type == "basic"
    assert cache.file_size_bytes == 0
    assert cache.is_favourite_fic is False


@pytest.mark.asyncio
async def test_audio_storage_config_create(db_session: AsyncSession):
    config = AudioStorageConfig(id=1)
    db_session.add(config)
    await db_session.flush()

    assert config.id == 1
    assert config.max_budget_mb == 5000
    assert config.cache_ttl_days == 7
    assert config.favourite_retention_permanent is True


@pytest.mark.asyncio
async def test_audio_storage_config_custom_values(db_session: AsyncSession):
    config = AudioStorageConfig(
        id=1,
        max_budget_mb=2000,
        cache_ttl_days=14,
        favourite_retention_permanent=False,
    )
    db_session.add(config)
    await db_session.flush()

    assert config.max_budget_mb == 2000
    assert config.cache_ttl_days == 14
    assert config.favourite_retention_permanent is False


@pytest.mark.asyncio
async def test_audio_job_fic_id_stored_correctly(db_session: AsyncSession):
    from backend.models.fic import Chapter, Fic

    fic = Fic(
        source_site="ao3",
        source_id="cascade_1",
        source_url="https://example.com/5",
        title="FK Fic",
        import_method="manual_url",
    )
    db_session.add(fic)
    await db_session.flush()

    chapter = Chapter(fic_id=fic.id, chapter_number=1, title="Ch1")
    db_session.add(chapter)
    await db_session.flush()

    job = AudioJob(
        fic_id=fic.id,
        chapter_id=chapter.id,
        voice_short_name="en-US-JennyNeural",
    )
    db_session.add(job)
    await db_session.flush()

    assert job.fic_id == fic.id
    assert job.chapter_id == chapter.id


@pytest.mark.asyncio
async def test_audio_cache_fic_and_chapter_ids_stored(db_session: AsyncSession):
    from backend.models.fic import Chapter, Fic

    fic = Fic(
        source_site="ao3",
        source_id="cascade_2",
        source_url="https://example.com/6",
        title="FK Cache Fic",
        import_method="manual_url",
    )
    db_session.add(fic)
    await db_session.flush()

    chapter = Chapter(fic_id=fic.id, chapter_number=1, title="Ch1")
    db_session.add(chapter)
    await db_session.flush()

    cache = AudioCache(
        fic_id=fic.id,
        chapter_id=chapter.id,
        voice_short_name="en-US-JennyNeural",
        paragraph_count=2,
        directory_path="/tmp/audio",
    )
    db_session.add(cache)
    await db_session.flush()

    assert cache.fic_id == fic.id
    assert cache.chapter_id == chapter.id
