import os
import tempfile
from unittest.mock import AsyncMock, patch

import pyotp
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

import backend.models.audio  # noqa: F401
from backend.core.auth import create_access_token, hash_password
from backend.core.config import settings
from backend.core.encryption import encrypt
from backend.models.audio import AudioCache, AudioJob
from backend.models.fic import Chapter, Fic
from backend.models.settings import Settings as SettingsModel
from backend.models.user import User


async def _setup(db: AsyncSession, storage_path: str) -> dict[str, str]:
    totp_secret = pyotp.random_base32()
    user = User(
        username="audiouser",
        password_hash=hash_password("TestPass123!"),
        totp_secret_encrypted=encrypt(totp_secret, settings.ENCRYPTION_KEY),
        totp_verified=True,
    )
    db.add(user)

    app_settings = SettingsModel(id=1, storage_path=storage_path, setup_complete=True)
    db.add(app_settings)
    await db.flush()

    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


async def _make_fic(
    db: AsyncSession,
    source_id: str = "1",
    title: str = "Test Fic",
) -> Fic:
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


async def _make_chapter(
    db: AsyncSession,
    fic_id: int,
    number: int = 1,
) -> Chapter:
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
    paragraph_count: int = 3,
    file_size_bytes: int = 10240,
) -> AudioCache:
    cache = AudioCache(
        fic_id=fic_id,
        chapter_id=chapter_id,
        voice_short_name=voice,
        paragraph_count=paragraph_count,
        file_size_bytes=file_size_bytes,
        directory_path=directory_path,
    )
    db.add(cache)
    await db.flush()
    return cache


# --- GET /api/audio/voices ---


@pytest.mark.asyncio
async def test_get_voices_requires_auth(client: AsyncClient):
    resp = await client.get("/api/audio/voices")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_get_voices_returns_list(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        mock_voices = [
            {
                "short_name": "en-US-JennyNeural",
                "friendly_name": "Microsoft Jenny Online (Natural) - English (United States)",
                "locale": "en-US",
                "gender": "Female",
            }
        ]
        with patch(
            "backend.tts.edge_tts_engine.list_voices",
            new=AsyncMock(return_value=mock_voices),
        ):
            resp = await client.get("/api/audio/voices", headers=headers)

    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) == 1
    assert data[0]["short_name"] == "en-US-JennyNeural"


