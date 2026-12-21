import tempfile
from unittest.mock import AsyncMock, patch

import pyotp
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.auth import create_access_token, hash_password
from backend.core.config import settings
from backend.core.encryption import encrypt
from backend.models.settings import Settings as SettingsModel
from backend.models.user import User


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


# --- POST /api/demucs/search ---


@pytest.mark.asyncio
async def test_search_requires_auth(client: AsyncClient):
    resp = await client.post("/api/demucs/search", json={"query": "test"})
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_search_returns_results(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        mock_results = [
            {
                "path": "/music/song.wav",
                "filename": "song.wav",
                "duration_seconds": 180.5,
                "sample_rate": 44100,
            }
        ]
        with patch(
            "backend.services.demucs_service.search_audio_clips",
            new=AsyncMock(return_value=mock_results),
        ):
            resp = await client.post(
                "/api/demucs/search",
                json={"query": "song"},
                headers=headers,
            )

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["filename"] == "song.wav"


# --- GET /api/demucs/preview ---


@pytest.mark.asyncio
async def test_preview_requires_auth(client: AsyncClient):
    resp = await client.get("/api/demucs/preview?path=test.wav")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_preview_missing_file_returns_404(
    client: AsyncClient, db_session: AsyncSession
):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.get(
            "/api/demucs/preview?path=/nonexistent/file.wav", headers=headers
        )

    assert resp.status_code == 404


# --- GET /api/demucs/result/{job_id} ---


@pytest.mark.asyncio
async def test_result_requires_auth(client: AsyncClient):
    resp = await client.get("/api/demucs/result/abc123")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_result_unknown_job_returns_404(
    client: AsyncClient, db_session: AsyncSession
):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        with patch(
            "backend.services.demucs_service.get_isolation_result",
            return_value=None,
        ):
            resp = await client.get(
                "/api/demucs/result/nonexistent", headers=headers
            )

    assert resp.status_code == 404


# --- POST /api/demucs/approve ---


@pytest.mark.asyncio
async def test_approve_requires_auth(client: AsyncClient):
    resp = await client.post(
        "/api/demucs/approve", json={"job_id": "abc", "name": "Test"}
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_approve_incomplete_job_returns_400(
    client: AsyncClient, db_session: AsyncSession
):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        with patch(
            "backend.services.demucs_service.get_isolation_result",
            return_value={"status": "processing", "output_path": None, "error": None},
        ):
            resp = await client.post(
                "/api/demucs/approve",
                json={"job_id": "abc123", "name": "Character Voice"},
                headers=headers,
            )

    assert resp.status_code == 400
