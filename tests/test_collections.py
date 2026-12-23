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
from backend.services.collection_service import get_or_create_source_collection
from backend.services.fic_service import store_downloaded_fic


async def _setup(db: AsyncSession, storage_path: str) -> dict[str, str]:
    totp_secret = pyotp.random_base32()
    user = User(
        username="coluser",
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
async def test_create_collection(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.post(
            "/api/collections",
            json={"name": "My Collection", "description": "Test desc"},
            headers=headers,
        )

        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == "My Collection"
        assert data["description"] == "Test desc"
        assert data["collection_type"] == "user"
        assert data["fic_count"] == 0


@pytest.mark.asyncio
async def test_list_collections(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        await client.post("/api/collections", json={"name": "Col A"}, headers=headers)
        await client.post("/api/collections", json={"name": "Col B"}, headers=headers)

        resp = await client.get("/api/collections", headers=headers)

        assert resp.status_code == 200
        names = [c["name"] for c in resp.json()]
        assert "Col A" in names
        assert "Col B" in names


@pytest.mark.asyncio
async def test_add_fic_to_collection(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic_id = await _create_fic(db_session, tmp)
        await db_session.commit()

        col_resp = await client.post("/api/collections", json={"name": "Test Col"}, headers=headers)
        col_id = col_resp.json()["id"]

        resp = await client.post(f"/api/collections/{col_id}/fics/{fic_id}", headers=headers)

        assert resp.status_code == 200

        detail = await client.get(f"/api/collections/{col_id}", headers=headers)
        assert detail.json()["fic_count"] == 1


@pytest.mark.asyncio
async def test_fic_in_multiple_collections(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic_id = await _create_fic(db_session, tmp)
        await db_session.commit()

        col1 = await client.post("/api/collections", json={"name": "Col 1"}, headers=headers)
        col2 = await client.post("/api/collections", json={"name": "Col 2"}, headers=headers)
        col1_id = col1.json()["id"]
        col2_id = col2.json()["id"]

        await client.post(f"/api/collections/{col1_id}/fics/{fic_id}", headers=headers)
        await client.post(f"/api/collections/{col2_id}/fics/{fic_id}", headers=headers)

        fic_resp = await client.get(f"/api/fics/{fic_id}", headers=headers)
        collection_names = [c["name"] for c in fic_resp.json()["collections"]]

        assert "Col 1" in collection_names
        assert "Col 2" in collection_names


@pytest.mark.asyncio
async def test_remove_fic_from_collection(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic_id = await _create_fic(db_session, tmp)
        await db_session.commit()

        col_resp = await client.post("/api/collections", json={"name": "Remove Test"}, headers=headers)
        col_id = col_resp.json()["id"]

        await client.post(f"/api/collections/{col_id}/fics/{fic_id}", headers=headers)
        resp = await client.delete(f"/api/collections/{col_id}/fics/{fic_id}", headers=headers)

        assert resp.status_code == 200

        detail = await client.get(f"/api/collections/{col_id}", headers=headers)
        assert detail.json()["fic_count"] == 0


@pytest.mark.asyncio
async def test_delete_collection(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        col_resp = await client.post("/api/collections", json={"name": "Delete Me"}, headers=headers)
        col_id = col_resp.json()["id"]

        resp = await client.delete(f"/api/collections/{col_id}", headers=headers)

        assert resp.status_code == 204


@pytest.mark.asyncio
async def test_update_collection(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        col_resp = await client.post("/api/collections", json={"name": "Old Name"}, headers=headers)
        col_id = col_resp.json()["id"]

        resp = await client.patch(
            f"/api/collections/{col_id}",
            json={"name": "New Name"},
            headers=headers,
        )

        assert resp.status_code == 200
        assert resp.json()["name"] == "New Name"


@pytest.mark.asyncio
async def test_get_collection_fics_paginated(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic1_id = await _create_fic(db_session, tmp, "111")
        fic2_id = await _create_fic(db_session, tmp, "222")
        await db_session.commit()

        col_resp = await client.post("/api/collections", json={"name": "Paginated"}, headers=headers)
        col_id = col_resp.json()["id"]

        await client.post(f"/api/collections/{col_id}/fics/{fic1_id}", headers=headers)
        await client.post(f"/api/collections/{col_id}/fics/{fic2_id}", headers=headers)

        resp = await client.get(f"/api/collections/{col_id}/fics", headers=headers)

        assert resp.status_code == 200
        assert resp.json()["total"] == 2
        assert len(resp.json()["items"]) == 2


@pytest.mark.asyncio
async def test_source_collection_idempotent(db_session: AsyncSession):
    col1 = await get_or_create_source_collection(
        db_session, "ao3", "12345", "My Series", source_url="https://ao3.org/series/12345"
    )
    col2 = await get_or_create_source_collection(
        db_session, "ao3", "12345", "My Series Updated"
    )

    assert col1.id == col2.id
    assert col2.name == "My Series Updated"


@pytest.mark.asyncio
async def test_list_collections_filtered(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)

        await get_or_create_source_collection(
            db_session, "ao3", "999", "Source Col"
        )
        await db_session.commit()

        await client.post("/api/collections", json={"name": "User Col"}, headers=headers)

        resp = await client.get("/api/collections?collection_type=user", headers=headers)
        names = [c["name"] for c in resp.json()]

        assert "User Col" in names
        assert "Source Col" not in names


@pytest.mark.asyncio
async def test_toggle_collection_favourite(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        col_resp = await client.post("/api/collections", json={"name": "Fav Col"}, headers=headers)
        col_id = col_resp.json()["id"]

        resp = await client.patch(f"/api/collections/{col_id}/favourite", headers=headers)

        assert resp.status_code == 200
        assert resp.json()["is_favourite"] is True

        resp2 = await client.patch(f"/api/collections/{col_id}/favourite", headers=headers)

        assert resp2.status_code == 200
        assert resp2.json()["is_favourite"] is False


@pytest.mark.asyncio
async def test_get_collection_fics_sorted_by_title(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic_b_id = await _create_fic(db_session, tmp, "111")
        fic_a_id = await _create_fic(db_session, tmp, "222")
        await db_session.commit()

        col_resp = await client.post("/api/collections", json={"name": "Sorted Col"}, headers=headers)
        col_id = col_resp.json()["id"]

        await client.post(f"/api/collections/{col_id}/fics/{fic_b_id}", headers=headers)
        await client.post(f"/api/collections/{col_id}/fics/{fic_a_id}", headers=headers)

        resp = await client.get(f"/api/collections/{col_id}/fics?sort=title", headers=headers)

        assert resp.status_code == 200
        titles = [item["title"] for item in resp.json()["items"]]
        assert titles == sorted(titles)


@pytest.mark.asyncio
async def test_update_collection_name_and_description(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        col_resp = await client.post(
            "/api/collections",
            json={"name": "Original Name", "description": "Original description"},
            headers=headers,
        )
        col_id = col_resp.json()["id"]

        resp = await client.patch(
            f"/api/collections/{col_id}",
            json={"name": "Updated Name", "description": "Updated description"},
            headers=headers,
        )

        assert resp.status_code == 200
        assert resp.json()["name"] == "Updated Name"
        assert resp.json()["description"] == "Updated description"


@pytest.mark.asyncio
async def test_delete_collection_with_fics(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic_id = await _create_fic(db_session, tmp)
        await db_session.commit()

        col_resp = await client.post("/api/collections", json={"name": "To Delete"}, headers=headers)
        col_id = col_resp.json()["id"]

        await client.post(f"/api/collections/{col_id}/fics/{fic_id}", headers=headers)

        del_resp = await client.delete(f"/api/collections/{col_id}", headers=headers)
        assert del_resp.status_code == 204

        fic_resp = await client.get(f"/api/fics/{fic_id}", headers=headers)
        assert fic_resp.status_code == 200


@pytest.mark.asyncio
async def test_get_collection_fics_empty(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        col_resp = await client.post("/api/collections", json={"name": "Empty Col"}, headers=headers)
        col_id = col_resp.json()["id"]

        resp = await client.get(f"/api/collections/{col_id}/fics", headers=headers)

        assert resp.status_code == 200
        assert resp.json()["total"] == 0
        assert resp.json()["items"] == []


# --- Smart collection API tests ---


@pytest.mark.asyncio
async def test_create_smart_collection_api(client: AsyncClient, db_session: AsyncSession):
    import json

    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        rule = json.dumps({"is_complete": "true"})
        resp = await client.post(
            "/api/collections",
            json={
                "name": "Smart API",
                "description": "Auto-collected",
                "collection_type": "smart",
                "filter_rule": rule,
            },
            headers=headers,
        )

        assert resp.status_code == 201
        data = resp.json()
        assert data["collection_type"] == "smart"
        assert data["filter_rule"] is not None
        assert data["name"] == "Smart API"


@pytest.mark.asyncio
async def test_create_smart_collection_missing_rule(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.post(
            "/api/collections",
            json={"name": "Bad Smart", "collection_type": "smart"},
            headers=headers,
        )

        assert resp.status_code == 400
        assert "filter_rule is required" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_create_smart_collection_invalid_json_rule(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.post(
            "/api/collections",
            json={"name": "Bad JSON", "collection_type": "smart", "filter_rule": "not json"},
            headers=headers,
        )

        assert resp.status_code == 400
        assert "valid JSON" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_create_smart_collection_invalid_type(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.post(
            "/api/collections",
            json={"name": "Bad Type", "collection_type": "bogus"},
            headers=headers,
        )

        assert resp.status_code == 400


@pytest.mark.asyncio
async def test_smart_collection_add_fic_returns_400(client: AsyncClient, db_session: AsyncSession):
    import json

    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic_id = await _create_fic(db_session, tmp)
        await db_session.commit()

        rule = json.dumps({"is_complete": "true"})
        col_resp = await client.post(
            "/api/collections",
            json={"name": "Smart Guard", "collection_type": "smart", "filter_rule": rule},
            headers=headers,
        )
        col_id = col_resp.json()["id"]

        resp = await client.post(f"/api/collections/{col_id}/fics/{fic_id}", headers=headers)

        assert resp.status_code == 400
        assert "smart collection" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_smart_collection_remove_fic_returns_400(client: AsyncClient, db_session: AsyncSession):
    import json

    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic_id = await _create_fic(db_session, tmp)
        await db_session.commit()

        rule = json.dumps({"is_complete": "true"})
        col_resp = await client.post(
            "/api/collections",
            json={"name": "Smart Guard 2", "collection_type": "smart", "filter_rule": rule},
            headers=headers,
        )
        col_id = col_resp.json()["id"]

        resp = await client.delete(f"/api/collections/{col_id}/fics/{fic_id}", headers=headers)

        assert resp.status_code == 400
        assert "smart collection" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_smart_collection_fics_dynamic(client: AsyncClient, db_session: AsyncSession):
    import json

    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        fic_id = await _create_fic(db_session, tmp, "55555")
        await db_session.commit()

        rule = json.dumps({"source_site": "ao3"})
        col_resp = await client.post(
            "/api/collections",
            json={"name": "Smart Fics", "collection_type": "smart", "filter_rule": rule},
            headers=headers,
        )
        col_id = col_resp.json()["id"]

        resp = await client.get(f"/api/collections/{col_id}/fics", headers=headers)

        assert resp.status_code == 200
        assert resp.json()["total"] >= 1
        ids = [f["id"] for f in resp.json()["items"]]
        assert fic_id in ids


@pytest.mark.asyncio
async def test_smart_collection_update_rule(client: AsyncClient, db_session: AsyncSession):
    import json

    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        rule = json.dumps({"is_complete": "true"})
        col_resp = await client.post(
            "/api/collections",
            json={"name": "Rule Update", "collection_type": "smart", "filter_rule": rule},
            headers=headers,
        )
        col_id = col_resp.json()["id"]

        new_rule = json.dumps({"is_complete": "false"})
        resp = await client.patch(
            f"/api/collections/{col_id}",
            json={"filter_rule": new_rule},
            headers=headers,
        )

        assert resp.status_code == 200
        assert resp.json()["filter_rule"] == new_rule


@pytest.mark.asyncio
async def test_smart_collection_update_invalid_rule_json(client: AsyncClient, db_session: AsyncSession):
    import json

    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        rule = json.dumps({"is_complete": "true"})
        col_resp = await client.post(
            "/api/collections",
            json={"name": "Bad Update", "collection_type": "smart", "filter_rule": rule},
            headers=headers,
        )
        col_id = col_resp.json()["id"]

        resp = await client.patch(
            f"/api/collections/{col_id}",
            json={"filter_rule": "not json"},
            headers=headers,
        )

        assert resp.status_code == 400
