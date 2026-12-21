import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.audio import AudioJob
from backend.models.fic import Chapter, Fic
from backend.models.gpu_config import GPUJobQueue
from backend.services.gpu_service import (
    check_gpu_health,
    get_gpu_config,
    get_gpu_queue_list,
    get_pending_gpu_jobs,
    is_character_voice_enabled,
    is_gpu_available,
    queue_gpu_job,
    update_gpu_config,
)


async def _make_fic(db: AsyncSession) -> Fic:
    fic = Fic(
        source_site="ao3",
        source_id="gpu_test_1",
        source_url="https://example.com/gpu_test_1",
        title="GPU Test Fic",
        import_method="manual_url",
    )
    db.add(fic)
    await db.flush()
    return fic


async def _make_chapter(db: AsyncSession, fic_id: int) -> Chapter:
    chapter = Chapter(fic_id=fic_id, chapter_number=1, title="Ch1")
    db.add(chapter)
    await db.flush()
    return chapter


async def _make_audio_job(db: AsyncSession, fic_id: int, chapter_id: int) -> AudioJob:
    job = AudioJob(
        fic_id=fic_id,
        chapter_id=chapter_id,
        voice_short_name="en-US-JennyNeural",
        status="queued",
    )
    db.add(job)
    await db.flush()
    return job


@pytest.mark.asyncio
async def test_get_gpu_config_returns_default(db_session: AsyncSession):
    config = await get_gpu_config(db_session)

    assert config["mode"] == "disabled"
    assert config["worker_url"] is None
    assert config["api_key"] is None
    assert config["last_health_check"] is None
    assert config["last_health_status"] is None


@pytest.mark.asyncio
async def test_update_gpu_config_changes_mode(db_session: AsyncSession):
    result = await update_gpu_config(db_session, mode="local_cpu")

    assert result["mode"] == "local_cpu"


@pytest.mark.asyncio
async def test_update_gpu_config_changes_worker_url(db_session: AsyncSession):
    result = await update_gpu_config(
        db_session, mode="remote_gpu", worker_url="http://gpu:8080"
    )

    assert result["mode"] == "remote_gpu"
    assert result["worker_url"] == "http://gpu:8080"


@pytest.mark.asyncio
async def test_update_gpu_config_rejects_invalid_mode(db_session: AsyncSession):
    with pytest.raises(ValueError, match="Invalid mode"):
        await update_gpu_config(db_session, mode="turbo")


@pytest.mark.asyncio
async def test_is_character_voice_enabled_local_cpu(db_session: AsyncSession):
    await update_gpu_config(db_session, mode="local_cpu")

    assert await is_character_voice_enabled(db_session) is True


@pytest.mark.asyncio
async def test_is_character_voice_enabled_remote_gpu(db_session: AsyncSession):
    await update_gpu_config(db_session, mode="remote_gpu")

    assert await is_character_voice_enabled(db_session) is True


@pytest.mark.asyncio
async def test_is_character_voice_enabled_disabled(db_session: AsyncSession):
    assert await is_character_voice_enabled(db_session) is False


@pytest.mark.asyncio
async def test_is_gpu_available_local_cpu(db_session: AsyncSession):
    await update_gpu_config(db_session, mode="local_cpu")

    assert await is_gpu_available(db_session) is True


@pytest.mark.asyncio
async def test_is_gpu_available_disabled(db_session: AsyncSession):
    assert await is_gpu_available(db_session) is False


@pytest.mark.asyncio
async def test_check_gpu_health_disabled(db_session: AsyncSession):
    result = await check_gpu_health(db_session)

    assert result["status"] == "disabled"
    assert result["mode"] == "disabled"


@pytest.mark.asyncio
async def test_check_gpu_health_local_cpu(db_session: AsyncSession):
    await update_gpu_config(db_session, mode="local_cpu")

    result = await check_gpu_health(db_session)

    assert result["status"] == "online"
    assert result["mode"] == "local_cpu"


@pytest.mark.asyncio
async def test_queue_gpu_job_creates_entry(db_session: AsyncSession):
    fic = await _make_fic(db_session)
    chapter = await _make_chapter(db_session, fic.id)
    audio_job = await _make_audio_job(db_session, fic.id, chapter.id)

    queue_id = await queue_gpu_job(
        db_session,
        audio_job_id=audio_job.id,
        fic_id=fic.id,
        chapter_id=chapter.id,
        voice_profiles_needed=[1, 2],
    )

    assert queue_id is not None
    assert isinstance(queue_id, int)


@pytest.mark.asyncio
async def test_get_pending_gpu_jobs_returns_queued(db_session: AsyncSession):
    fic = await _make_fic(db_session)
    chapter = await _make_chapter(db_session, fic.id)
    audio_job = await _make_audio_job(db_session, fic.id, chapter.id)

    await queue_gpu_job(
        db_session,
        audio_job_id=audio_job.id,
        fic_id=fic.id,
        chapter_id=chapter.id,
        voice_profiles_needed=[1],
    )

    pending = await get_pending_gpu_jobs(db_session)

    assert len(pending) == 1
    assert pending[0]["status"] == "queued"
    assert pending[0]["fic_id"] == fic.id


@pytest.mark.asyncio
async def test_get_pending_gpu_jobs_excludes_completed(db_session: AsyncSession):
    fic = await _make_fic(db_session)
    chapter = await _make_chapter(db_session, fic.id)
    audio_job = await _make_audio_job(db_session, fic.id, chapter.id)

    await queue_gpu_job(
        db_session,
        audio_job_id=audio_job.id,
        fic_id=fic.id,
        chapter_id=chapter.id,
        voice_profiles_needed=[1],
    )

    from sqlalchemy import select

    result = await db_session.execute(select(GPUJobQueue))
    entry = result.scalar_one()
    entry.status = "complete"
    await db_session.flush()

    pending = await get_pending_gpu_jobs(db_session)

    assert len(pending) == 0


@pytest.mark.asyncio
async def test_get_gpu_queue_list_returns_all(db_session: AsyncSession):
    fic = await _make_fic(db_session)
    chapter = await _make_chapter(db_session, fic.id)
    job1 = await _make_audio_job(db_session, fic.id, chapter.id)
    job2 = AudioJob(
        fic_id=fic.id,
        chapter_id=chapter.id,
        voice_short_name="en-US-GuyNeural",
        status="queued",
    )
    db_session.add(job2)
    await db_session.flush()

    await queue_gpu_job(
        db_session,
        audio_job_id=job1.id,
        fic_id=fic.id,
        chapter_id=chapter.id,
        voice_profiles_needed=[1],
    )
    await queue_gpu_job(
        db_session,
        audio_job_id=job2.id,
        fic_id=fic.id,
        chapter_id=chapter.id,
        voice_profiles_needed=[2],
    )

    from sqlalchemy import select

    result = await db_session.execute(select(GPUJobQueue))
    entries = result.scalars().all()
    entries[1].status = "complete"
    await db_session.flush()

    queue_list = await get_gpu_queue_list(db_session)

    assert len(queue_list) == 2
    statuses = {e["status"] for e in queue_list}
    assert "queued" in statuses
    assert "complete" in statuses
