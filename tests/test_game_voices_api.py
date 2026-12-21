import io
import os
import struct
import tempfile

import pyotp
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

import backend.api.game_voices as gv
from backend.core.auth import create_access_token, hash_password
from backend.core.config import settings
from backend.core.encryption import encrypt
from backend.models.settings import Settings as SettingsModel
from backend.models.user import User


def _make_wav(duration=5.0, sample_rate=22050):
    num_samples = int(sample_rate * duration)
    buf = io.BytesIO()
    data_size = num_samples * 2
    buf.write(b"RIFF")
    buf.write(struct.pack("<I", 36 + data_size))
    buf.write(b"WAVE")
    buf.write(b"fmt ")
    buf.write(struct.pack("<IHHIIHH", 16, 1, 1, sample_rate, sample_rate * 2, 2, 16))
    buf.write(b"data")
    buf.write(struct.pack("<I", data_size))
    buf.write(b"\x00" * data_size)
    return buf.getvalue()


async def _setup(db: AsyncSession, storage_path: str) -> dict[str, str]:
    totp_secret = pyotp.random_base32()
    user = User(
        username="testuser",
        password_hash=hash_password("TestPass123!"),
        totp_secret_encrypted=encrypt(totp_secret, settings.ENCRYPTION_KEY),
        totp_verified=True,
    )
    db.add(user)

    app_settings = SettingsModel(id=1, storage_path=storage_path, setup_complete=True)
    db.add(app_settings)
    await db.flush()

    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


def _reset_global_state():
    gv._clip_index = []
    gv._sources = []
    gv._extract_dir = None
    gv._scan_in_progress = False
    gv._scan_progress = {
        "current": "",
        "containers_done": 0,
        "containers_total": 0,
        "clips_found": 0,
    }


# --- POST /api/game-voices/scan ---


@pytest.mark.asyncio
async def test_scan_400_for_nonexistent_directory(
    db_session: AsyncSession, client: AsyncClient
):
    _reset_global_state()
    headers = await _setup(db_session, tempfile.mkdtemp())

    resp = await client.post(
        "/api/game-voices/scan",
        json={"directory": "/nonexistent/path/does/not/exist"},
        headers=headers,
    )

    assert resp.status_code == 400
    assert "not found" in resp.json()["detail"].lower()


@pytest.mark.asyncio
async def test_scan_succeeds_with_wav_files(
    db_session: AsyncSession, client: AsyncClient
):
    _reset_global_state()
    scan_dir = tempfile.mkdtemp()

    try:
        wav_path = os.path.join(scan_dir, "test_clip.wav")
        with open(wav_path, "wb") as f:
            f.write(_make_wav(duration=5.0))

        headers = await _setup(db_session, tempfile.mkdtemp())

        resp = await client.post(
            "/api/game-voices/scan",
            json={"directory": scan_dir},
            headers=headers,
            timeout=30.0,
        )

        assert resp.status_code == 200
        data = resp.json()
        assert data["total_clips"] >= 1
    finally:
        _reset_global_state()


@pytest.mark.asyncio
async def test_scan_requires_auth(client: AsyncClient):
    _reset_global_state()
    resp = await client.post(
        "/api/game-voices/scan",
        json={"directory": "/tmp"},
    )
    assert resp.status_code == 403


# --- GET /api/game-voices/scan/progress ---


@pytest.mark.asyncio
async def test_scan_progress_returns_status(
    db_session: AsyncSession, client: AsyncClient
):
    _reset_global_state()
    headers = await _setup(db_session, tempfile.mkdtemp())

    resp = await client.get("/api/game-voices/scan/progress", headers=headers)

    assert resp.status_code == 200
    data = resp.json()
    assert "in_progress" in data
    assert "clips_found" in data
    assert "containers_done" in data
    assert "containers_total" in data


@pytest.mark.asyncio
async def test_scan_progress_requires_auth(client: AsyncClient):
    resp = await client.get("/api/game-voices/scan/progress")
    assert resp.status_code == 403


# --- GET /api/game-voices/sources ---


@pytest.mark.asyncio
async def test_sources_returns_list(
    db_session: AsyncSession, client: AsyncClient
):
    _reset_global_state()
    headers = await _setup(db_session, tempfile.mkdtemp())

    resp = await client.get("/api/game-voices/sources", headers=headers)

    assert resp.status_code == 200
    data = resp.json()
    assert "sources" in data
    assert "total_clips" in data
    assert isinstance(data["sources"], list)


@pytest.mark.asyncio
async def test_sources_requires_auth(client: AsyncClient):
    resp = await client.get("/api/game-voices/sources")
    assert resp.status_code == 403


# --- GET /api/game-voices/search ---


@pytest.mark.asyncio
async def test_search_returns_empty_when_no_scan(
    db_session: AsyncSession, client: AsyncClient
):
    _reset_global_state()
    headers = await _setup(db_session, tempfile.mkdtemp())

    resp = await client.get("/api/game-voices/search", headers=headers)

    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 0
    assert data["clips"] == []


@pytest.mark.asyncio
async def test_search_requires_auth(client: AsyncClient):
    resp = await client.get("/api/game-voices/search")
    assert resp.status_code == 403


# --- GET /api/game-voices/preview/{index} ---


@pytest.mark.asyncio
async def test_preview_404_for_out_of_range(
    db_session: AsyncSession, client: AsyncClient
):
    _reset_global_state()
    headers = await _setup(db_session, tempfile.mkdtemp())

    resp = await client.get("/api/game-voices/preview/999", headers=headers)

    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_preview_requires_auth(client: AsyncClient):
    resp = await client.get("/api/game-voices/preview/0")
    assert resp.status_code == 403


# --- POST /api/game-voices/cleanup ---


@pytest.mark.asyncio
async def test_cleanup_succeeds(
    db_session: AsyncSession, client: AsyncClient
):
    _reset_global_state()
    headers = await _setup(db_session, tempfile.mkdtemp())

    resp = await client.post("/api/game-voices/cleanup", headers=headers)

    assert resp.status_code == 200
    data = resp.json()
    assert data["cleaned"] is True


@pytest.mark.asyncio
async def test_cleanup_requires_auth(client: AsyncClient):
    resp = await client.post("/api/game-voices/cleanup")
    assert resp.status_code == 403
