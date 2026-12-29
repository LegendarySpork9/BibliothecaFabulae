import os
import tempfile
from datetime import timedelta
from unittest.mock import patch

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

import backend.models.audio  # noqa: F401
from backend.models.audio import AudioCache, AudioJob, AudioStorageConfig
from backend.models.fic import Chapter, Fic
from backend.models.settings import Settings
from backend.services.audio_service import (
    clear_all_audio_cache,
    delete_chapter_audio,
    delete_fic_audio,
    enforce_storage_budget,
    get_audio_file_path,
    _get_audio_job_for_chapter,
    get_audio_job_status,
    _get_audio_storage_config,
    get_audio_storage_usage,
    get_cached_audio,
    get_cached_fics_summary,
    purge_expired_audio,
    start_audio_generation,
    update_audio_storage_config,
)


async def _make_fic(db: AsyncSession, source_id: str = "1", title: str = "Test Fic") -> Fic:
    fic = Fic(
        source_site="ao3",
        source_id=source_id,
        source_url=f"https://example.com/{source_id}",
        title=title,
        import_method="manual_url",
    )
    db.add(fic)
    await db.flush()
    return fic


async def _make_chapter(db: AsyncSession, fic_id: int, number: int = 1) -> Chapter:
    chapter = Chapter(fic_id=fic_id, chapter_number=number, title=f"Ch{number}")
    db.add(chapter)
    await db.flush()
    return chapter


async def _make_cache(
    db: AsyncSession,
    fic_id: int,
    chapter_id: int,
    directory_path: str,
    voice: str = "en-US-JennyNeural",
    file_size_bytes: int = 10240,
    is_favourite: bool = False,
) -> AudioCache:
    cache = AudioCache(
        fic_id=fic_id,
        chapter_id=chapter_id,
        voice_short_name=voice,
        paragraph_count=3,
        file_size_bytes=file_size_bytes,
        directory_path=directory_path,
        is_favourite_fic=is_favourite,
    )
    db.add(cache)
    await db.flush()
    return cache


# --- start_audio_generation ---


@pytest.mark.asyncio
async def test_start_audio_generation_creates_job(db_session: AsyncSession):
    fic = await _make_fic(db_session, "sag_1")
    chapter = await _make_chapter(db_session, fic.id)

    result = await start_audio_generation(
        db_session, fic.id, chapter.id, "en-US-JennyNeural"
    )

    assert result["status"] == "queued"
    assert "job_id" in result


@pytest.mark.asyncio
async def test_start_audio_generation_returns_existing_queued_job(db_session: AsyncSession):
    fic = await _make_fic(db_session, "sag_2")
    chapter = await _make_chapter(db_session, fic.id)

    first = await start_audio_generation(
        db_session, fic.id, chapter.id, "en-US-JennyNeural"
    )
    second = await start_audio_generation(
        db_session, fic.id, chapter.id, "en-US-JennyNeural"
    )

    assert second["status"] == "queued"
    assert second["job_id"] == first["job_id"]


@pytest.mark.asyncio
async def test_start_audio_generation_returns_cached(db_session: AsyncSession, tmp_path):
    fic = await _make_fic(db_session, "sag_3")
    chapter = await _make_chapter(db_session, fic.id)
    audio_dir = str(tmp_path / "audio")
    await _make_cache(db_session, fic.id, chapter.id, audio_dir, voice="en-US-JennyNeural")

    result = await start_audio_generation(
        db_session, fic.id, chapter.id, "en-US-JennyNeural"
    )

    assert result["status"] == "cached"
    assert "cache_id" in result


@pytest.mark.asyncio
async def test_start_audio_generation_different_voice_deletes_cache(
    db_session: AsyncSession, tmp_path
):
    fic = await _make_fic(db_session, "sag_4")
    chapter = await _make_chapter(db_session, fic.id)
    audio_dir = str(tmp_path / "audio")
    os.makedirs(audio_dir)
    await _make_cache(db_session, fic.id, chapter.id, audio_dir, voice="en-US-JennyNeural")

    result = await start_audio_generation(
        db_session, fic.id, chapter.id, "en-US-GuyNeural"
    )

    assert result["status"] == "queued"
    remaining = await get_cached_audio(db_session, fic.id, chapter.id, "basic")
    assert remaining is None


# --- get_audio_job_status ---