@pytest.mark.asyncio
async def test_get_voices_locale_filter(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        mock_voices = [
            {"short_name": "en-US-JennyNeural", "friendly_name": "Jenny", "locale": "en-US", "gender": "Female"},
            {"short_name": "fr-FR-DeniseNeural", "friendly_name": "Denise", "locale": "fr-FR", "gender": "Female"},
        ]
        with patch(
            "backend.tts.edge_tts_engine.list_voices",
            new=AsyncMock(return_value=mock_voices),
        ):
            resp = await client.get("/api/audio/voices?locale=fr", headers=headers)

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["short_name"] == "fr-FR-DeniseNeural"


@pytest.mark.asyncio
async def test_get_voices_gender_filter(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        mock_voices = [
            {"short_name": "en-US-JennyNeural", "friendly_name": "Jenny", "locale": "en-US", "gender": "Female"},
            {"short_name": "en-US-GuyNeural", "friendly_name": "Guy", "locale": "en-US", "gender": "Male"},
        ]
        with patch(
            "backend.tts.edge_tts_engine.list_voices",
            new=AsyncMock(return_value=mock_voices),
        ):
            resp = await client.get("/api/audio/voices?gender=male", headers=headers)

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["short_name"] == "en-US-GuyNeural"


# --- POST /api/audio/generate ---


@pytest.mark.asyncio
async def test_generate_audio_requires_auth(client: AsyncClient):
    resp = await client.post(
        "/api/audio/generate",
        json={"fic_id": 1, "chapter_id": 1, "voice_short_name": "en-US-JennyNeural"},
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_generate_audio_creates_job(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic = await _make_fic(db_session, "gen_1")
        chapter = await _make_chapter(db_session, fic.id)
        await db_session.commit()

        with patch("backend.services.audio_service.run_audio_generation", new=AsyncMock()):
            resp = await client.post(
                "/api/audio/generate",
                json={
                    "fic_id": fic.id,
                    "chapter_id": chapter.id,
                    "voice_short_name": "en-US-JennyNeural",
                },
                headers=headers,
            )

    assert resp.status_code == 202
    data = resp.json()
    assert data["status"] == "queued"
    assert "job_id" in data


@pytest.mark.asyncio
async def test_generate_audio_returns_cached(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic = await _make_fic(db_session, "gen_2")
        chapter = await _make_chapter(db_session, fic.id)
        audio_dir = os.path.join(tmp, "audio")
        await _make_cache(db_session, fic.id, chapter.id, audio_dir)
        await db_session.commit()

        resp = await client.post(
            "/api/audio/generate",
            json={
                "fic_id": fic.id,
                "chapter_id": chapter.id,
                "voice_short_name": "en-US-JennyNeural",
            },
            headers=headers,
        )

    assert resp.status_code == 202
    data = resp.json()
    assert data["status"] == "cached"
    assert "cache_id" in data


# --- GET /api/audio/jobs/{job_id} ---


@pytest.mark.asyncio
async def test_get_job_status_requires_auth(client: AsyncClient):
    resp = await client.get("/api/audio/jobs/1")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_get_job_status_returns_404_for_missing(
    client: AsyncClient, db_session: AsyncSession
):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.get("/api/audio/jobs/99999", headers=headers)

    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_get_job_status_returns_job(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic = await _make_fic(db_session, "jstat_1")
        chapter = await _make_chapter(db_session, fic.id)

        job = AudioJob(
            fic_id=fic.id,
            chapter_id=chapter.id,
            voice_short_name="en-US-JennyNeural",
            status="queued",
        )
        db_session.add(job)
        await db_session.flush()
        job_id = job.id
        await db_session.commit()

        resp = await client.get(f"/api/audio/jobs/{job_id}", headers=headers)

    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == job_id
    assert data["status"] == "queued"
    assert data["voice_short_name"] == "en-US-JennyNeural"


# --- GET /api/audio/cache/{fic_id}/{chapter_id} ---


@pytest.mark.asyncio
async def test_check_chapter_cache_requires_auth(client: AsyncClient):
    resp = await client.get("/api/audio/cache/1/1")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_check_chapter_cache_not_cached(
    client: AsyncClient, db_session: AsyncSession
):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic = await _make_fic(db_session, "chk_1")
        chapter = await _make_chapter(db_session, fic.id)
        await db_session.commit()

        resp = await client.get(
            f"/api/audio/cache/{fic.id}/{chapter.id}", headers=headers
        )

    assert resp.status_code == 200
    assert resp.json() == {"cached": False}


@pytest.mark.asyncio
async def test_check_chapter_cache_cached(
    client: AsyncClient, db_session: AsyncSession
):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic = await _make_fic(db_session, "chk_2")
        chapter = await _make_chapter(db_session, fic.id)
        audio_dir = os.path.join(tmp, "audio")
        await _make_cache(
            db_session, fic.id, chapter.id, audio_dir, voice="en-US-JennyNeural"
        )
        await db_session.commit()

        resp = await client.get(
            f"/api/audio/cache/{fic.id}/{chapter.id}", headers=headers
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["cached"] is True
    assert data["voice_short_name"] == "en-US-JennyNeural"
    assert data["paragraph_count"] == 3


# --- GET /api/audio/file/{fic_id}/{chapter_id}/{paragraph_index} ---


@pytest.mark.asyncio
async def test_serve_audio_file_requires_auth(client: AsyncClient):
    resp = await client.get("/api/audio/file/1/1/0")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_serve_audio_file_404_when_not_cached(
    client: AsyncClient, db_session: AsyncSession
):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.get("/api/audio/file/99999/99999/0", headers=headers)

    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_serve_audio_file_returns_mp3(
    client: AsyncClient, db_session: AsyncSession
):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic = await _make_fic(db_session, "srv_1")
        chapter = await _make_chapter(db_session, fic.id)
        audio_dir = os.path.join(tmp, "audio", str(fic.id), str(chapter.id))
        os.makedirs(audio_dir)

        mp3_path = os.path.join(audio_dir, "p0000.mp3")
        with open(mp3_path, "wb") as f:
            f.write(bytes([0xFF, 0xFB, 0x90, 0x00]) + b"\x00" * 413)

        await _make_cache(
            db_session, fic.id, chapter.id, audio_dir, paragraph_count=1
        )
        await db_session.commit()

        resp = await client.get(
            f"/api/audio/file/{fic.id}/{chapter.id}/0", headers=headers
        )

    assert resp.status_code == 200
    assert resp.headers["content-type"] == "audio/mpeg"


@pytest.mark.asyncio
async def test_serve_audio_file_404_when_file_missing_on_disk(
    client: AsyncClient, db_session: AsyncSession
):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic = await _make_fic(db_session, "srv_2")
        chapter = await _make_chapter(db_session, fic.id)
        audio_dir = os.path.join(tmp, "no_files_here")
        await _make_cache(
            db_session, fic.id, chapter.id, audio_dir, paragraph_count=1
        )
        await db_session.commit()

        resp = await client.get(
            f"/api/audio/file/{fic.id}/{chapter.id}/0", headers=headers
        )

    assert resp.status_code == 404


# --- DELETE /api/audio/cache/fic/{fic_id} ---


@pytest.mark.asyncio
async def test_delete_fic_cache_requires_auth(client: AsyncClient):
    resp = await client.delete("/api/audio/cache/fic/1")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_delete_fic_cache_removes_entries(
    client: AsyncClient, db_session: AsyncSession
):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic = await _make_fic(db_session, "dfc_1")
        ch1 = await _make_chapter(db_session, fic.id, 1)
        ch2 = await _make_chapter(db_session, fic.id, 2)
        dir1 = os.path.join(tmp, "ch1")
        dir2 = os.path.join(tmp, "ch2")
        os.makedirs(dir1)
        os.makedirs(dir2)
        await _make_cache(db_session, fic.id, ch1.id, dir1)
        await _make_cache(db_session, fic.id, ch2.id, dir2)
        await db_session.commit()

        resp = await client.delete(f"/api/audio/cache/fic/{fic.id}", headers=headers)

    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert data["deleted"] == 2


@pytest.mark.asyncio
async def test_delete_fic_cache_returns_zero_when_nothing(
    client: AsyncClient, db_session: AsyncSession
):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.delete("/api/audio/cache/fic/99999", headers=headers)

    assert resp.status_code == 200
    assert resp.json()["deleted"] == 0


# --- DELETE /api/audio/cache/{fic_id}/{chapter_id} ---


@pytest.mark.asyncio
async def test_delete_chapter_cache_requires_auth(client: AsyncClient):
    resp = await client.delete("/api/audio/cache/1/1")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_delete_chapter_cache_removes_entry(
    client: AsyncClient, db_session: AsyncSession
):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic = await _make_fic(db_session, "dcc_1")
        chapter = await _make_chapter(db_session, fic.id)
        audio_dir = os.path.join(tmp, "audio")
        os.makedirs(audio_dir)
        await _make_cache(db_session, fic.id, chapter.id, audio_dir)
        await db_session.commit()

        resp = await client.delete(
            f"/api/audio/cache/{fic.id}/{chapter.id}", headers=headers
        )

    assert resp.status_code == 200
    assert resp.json()["success"] is True


# --- GET /api/audio/storage ---


@pytest.mark.asyncio
async def test_get_storage_requires_auth(client: AsyncClient):
    resp = await client.get("/api/audio/storage")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_get_storage_returns_usage(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.get("/api/audio/storage", headers=headers)

    assert resp.status_code == 200
    data = resp.json()
    assert "total_bytes" in data
    assert "budget_mb" in data
    assert "cached_chapters" in data
    assert "config" in data


# --- PATCH /api/audio/storage ---


@pytest.mark.asyncio
async def test_update_storage_requires_auth(client: AsyncClient):
    resp = await client.patch("/api/audio/storage", json={"max_budget_mb": 1000})
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_update_storage_max_budget(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.patch(
            "/api/audio/storage",
            json={"max_budget_mb": 2000},
            headers=headers,
        )

    assert resp.status_code == 200
    assert resp.json()["max_budget_mb"] == 2000


@pytest.mark.asyncio
async def test_update_storage_ttl(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.patch(
            "/api/audio/storage",
            json={"cache_ttl_days": 30},
            headers=headers,
        )

    assert resp.status_code == 200
    assert resp.json()["cache_ttl_days"] == 30


@pytest.mark.asyncio
async def test_update_storage_empty_body_no_change(
    client: AsyncClient, db_session: AsyncSession
):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.patch("/api/audio/storage", json={}, headers=headers)

    assert resp.status_code == 200
    data = resp.json()
    assert data["max_budget_mb"] == 5000
    assert data["cache_ttl_days"] == 7


# --- DELETE /api/audio/cache ---


@pytest.mark.asyncio
async def test_clear_all_cache_requires_auth(client: AsyncClient):
    resp = await client.delete("/api/audio/cache")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_clear_all_cache_removes_all(
    client: AsyncClient, db_session: AsyncSession
):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic = await _make_fic(db_session, "clr_1")
        ch1 = await _make_chapter(db_session, fic.id, 1)
        ch2 = await _make_chapter(db_session, fic.id, 2)
        dir1 = os.path.join(tmp, "clr_ch1")
        dir2 = os.path.join(tmp, "clr_ch2")
        os.makedirs(dir1)
        os.makedirs(dir2)
        await _make_cache(db_session, fic.id, ch1.id, dir1)
        await _make_cache(db_session, fic.id, ch2.id, dir2)
        await db_session.commit()

        resp = await client.delete("/api/audio/cache", headers=headers)

    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert data["deleted"] == 2


@pytest.mark.asyncio
async def test_clear_all_cache_empty_returns_zero(
    client: AsyncClient, db_session: AsyncSession
):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.delete("/api/audio/cache", headers=headers)

    assert resp.status_code == 200
    assert resp.json()["deleted"] == 0


# --- GET /api/audio/cache/summary ---


@pytest.mark.asyncio
async def test_get_cache_summary_requires_auth(client: AsyncClient):
    resp = await client.get("/api/audio/cache/summary")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_get_cache_summary_empty(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.get("/api/audio/cache/summary", headers=headers)

    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_get_cache_summary_groups_fics(
    client: AsyncClient, db_session: AsyncSession
):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic1 = await _make_fic(db_session, "smry_1", "Alpha Fic")
        fic2 = await _make_fic(db_session, "smry_2", "Beta Fic")
        ch1 = await _make_chapter(db_session, fic1.id, 1)
        ch2 = await _make_chapter(db_session, fic1.id, 2)
        ch3 = await _make_chapter(db_session, fic2.id, 1)
        dir1 = os.path.join(tmp, "s1c1")
        dir2 = os.path.join(tmp, "s1c2")
        dir3 = os.path.join(tmp, "s2c1")
        await _make_cache(db_session, fic1.id, ch1.id, dir1, file_size_bytes=1000)
        await _make_cache(db_session, fic1.id, ch2.id, dir2, file_size_bytes=2000)
        await _make_cache(db_session, fic2.id, ch3.id, dir3, file_size_bytes=500)
        await db_session.commit()

        resp = await client.get("/api/audio/cache/summary", headers=headers)

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2
    fic1_entry = next(e for e in data if e["fic_id"] == fic1.id)
    assert fic1_entry["chapter_count"] == 2
    assert fic1_entry["total_bytes"] == 3000
    assert fic1_entry["fic_title"] == "Alpha Fic"
