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
from backend.services.tag_service import add_tag_to_fic, create_tag


async def _setup(db: AsyncSession, storage_path: str) -> dict[str, str]:
    totp_secret = pyotp.random_base32()
    user = User(
        username="filteruser",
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
    db: AsyncSession,
    storage_path: str,
    source_id: str = "12345",
    title: str = "Test Story",
    rating: str | None = None,
    is_complete: bool = False,
) -> int:
    epub_path = os.path.join(storage_path, f"test_{source_id}.epub")

    with open(epub_path, "w") as f:
        f.write("fake")

    metadata = {
        "title": title,
        "creators": ["Author"],
        "subjects": [],
        "rating": rating or "",
        "status": "Complete" if is_complete else "In-Progress",
    }

    result = DownloadResult(
        epub_path=epub_path,
        metadata=metadata,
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
async def test_filter_by_text_search(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await _create_fic(db_session, tmp, "111", title="Dragon Quest")
        await _create_fic(db_session, tmp, "222", title="Space Opera")
        await db_session.commit()

        resp = await client.get("/api/fics?text_search=Dragon", headers=headers)

        assert resp.status_code == 200
        assert resp.json()["total"] == 1
        assert resp.json()["items"][0]["title"] == "Dragon Quest"


@pytest.mark.asyncio
async def test_filter_by_rating(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await _create_fic(db_session, tmp, "111", rating="Mature")
        await _create_fic(db_session, tmp, "222", rating="Teen And Up Audiences")
        await db_session.commit()

        resp = await client.get("/api/fics?rating=Mature", headers=headers)

        assert resp.status_code == 200
        assert resp.json()["total"] == 1


@pytest.mark.asyncio
async def test_filter_by_reading_status(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic_id = await _create_fic(db_session, tmp, "111")
        await _create_fic(db_session, tmp, "222")
        await db_session.commit()

        resp = await client.get("/api/fics?reading_status=none", headers=headers)

        assert resp.status_code == 200
        assert resp.json()["total"] == 2


@pytest.mark.asyncio
async def test_filter_by_tag_ids(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic1_id = await _create_fic(db_session, tmp, "111")
        await _create_fic(db_session, tmp, "222")

        tag = await create_tag(db_session, "Special")
        await add_tag_to_fic(db_session, fic1_id, tag["id"])
        await db_session.commit()

        resp = await client.get(f"/api/fics?tag_ids={tag['id']}", headers=headers)

        assert resp.status_code == 200
        assert resp.json()["total"] == 1
        assert resp.json()["items"][0]["id"] == fic1_id


@pytest.mark.asyncio
async def test_filter_options_endpoint(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await _create_fic(db_session, tmp, "111", rating="Mature")
        await db_session.commit()

        resp = await client.get("/api/fics/filter-options", headers=headers)

        assert resp.status_code == 200
        data = resp.json()
        assert "authors" in data
        assert "fandoms" in data
        assert "ratings" in data
        assert "sources" in data
        assert len(data["sources"]) >= 1


@pytest.mark.asyncio
async def test_combine_filters(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await _create_fic(db_session, tmp, "111", title="Dragon", is_complete=True)
        await _create_fic(db_session, tmp, "222", title="Dragon Two", is_complete=False)
        await _create_fic(db_session, tmp, "333", title="Space", is_complete=True)
        await db_session.commit()

        resp = await client.get("/api/fics?text_search=Dragon&is_complete=true", headers=headers)

        assert resp.status_code == 200
        assert resp.json()["total"] == 1
        assert resp.json()["items"][0]["title"] == "Dragon"


@pytest.mark.asyncio
async def test_filter_options_structure(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await _create_fic(db_session, tmp, "111", title="Some Fic", rating="General Audiences")
        await db_session.commit()

        resp = await client.get("/api/fics/filter-options", headers=headers)

        assert resp.status_code == 200
        data = resp.json()
        assert "authors" in data
        assert "fandoms" in data
        assert "ratings" in data
        assert "sources" in data
        assert "tags" in data
        assert isinstance(data["authors"], list)
        assert isinstance(data["fandoms"], list)
        assert isinstance(data["ratings"], list)
        assert isinstance(data["sources"], list)


@pytest.mark.asyncio
async def test_sort_by_word_count(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)

        for source_id, word_count in (("501", 500), ("502", 5000), ("503", 1000)):
            epub_path = os.path.join(tmp, f"fic{source_id}.epub")

            with open(epub_path, "w") as f:
                f.write("fake")

            result = DownloadResult(
                epub_path=epub_path,
                metadata={"title": f"Fic {source_id}", "creators": ["Author"], "subjects": []},
                chapters=[
                    {"chapter_number": 1, "title": "Ch1", "html_content": "<p>x</p>", "word_count": word_count},
                ],
            )
            await store_downloaded_fic(
                db_session, result, "ao3", source_id,
                f"https://archiveofourown.org/works/{source_id}", "manual_url",
            )

        await db_session.commit()

        asc_resp = await client.get("/api/fics?sort=word_count", headers=headers)
        assert asc_resp.status_code == 200
        asc_counts = [item["word_count"] for item in asc_resp.json()["items"]]
        assert asc_counts == sorted(asc_counts)

        desc_resp = await client.get("/api/fics?sort=-word_count", headers=headers)
        assert desc_resp.status_code == 200
        desc_counts = [item["word_count"] for item in desc_resp.json()["items"]]
        assert desc_counts == sorted(desc_counts, reverse=True)