@pytest.mark.asyncio
async def test_get_audio_job_status_returns_dict(db_session: AsyncSession):
    fic = await _make_fic(db_session, "gjs_1")
    chapter = await _make_chapter(db_session, fic.id)

    result = await start_audio_generation(
        db_session, fic.id, chapter.id, "en-US-JennyNeural"
    )
    job_id = result["job_id"]

    status = await get_audio_job_status(db_session, job_id)

    assert status is not None
    assert status["id"] == job_id
    assert status["fic_id"] == fic.id
    assert status["chapter_id"] == chapter.id
    assert status["voice_short_name"] == "en-US-JennyNeural"
    assert status["status"] == "queued"
    assert status["completed_paragraphs"] == 0


@pytest.mark.asyncio
async def test_get_audio_job_status_missing_returns_none(db_session: AsyncSession):
    result = await get_audio_job_status(db_session, 99999)
    assert result is None


# --- _get_audio_job_for_chapter ---


@pytest.mark.asyncio
async def test__get_audio_job_for_chapter_returns_latest(db_session: AsyncSession):
    fic = await _make_fic(db_session, "gjfc_1")
    chapter = await _make_chapter(db_session, fic.id)

    await start_audio_generation(db_session, fic.id, chapter.id, "en-US-JennyNeural")
    result = await _get_audio_job_for_chapter(db_session, chapter.id)

    assert result is not None
    assert result["status"] == "queued"


@pytest.mark.asyncio
async def test__get_audio_job_for_chapter_missing_returns_none(db_session: AsyncSession):
    result = await _get_audio_job_for_chapter(db_session, 99999)
    assert result is None


# --- get_cached_audio ---


@pytest.mark.asyncio
async def test_get_cached_audio_returns_cache(db_session: AsyncSession, tmp_path):
    fic = await _make_fic(db_session, "gca_1")
    chapter = await _make_chapter(db_session, fic.id)
    audio_dir = str(tmp_path / "audio")
    await _make_cache(db_session, fic.id, chapter.id, audio_dir)

    result = await get_cached_audio(db_session, fic.id, chapter.id)

    assert result is not None
    assert result.fic_id == fic.id
    assert result.chapter_id == chapter.id


@pytest.mark.asyncio
async def test_get_cached_audio_returns_none_when_missing(db_session: AsyncSession):
    result = await get_cached_audio(db_session, 99999, 99999)
    assert result is None


@pytest.mark.asyncio
async def test_get_cached_audio_respects_audio_type(db_session: AsyncSession, tmp_path):
    fic = await _make_fic(db_session, "gca_2")
    chapter = await _make_chapter(db_session, fic.id)
    audio_dir = str(tmp_path / "audio")

    cache = AudioCache(
        fic_id=fic.id,
        chapter_id=chapter.id,
        audio_type="enhanced",
        voice_short_name="en-US-JennyNeural",
        paragraph_count=2,
        directory_path=audio_dir,
    )
    db_session.add(cache)
    await db_session.flush()

    assert await get_cached_audio(db_session, fic.id, chapter.id, "enhanced") is not None
    assert await get_cached_audio(db_session, fic.id, chapter.id, "basic") is None


# --- get_audio_file_path ---


@pytest.mark.asyncio
async def test_get_audio_file_path_returns_path(db_session: AsyncSession, tmp_path):
    fic = await _make_fic(db_session, "gafp_1")
    chapter = await _make_chapter(db_session, fic.id)
    audio_dir = str(tmp_path / "audio")
    os.makedirs(audio_dir)

    mp3_path = os.path.join(audio_dir, "p0000.mp3")
    with open(mp3_path, "wb") as f:
        f.write(b"\xff\xfb\x90\x00" + b"\x00" * 413)

    await _make_cache(db_session, fic.id, chapter.id, audio_dir)

    result = await get_audio_file_path(db_session, fic.id, chapter.id, 0)

    assert result == mp3_path


@pytest.mark.asyncio
async def test_get_audio_file_path_out_of_range_returns_none(
    db_session: AsyncSession, tmp_path
):
    fic = await _make_fic(db_session, "gafp_2")
    chapter = await _make_chapter(db_session, fic.id)
    audio_dir = str(tmp_path / "audio")
    await _make_cache(db_session, fic.id, chapter.id, audio_dir)

    result = await get_audio_file_path(db_session, fic.id, chapter.id, 999)
    assert result is None


@pytest.mark.asyncio
async def test_get_audio_file_path_negative_index_returns_none(
    db_session: AsyncSession, tmp_path
):
    fic = await _make_fic(db_session, "gafp_3")
    chapter = await _make_chapter(db_session, fic.id)
    audio_dir = str(tmp_path / "audio")
    await _make_cache(db_session, fic.id, chapter.id, audio_dir)

    result = await get_audio_file_path(db_session, fic.id, chapter.id, -1)
    assert result is None


