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
        username="readeruser",
        password_hash=hash_password("TestPass123!"),
        totp_secret_encrypted=encrypt(totp_secret, settings.ENCRYPTION_KEY),
        totp_verified=True,
    )
    db.add(user)

    app_settings = SettingsModel(id=1, storage_path=storage_path, setup_complete=True)
    db.add(app_settings)
    await db.flush()

    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


async def _create_fic(db: AsyncSession, storage_path: str) -> int:
    epub_path = os.path.join(storage_path, "test.epub")

    with open(epub_path, "w") as f:
        f.write("fake")

    result = DownloadResult(
        epub_path=epub_path,
        metadata={"title": "Test Story", "creators": ["Author"], "subjects": []},
        chapters=[
            {"chapter_number": 1, "title": "Ch1", "html_content": "<p>Hello</p>", "word_count": 1},
            {"chapter_number": 2, "title": "Ch2", "html_content": "<p>World</p>", "word_count": 1},
        ],
    )
    fic = await store_downloaded_fic(
        db, result, "ao3", "12345",
        "https://archiveofourown.org/works/12345", "manual_url",
    )

    return fic.id


@pytest.mark.asyncio
async def test_save_reading_position(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic_id = await _create_fic(db_session, tmp)
        await db_session.commit()

        resp = await client.patch(
            f"/api/fics/{fic_id}/reading-position",
            json={"chapter_index": 0, "paragraph_index": 5, "char_offset": 0},
            headers=headers,
        )

        assert resp.status_code == 200
        assert resp.json()["chapter_index"] == 0
        assert resp.json()["paragraph_index"] == 5


@pytest.mark.asyncio
async def test_get_reading_position(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic_id = await _create_fic(db_session, tmp)
        await db_session.commit()

        await client.patch(
            f"/api/fics/{fic_id}/reading-position",
            json={"chapter_index": 1, "paragraph_index": 3, "char_offset": 10},
            headers=headers,
        )

        resp = await client.get(f"/api/fics/{fic_id}/reading-position", headers=headers)

        assert resp.status_code == 200
        assert resp.json()["chapter_index"] == 1
        assert resp.json()["paragraph_index"] == 3
        assert resp.json()["char_offset"] == 10


@pytest.mark.asyncio
async def test_reading_status_auto_set(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic_id = await _create_fic(db_session, tmp)
        await db_session.commit()

        fic_before = await client.get(f"/api/fics/{fic_id}", headers=headers)
        assert fic_before.json()["reading_status"] == "none"

        await client.patch(
            f"/api/fics/{fic_id}/reading-position",
            json={"chapter_index": 0, "paragraph_index": 1, "char_offset": 0},
            headers=headers,
        )

        fic_after = await client.get(f"/api/fics/{fic_id}", headers=headers)
        assert fic_after.json()["reading_status"] == "reading"


@pytest.mark.asyncio
async def test_position_overwrites(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic_id = await _create_fic(db_session, tmp)
        await db_session.commit()

        await client.patch(
            f"/api/fics/{fic_id}/reading-position",
            json={"chapter_index": 0, "paragraph_index": 5, "char_offset": 0},
            headers=headers,
        )

        await client.patch(
            f"/api/fics/{fic_id}/reading-position",
            json={"chapter_index": 1, "paragraph_index": 10, "char_offset": 50},
            headers=headers,
        )

        resp = await client.get(f"/api/fics/{fic_id}/reading-position", headers=headers)
        assert resp.json()["chapter_index"] == 1
        assert resp.json()["paragraph_index"] == 10
        assert resp.json()["char_offset"] == 50


@pytest.mark.asyncio
async def test_position_nonexistent_fic(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.patch(
            "/api/fics/9999/reading-position",
            json={"chapter_index": 0, "paragraph_index": 0, "char_offset": 0},
            headers=headers,
        )

        assert resp.status_code == 404
