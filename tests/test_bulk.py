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
from backend.services.tag_service import create_tag


async def _setup(db: AsyncSession, storage_path: str) -> dict[str, str]:
    totp_secret = pyotp.random_base32()
    user = User(
        username="bulkuser",
        password_hash=hash_password("TestPass123!"),
        totp_secret_encrypted=encrypt(totp_secret, settings.ENCRYPTION_KEY),
        totp_verified=True,
    )
    db.add(user)

    app_settings = SettingsModel(id=1, storage_path=storage_path, setup_complete=True)
    db.add(app_settings)
    await db.flush()

    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


async def _create_fic(db: AsyncSession, storage_path: str, source_id: str) -> int:
    epub_path = os.path.join(storage_path, f"test_{source_id}.epub")

    with open(epub_path, "w") as f:
        f.write("fake")

    result = DownloadResult(
        epub_path=epub_path,
        metadata={"title": f"Story {source_id}", "creators": ["Author"], "subjects": []},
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
async def test_bulk_set_favourite(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic1_id = await _create_fic(db_session, tmp, "111")
        fic2_id = await _create_fic(db_session, tmp, "222")
        await db_session.commit()

        resp = await client.post(
            "/api/bulk/favourite",
            json={"fic_ids": [fic1_id, fic2_id], "value": True},
            headers=headers,
        )

        assert resp.status_code == 200
        assert resp.json()["updated"] == 2

        fic1 = await client.get(f"/api/fics/{fic1_id}", headers=headers)
        assert fic1.json()["is_favourite"] is True


@pytest.mark.asyncio
async def test_bulk_add_tag(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic1_id = await _create_fic(db_session, tmp, "111")
        fic2_id = await _create_fic(db_session, tmp, "222")

        tag = await create_tag(db_session, "Bulk Tag")
        await db_session.commit()

        resp = await client.post(
            "/api/bulk/tag/add",
            json={"fic_ids": [fic1_id, fic2_id], "tag_id": tag["id"]},
            headers=headers,
        )

        assert resp.status_code == 200
        assert resp.json()["updated"] == 2


@pytest.mark.asyncio
async def test_bulk_remove_tag(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic1_id = await _create_fic(db_session, tmp, "111")

        tag = await create_tag(db_session, "Remove Tag")
        await db_session.commit()

        await client.post(
            "/api/bulk/tag/add",
            json={"fic_ids": [fic1_id], "tag_id": tag["id"]},
            headers=headers,
        )

        resp = await client.post(
            "/api/bulk/tag/remove",
            json={"fic_ids": [fic1_id], "tag_id": tag["id"]},
            headers=headers,
        )

        assert resp.status_code == 200
        assert resp.json()["updated"] == 1


@pytest.mark.asyncio
async def test_bulk_delete_fics(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic1_id = await _create_fic(db_session, tmp, "111")
        fic2_id = await _create_fic(db_session, tmp, "222")
        await db_session.commit()

        resp = await client.post(
            "/api/bulk/delete",
            json={"fic_ids": [fic1_id, fic2_id]},
            headers=headers,
        )

        assert resp.status_code == 200
        assert resp.json()["deleted"] == 2

        fic1_resp = await client.get(f"/api/fics/{fic1_id}", headers=headers)
        assert fic1_resp.status_code == 404


@pytest.mark.asyncio
async def test_bulk_add_to_collection(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic1_id = await _create_fic(db_session, tmp, "111")
        fic2_id = await _create_fic(db_session, tmp, "222")
        await db_session.commit()

        col_resp = await client.post(
            "/api/collections",
            json={"name": "Bulk Collection"},
            headers=headers,
        )
        col_id = col_resp.json()["id"]

        resp = await client.post(
            "/api/bulk/collection/add",
            json={"fic_ids": [fic1_id, fic2_id], "collection_id": col_id},
            headers=headers,
        )

        assert resp.status_code == 200
        assert resp.json()["updated"] == 2

        detail = await client.get(f"/api/collections/{col_id}", headers=headers)
        assert detail.json()["fic_count"] == 2


@pytest.mark.asyncio
async def test_bulk_empty_ids(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.post(
            "/api/bulk/favourite",
            json={"fic_ids": [], "value": True},
            headers=headers,
        )

        assert resp.status_code == 200
        assert resp.json()["updated"] == 0


@pytest.mark.asyncio
async def test_bulk_favourite_multiple(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic1_id = await _create_fic(db_session, tmp, "333")
        fic2_id = await _create_fic(db_session, tmp, "444")
        await db_session.commit()

        resp = await client.post(
            "/api/bulk/favourite",
            json={"fic_ids": [fic1_id, fic2_id], "value": True},
            headers=headers,
        )

        assert resp.status_code == 200
        assert resp.json()["updated"] == 2

        fic1 = await client.get(f"/api/fics/{fic1_id}", headers=headers)
        fic2 = await client.get(f"/api/fics/{fic2_id}", headers=headers)
        assert fic1.json()["is_favourite"] is True
        assert fic2.json()["is_favourite"] is True

        unfav_resp = await client.post(
            "/api/bulk/favourite",
            json={"fic_ids": [fic1_id, fic2_id], "value": False},
            headers=headers,
        )
        assert unfav_resp.status_code == 200
        assert unfav_resp.json()["updated"] == 2

        fic1_after = await client.get(f"/api/fics/{fic1_id}", headers=headers)
        assert fic1_after.json()["is_favourite"] is False