@pytest.mark.asyncio
async def test_get_audio_file_path_missing_file_returns_none(
    db_session: AsyncSession, tmp_path
):
    fic = await _make_fic(db_session, "gafp_4")
    chapter = await _make_chapter(db_session, fic.id)
    audio_dir = str(tmp_path / "no_files")
    await _make_cache(db_session, fic.id, chapter.id, audio_dir)

    result = await get_audio_file_path(db_session, fic.id, chapter.id, 0)
    assert result is None


@pytest.mark.asyncio
async def test_get_audio_file_path_no_cache_returns_none(db_session: AsyncSession):
    result = await get_audio_file_path(db_session, 99999, 99999, 0)
    assert result is None


# --- delete_chapter_audio ---


@pytest.mark.asyncio
async def test_delete_chapter_audio_removes_cache_entry(
    db_session: AsyncSession, tmp_path
):
    fic = await _make_fic(db_session, "dca_1")
    chapter = await _make_chapter(db_session, fic.id)
    audio_dir = str(tmp_path / "audio_to_delete")
    os.makedirs(audio_dir)
    await _make_cache(db_session, fic.id, chapter.id, audio_dir)

    await delete_chapter_audio(db_session, fic.id, chapter.id)

    remaining = await get_cached_audio(db_session, fic.id, chapter.id)
    assert remaining is None


@pytest.mark.asyncio
async def test_delete_chapter_audio_removes_directory(
    db_session: AsyncSession, tmp_path
):
    fic = await _make_fic(db_session, "dca_2")
    chapter = await _make_chapter(db_session, fic.id)
    audio_dir = str(tmp_path / "del_dir")
    os.makedirs(audio_dir)
    with open(os.path.join(audio_dir, "p0000.mp3"), "wb") as f:
        f.write(b"\xff\xfb\x90\x00")
    await _make_cache(db_session, fic.id, chapter.id, audio_dir)

    await delete_chapter_audio(db_session, fic.id, chapter.id)

    assert not os.path.exists(audio_dir)


@pytest.mark.asyncio
async def test_delete_chapter_audio_no_op_when_not_cached(db_session: AsyncSession):
    fic = await _make_fic(db_session, "dca_3")
    chapter = await _make_chapter(db_session, fic.id)
    await delete_chapter_audio(db_session, fic.id, chapter.id)


# --- delete_fic_audio ---


@pytest.mark.asyncio
async def test_delete_fic_audio_removes_all_chapters(
    db_session: AsyncSession, tmp_path
):
    fic = await _make_fic(db_session, "dfa_1")
    ch1 = await _make_chapter(db_session, fic.id, 1)
    ch2 = await _make_chapter(db_session, fic.id, 2)
    dir1 = str(tmp_path / "ch1")
    dir2 = str(tmp_path / "ch2")
    os.makedirs(dir1)
    os.makedirs(dir2)
    await _make_cache(db_session, fic.id, ch1.id, dir1)
    await _make_cache(db_session, fic.id, ch2.id, dir2)

    deleted = await delete_fic_audio(db_session, fic.id)

    assert deleted == 2
    assert await get_cached_audio(db_session, fic.id, ch1.id) is None
    assert await get_cached_audio(db_session, fic.id, ch2.id) is None


@pytest.mark.asyncio
async def test_delete_fic_audio_returns_zero_when_nothing_cached(
    db_session: AsyncSession,
):
    fic = await _make_fic(db_session, "dfa_2")
    deleted = await delete_fic_audio(db_session, fic.id)
    assert deleted == 0


# --- _get_audio_storage_config ---


@pytest.mark.asyncio
async def test__get_audio_storage_config_defaults(db_session: AsyncSession):
    config = await _get_audio_storage_config(db_session)

    assert config["max_budget_mb"] == 5000
    assert config["cache_ttl_days"] == 7
    assert config["favourite_retention_permanent"] is True


@pytest.mark.asyncio
async def test__get_audio_storage_config_creates_if_missing(db_session: AsyncSession):
    config = await _get_audio_storage_config(db_session)
    assert config is not None

    config2 = await _get_audio_storage_config(db_session)
    assert config2["max_budget_mb"] == config["max_budget_mb"]


# --- update_audio_storage_config ---


@pytest.mark.asyncio
async def test_update_audio_storage_config_max_budget(db_session: AsyncSession):
    result = await update_audio_storage_config(db_session, max_budget_mb=1000)
    assert result["max_budget_mb"] == 1000
    assert result["cache_ttl_days"] == 7


