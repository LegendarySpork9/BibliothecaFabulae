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
from backend.models.tag import Tag
from backend.models.user import User
from backend.services.fic_service import store_downloaded_fic


async def _setup(db: AsyncSession, storage_path: str) -> dict[str, str]:
    totp_secret = pyotp.random_base32()
    user = User(
        username="taguser",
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
        ],
    )
    fic = await store_downloaded_fic(
        db, result, "ao3", "12345",
        "https://archiveofourown.org/works/12345", "manual_url",
    )

    return fic.id


@pytest.mark.asyncio
async def test_create_tag(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.post("/api/tags", json={"name": "Comfort Fic"}, headers=headers)

        assert resp.status_code == 201
        assert resp.json()["name"] == "Comfort Fic"
        assert resp.json()["tag_type"] == "user_defined"


@pytest.mark.asyncio
async def test_create_duplicate_tag(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        await client.post("/api/tags", json={"name": "Comfort Fic"}, headers=headers)
        resp = await client.post("/api/tags", json={"name": "Comfort Fic"}, headers=headers)

        assert resp.status_code == 409


@pytest.mark.asyncio
async def test_list_tags(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        await client.post("/api/tags", json={"name": "Tag A"}, headers=headers)
        await client.post("/api/tags", json={"name": "Tag B"}, headers=headers)

        resp = await client.get("/api/tags", headers=headers)

        assert resp.status_code == 200
        names = [t["name"] for t in resp.json()]
        assert "Tag A" in names
        assert "Tag B" in names


@pytest.mark.asyncio
async def test_list_tags_filtered(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)

        db_session.add(Tag(name="Source Tag", tag_type="source"))
        await db_session.commit()

        await client.post("/api/tags", json={"name": "User Tag"}, headers=headers)

        resp = await client.get("/api/tags?tag_type=user_defined", headers=headers)
        names = [t["name"] for t in resp.json()]

        assert "User Tag" in names
        assert "Source Tag" not in names


@pytest.mark.asyncio
async def test_delete_user_tag(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        create_resp = await client.post("/api/tags", json={"name": "Delete Me"}, headers=headers)
        tag_id = create_resp.json()["id"]

        resp = await client.delete(f"/api/tags/{tag_id}", headers=headers)

        assert resp.status_code == 204


@pytest.mark.asyncio
async def test_delete_source_tag_refused(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)

        source_tag = Tag(name="Canon Tag", tag_type="source")
        db_session.add(source_tag)
        await db_session.flush()
        tag_id = source_tag.id
        await db_session.commit()

        resp = await client.delete(f"/api/tags/{tag_id}", headers=headers)

        assert resp.status_code == 400


@pytest.mark.asyncio
async def test_add_tag_to_fic(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic_id = await _create_fic(db_session, tmp)
        await db_session.commit()

        create_resp = await client.post("/api/tags", json={"name": "My Tag"}, headers=headers)
        tag_id = create_resp.json()["id"]

        resp = await client.post(f"/api/tags/fics/{fic_id}/tags/{tag_id}", headers=headers)

        assert resp.status_code == 200

        fic_resp = await client.get(f"/api/fics/{fic_id}", headers=headers)
        tag_names = [t["name"] for t in fic_resp.json()["tags"]]
        assert "My Tag" in tag_names


@pytest.mark.asyncio
async def test_add_tag_idempotent(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic_id = await _create_fic(db_session, tmp)
        await db_session.commit()

        create_resp = await client.post("/api/tags", json={"name": "Idempotent"}, headers=headers)
        tag_id = create_resp.json()["id"]

        await client.post(f"/api/tags/fics/{fic_id}/tags/{tag_id}", headers=headers)
        resp = await client.post(f"/api/tags/fics/{fic_id}/tags/{tag_id}", headers=headers)

        assert resp.status_code == 200


@pytest.mark.asyncio
async def test_remove_tag_from_fic(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic_id = await _create_fic(db_session, tmp)
        await db_session.commit()

        create_resp = await client.post("/api/tags", json={"name": "Remove Me"}, headers=headers)
        tag_id = create_resp.json()["id"]

        await client.post(f"/api/tags/fics/{fic_id}/tags/{tag_id}", headers=headers)
        resp = await client.delete(f"/api/tags/fics/{fic_id}/tags/{tag_id}", headers=headers)

        assert resp.status_code == 200

        fic_resp = await client.get(f"/api/fics/{fic_id}", headers=headers)
        tag_names = [t["name"] for t in fic_resp.json()["tags"]]
        assert "Remove Me" not in tag_names


@pytest.mark.asyncio
async def test_list_tags_filtered_by_type(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)

        db_session.add(Tag(name="Canon Pairing", tag_type="source"))
        db_session.add(Tag(name="Alternate Universe", tag_type="source"))
        await db_session.flush()
        await db_session.commit()

        await client.post("/api/tags", json={"name": "Personal Fave"}, headers=headers)
        await client.post("/api/tags", json={"name": "Re-read"}, headers=headers)

        resp = await client.get("/api/tags?tag_type=user_defined", headers=headers)
        assert resp.status_code == 200
        names = [t["name"] for t in resp.json()]

        assert "Personal Fave" in names
        assert "Re-read" in names
        assert "Canon Pairing" not in names
        assert "Alternate Universe" not in names
