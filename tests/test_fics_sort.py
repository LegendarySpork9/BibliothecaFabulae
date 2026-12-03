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
        username="sortuser",
        password_hash=hash_password("TestPass123!"),
        totp_secret_encrypted=encrypt(totp_secret, settings.ENCRYPTION_KEY),
        totp_verified=True,
    )
    db.add(user)

    app_settings = SettingsModel(id=1, storage_path=storage_path, setup_complete=True)
    db.add(app_settings)
    await db.flush()

    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


async def _create_fic(
    db: AsyncSession, storage_path: str, source_id: str, title: str, author: str,
) -> int:
    epub_path = os.path.join(storage_path, f"test_{source_id}.epub")

    with open(epub_path, "w") as f:
        f.write("fake")

    result = DownloadResult(
        epub_path=epub_path,
        metadata={"title": title, "creators": [author], "subjects": []},
        chapters=[
            {"chapter_number": 1, "title": "Ch1", "html_content": "<p>Content</p>", "word_count": 100},
        ],
    )
    fic = await store_downloaded_fic(
        db, result, "ao3", source_id,
        f"https://archiveofourown.org/works/{source_id}", "manual_url",
    )

    return fic.id


@pytest.mark.asyncio
async def test_sort_by_author_asc(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await _create_fic(db_session, tmp, "1", "Fic Alpha", "Zara")
        await _create_fic(db_session, tmp, "2", "Fic Beta", "Alice")
        await _create_fic(db_session, tmp, "3", "Fic Gamma", "Mike")
        await db_session.commit()

        resp = await client.get("/api/fics?sort=author", headers=headers)

        assert resp.status_code == 200
        titles = [f["title"] for f in resp.json()["items"]]
        assert titles == ["Fic Beta", "Fic Gamma", "Fic Alpha"]


@pytest.mark.asyncio
async def test_sort_by_author_desc(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await _create_fic(db_session, tmp, "1", "Fic Alpha", "Zara")
        await _create_fic(db_session, tmp, "2", "Fic Beta", "Alice")
        await _create_fic(db_session, tmp, "3", "Fic Gamma", "Mike")
        await db_session.commit()

        resp = await client.get("/api/fics?sort=-author", headers=headers)

        assert resp.status_code == 200
        titles = [f["title"] for f in resp.json()["items"]]
        assert titles == ["Fic Alpha", "Fic Gamma", "Fic Beta"]