@pytest.mark.asyncio
async def test_update_audio_storage_config_ttl(db_session: AsyncSession):
    result = await update_audio_storage_config(db_session, cache_ttl_days=30)
    assert result["cache_ttl_days"] == 30


@pytest.mark.asyncio
async def test_update_audio_storage_config_favourite_flag(db_session: AsyncSession):
    result = await update_audio_storage_config(
        db_session, favourite_retention_permanent=False
    )
    assert result["favourite_retention_permanent"] is False


@pytest.mark.asyncio
async def test_update_audio_storage_config_partial_update(db_session: AsyncSession):
    await update_audio_storage_config(db_session, max_budget_mb=2000, cache_ttl_days=14)
    result = await update_audio_storage_config(db_session, max_budget_mb=3000)
    assert result["max_budget_mb"] == 3000
    assert result["cache_ttl_days"] == 14


# --- get_audio_storage_usage ---


@pytest.mark.asyncio
async def test_get_audio_storage_usage_empty(db_session: AsyncSession):
    usage = await get_audio_storage_usage(db_session)

    assert usage["total_bytes"] == 0
    assert usage["cached_chapters"] == 0
    assert usage["budget_mb"] == 5000
    assert usage["utilization_pct"] == 0.0
    assert "config" in usage


@pytest.mark.asyncio
async def test_get_audio_storage_usage_with_data(
    db_session: AsyncSession, tmp_path
):
    fic = await _make_fic(db_session, "gasu_1")
    ch1 = await _make_chapter(db_session, fic.id, 1)
    ch2 = await _make_chapter(db_session, fic.id, 2)
    await _make_cache(db_session, fic.id, ch1.id, str(tmp_path / "c1"), file_size_bytes=1024)
    await _make_cache(db_session, fic.id, ch2.id, str(tmp_path / "c2"), file_size_bytes=2048)

    usage = await get_audio_storage_usage(db_session)

    assert usage["total_bytes"] == 3072
    assert usage["cached_chapters"] == 2


# --- purge_expired_audio ---


@pytest.mark.asyncio
async def test_purge_expired_audio_removes_old(
    db_session: AsyncSession, tmp_path
):
    from sqlalchemy import update

    fic = await _make_fic(db_session, "pea_1")
    chapter = await _make_chapter(db_session, fic.id)
    audio_dir = str(tmp_path / "old")
    os.makedirs(audio_dir)
    cache = await _make_cache(db_session, fic.id, chapter.id, audio_dir)

    old_time = __import__("datetime").datetime(2000, 1, 1)
    await db_session.execute(
        update(AudioCache).where(AudioCache.id == cache.id).values(created_at=old_time)
    )
    await db_session.flush()

    purged = await purge_expired_audio(db_session)

    assert purged == 1
    assert await get_cached_audio(db_session, fic.id, chapter.id) is None


@pytest.mark.asyncio
async def test_purge_expired_audio_keeps_recent(
    db_session: AsyncSession, tmp_path
):
    fic = await _make_fic(db_session, "pea_2")
    chapter = await _make_chapter(db_session, fic.id)
    audio_dir = str(tmp_path / "recent")
    await _make_cache(db_session, fic.id, chapter.id, audio_dir)

    purged = await purge_expired_audio(db_session)

    assert purged == 0
    assert await get_cached_audio(db_session, fic.id, chapter.id) is not None


@pytest.mark.asyncio
async def test_purge_expired_audio_keeps_favourites_when_permanent(
    db_session: AsyncSession, tmp_path
):
    from sqlalchemy import update

    fic = await _make_fic(db_session, "pea_3")
    chapter = await _make_chapter(db_session, fic.id)
    audio_dir = str(tmp_path / "fav")
    os.makedirs(audio_dir)
    cache = await _make_cache(
        db_session, fic.id, chapter.id, audio_dir, is_favourite=True
    )

    old_time = __import__("datetime").datetime(2000, 1, 1)
    await db_session.execute(
        update(AudioCache).where(AudioCache.id == cache.id).values(created_at=old_time)
    )
    await db_session.flush()

    purged = await purge_expired_audio(db_session)

    assert purged == 0
    assert await get_cached_audio(db_session, fic.id, chapter.id) is not None


# --- enforce_storage_budget ---


@pytest.mark.asyncio
async def test_enforce_storage_budget_no_eviction_when_under_budget(
    db_session: AsyncSession, tmp_path
):
    fic = await _make_fic(db_session, "esb_1")
    chapter = await _make_chapter(db_session, fic.id)
    audio_dir = str(tmp_path / "small")
    await _make_cache(db_session, fic.id, chapter.id, audio_dir, file_size_bytes=100)

    evicted = await enforce_storage_budget(db_session)

    assert evicted == 0


