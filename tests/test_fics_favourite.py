# Load libraries
import os
import tempfile

import pyotp
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.auth import create_access_token, hash_password
from backend.core.config import settings
from backend.core.encryption import encrypt
from backend.downloader.fanficfare_wrapper import DownloadResult
from backend.models.settings import Settings as SettingsModel
from backend.models.user import User
from backend.services.fic_service import store_downloaded_fic


async def _setup(db: AsyncSession, storage_path: str) -> dict[str, str]:
    totp_secret = pyotp.random_base32()
    user = User(
        username="ficuser",
        password_hash=hash_password("TestPass123!"),
        totp_secret_encrypted=encrypt(totp_secret, settings.ENCRYPTION_KEY),
        totp_verified=True,
    )
    db.add(user)

    app_settings = SettingsModel(id=1, storage_path=storage_path, setup_complete=True)
    db.add(app_settings)
    await db.flush()

    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


async def _create_fic(db: AsyncSession, storage_path: str, source_id: str = "12345") -> int:
    epub_path = os.path.join(storage_path, "test.epub")

    with open(epub_path, "w") as f:
        f.write("fake epub content")

    result = DownloadResult(
        epub_path=epub_path,
        metadata={"title": "Test Story", "creators": ["Author"], "subjects": []},
        chapters=[
            {"chapter_number": 1, "title": "Ch1", "html_content": "<p>Hello</p>", "word_count": 1},
        ],
    )
    fic = await store_downloaded_fic(
        db, result, "ao3", source_id,
        f"https://archiveofourown.org/works/{source_id}", "manual_url",
    )

    return fic.id


@pytest.mark.asyncio
async def test_toggle_favourite_on(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic_id = await _create_fic(db_session, tmp)
        await db_session.commit()

        resp = await client.patch(f"/api/fics/{fic_id}/favourite", headers=headers)

        assert resp.status_code == 200
        assert resp.json()["is_favourite"] is True


@pytest.mark.asyncio
async def test_toggle_favourite_off(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic_id = await _create_fic(db_session, tmp)
        await db_session.commit()

        await client.patch(f"/api/fics/{fic_id}/favourite", headers=headers)
        resp = await client.patch(f"/api/fics/{fic_id}/favourite", headers=headers)

        assert resp.status_code == 200
        assert resp.json()["is_favourite"] is False


@pytest.mark.asyncio
async def test_toggle_favourite_nonexistent(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.patch("/api/fics/9999/favourite", headers=headers)

        assert resp.status_code == 404


@pytest.mark.asyncio
async def test_toggle_favourite_persists(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic_id = await _create_fic(db_session, tmp)
        await db_session.commit()

        await client.patch(f"/api/fics/{fic_id}/favourite", headers=headers)
        resp = await client.get(f"/api/fics/{fic_id}", headers=headers)

        assert resp.json()["is_favourite"] is True
