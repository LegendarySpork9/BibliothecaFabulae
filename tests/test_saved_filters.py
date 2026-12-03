# Load libraries
import json
import tempfile

import pyotp
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.auth import create_access_token, hash_password
from backend.core.config import settings
from backend.core.encryption import encrypt
from backend.models.settings import Settings as SettingsModel
from backend.models.user import User


async def _setup(db: AsyncSession) -> dict[str, str]:
    totp_secret = pyotp.random_base32()
    user = User(
        username="filteruser",
        password_hash=hash_password("TestPass123!"),
        totp_secret_encrypted=encrypt(totp_secret, settings.ENCRYPTION_KEY),
        totp_verified=True,
    )
    db.add(user)

    with tempfile.TemporaryDirectory() as tmp:
        app_settings = SettingsModel(id=1, storage_path=tmp, setup_complete=True)
        db.add(app_settings)
        await db.flush()

    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


@pytest.mark.asyncio
async def test_create_saved_filter(client: AsyncClient, db_session: AsyncSession):
    headers = await _setup(db_session)
    await db_session.commit()

    filter_data = json.dumps({"rating": "Mature", "is_complete": "true"})
    resp = await client.post(
        "/api/saved-filters",
        json={"name": "Mature Complete", "filter_data": filter_data},
        headers=headers,
    )

    assert resp.status_code == 201
    assert resp.json()["name"] == "Mature Complete"
    assert resp.json()["filter_data"] == filter_data


@pytest.mark.asyncio
async def test_list_saved_filters(client: AsyncClient, db_session: AsyncSession):
    headers = await _setup(db_session)
    await db_session.commit()

    await client.post(
        "/api/saved-filters",
        json={"name": "Filter A", "filter_data": "{}"},
        headers=headers,
    )
    await client.post(
        "/api/saved-filters",
        json={"name": "Filter B", "filter_data": "{}"},
        headers=headers,
    )

    resp = await client.get("/api/saved-filters", headers=headers)

    assert resp.status_code == 200
    names = [f["name"] for f in resp.json()]
    assert "Filter A" in names
    assert "Filter B" in names


@pytest.mark.asyncio
async def test_update_saved_filter(client: AsyncClient, db_session: AsyncSession):
    headers = await _setup(db_session)
    await db_session.commit()

    create_resp = await client.post(
        "/api/saved-filters",
        json={"name": "Old Name", "filter_data": "{}"},
        headers=headers,
    )
    filter_id = create_resp.json()["id"]

    resp = await client.patch(
        f"/api/saved-filters/{filter_id}",
        json={"name": "New Name"},
        headers=headers,
    )

    assert resp.status_code == 200
    assert resp.json()["name"] == "New Name"


@pytest.mark.asyncio
async def test_delete_saved_filter(client: AsyncClient, db_session: AsyncSession):
    headers = await _setup(db_session)
    await db_session.commit()

    create_resp = await client.post(
        "/api/saved-filters",
        json={"name": "Delete Me", "filter_data": "{}"},
        headers=headers,
    )
    filter_id = create_resp.json()["id"]

    resp = await client.delete(f"/api/saved-filters/{filter_id}", headers=headers)

    assert resp.status_code == 204

    list_resp = await client.get("/api/saved-filters", headers=headers)
    names = [f["name"] for f in list_resp.json()]
    assert "Delete Me" not in names


@pytest.mark.asyncio
async def test_create_filter_with_complex_data(client: AsyncClient, db_session: AsyncSession):
    headers = await _setup(db_session)
    await db_session.commit()

    filter_data = json.dumps({
        "rating": "Mature",
        "is_complete": True,
        "word_count_min": 10000,
        "word_count_max": 100000,
        "fandoms": ["Harry Potter", "MCU"],
        "tags": [1, 2, 3],
    })
    resp = await client.post(
        "/api/saved-filters",
        json={"name": "Complex Filter", "filter_data": filter_data},
        headers=headers,
    )

    assert resp.status_code == 201
    assert resp.json()["name"] == "Complex Filter"
    assert resp.json()["filter_data"] == filter_data

    parsed = json.loads(resp.json()["filter_data"])
    assert parsed["rating"] == "Mature"
    assert parsed["word_count_min"] == 10000
    assert parsed["fandoms"] == ["Harry Potter", "MCU"]