@pytest.mark.asyncio
async def test_enforce_storage_budget_evicts_lru_when_over(
    db_session: AsyncSession, tmp_path
):
    await update_audio_storage_config(db_session, max_budget_mb=1)
    budget_bytes = 1 * 1024 * 1024

    fic = await _make_fic(db_session, "esb_2")
    ch1 = await _make_chapter(db_session, fic.id, 1)
    ch2 = await _make_chapter(db_session, fic.id, 2)

    dir1 = str(tmp_path / "esb_ch1")
    dir2 = str(tmp_path / "esb_ch2")
    os.makedirs(dir1)
    os.makedirs(dir2)

    await _make_cache(
        db_session, fic.id, ch1.id, dir1, file_size_bytes=budget_bytes
    )
    await _make_cache(
        db_session, fic.id, ch2.id, dir2, file_size_bytes=budget_bytes
    )

    evicted = await enforce_storage_budget(db_session)

    assert evicted >= 1


@pytest.mark.asyncio
async def test_enforce_storage_budget_does_not_evict_favourites(
    db_session: AsyncSession, tmp_path
):
    await update_audio_storage_config(db_session, max_budget_mb=1)
    budget_bytes = 1 * 1024 * 1024

    fic = await _make_fic(db_session, "esb_3")
    chapter = await _make_chapter(db_session, fic.id)
    audio_dir = str(tmp_path / "fav_esb")

    await _make_cache(
        db_session,
        fic.id,
        chapter.id,
        audio_dir,
        file_size_bytes=budget_bytes * 2,
        is_favourite=True,
    )

    evicted = await enforce_storage_budget(db_session)

    assert evicted == 0
    assert await get_cached_audio(db_session, fic.id, chapter.id) is not None


# --- clear_all_audio_cache ---


@pytest.mark.asyncio
async def test_clear_all_audio_cache_removes_all(
    db_session: AsyncSession, tmp_path
):
    fic = await _make_fic(db_session, "caac_1")
    ch1 = await _make_chapter(db_session, fic.id, 1)
    ch2 = await _make_chapter(db_session, fic.id, 2)
    dir1 = str(tmp_path / "caac_ch1")
    dir2 = str(tmp_path / "caac_ch2")
    os.makedirs(dir1)
    os.makedirs(dir2)
    await _make_cache(db_session, fic.id, ch1.id, dir1)
    await _make_cache(db_session, fic.id, ch2.id, dir2)

    deleted = await clear_all_audio_cache(db_session)

    assert deleted == 2
    assert await get_cached_audio(db_session, fic.id, ch1.id) is None
    assert await get_cached_audio(db_session, fic.id, ch2.id) is None


@pytest.mark.asyncio
async def test_clear_all_audio_cache_returns_zero_when_empty(
    db_session: AsyncSession,
):
    deleted = await clear_all_audio_cache(db_session)
    assert deleted == 0


# --- get_cached_fics_summary ---


@pytest.mark.asyncio
async def test_get_cached_fics_summary_groups_by_fic(
    db_session: AsyncSession, tmp_path
):
    fic1 = await _make_fic(db_session, "gcfs_1", "Fic One")
    fic2 = await _make_fic(db_session, "gcfs_2", "Fic Two")
    ch1 = await _make_chapter(db_session, fic1.id, 1)
    ch2 = await _make_chapter(db_session, fic1.id, 2)
    ch3 = await _make_chapter(db_session, fic2.id, 1)
    await _make_cache(db_session, fic1.id, ch1.id, str(tmp_path / "f1c1"), file_size_bytes=1000)
    await _make_cache(db_session, fic1.id, ch2.id, str(tmp_path / "f1c2"), file_size_bytes=2000)
    await _make_cache(db_session, fic2.id, ch3.id, str(tmp_path / "f2c1"), file_size_bytes=500)

    summary = await get_cached_fics_summary(db_session)

    assert len(summary) == 2
    fic1_entry = next(s for s in summary if s["fic_id"] == fic1.id)
    fic2_entry = next(s for s in summary if s["fic_id"] == fic2.id)

    assert fic1_entry["chapter_count"] == 2
    assert fic1_entry["total_bytes"] == 3000
    assert fic1_entry["fic_title"] == "Fic One"
    assert fic2_entry["chapter_count"] == 1
    assert fic2_entry["total_bytes"] == 500


@pytest.mark.asyncio
async def test_get_cached_fics_summary_empty(db_session: AsyncSession):
    summary = await get_cached_fics_summary(db_session)
    assert summary == []
