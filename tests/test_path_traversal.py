# Load libraries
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


@pytest.mark.asyncio
async def test_audio_preview_rejects_subdir_name(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.get(
            "/api/audio/voices/preview/subdir%5Cvoice",
            headers=headers,
        )

    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_demucs_preview_path_outside_storage(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.get(
            "/api/demucs/preview?path=/etc/passwd",
            headers=headers,
        )

    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_demucs_isolate_path_outside_storage(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.post(
            "/api/demucs/isolate",
            json={"file_path": "/etc/passwd"},
            headers=headers,
        )

    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_demucs_extract_segment_path_outside_storage(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.post(
            "/api/demucs/extract-segment",
            json={
                "file_path": "/etc/passwd",
                "start_seconds": 0,
                "end_seconds": 10,
                "name": "test",
            },
            headers=headers,
        )

    assert resp.status_code == 403
