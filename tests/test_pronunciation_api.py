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


# --- GET /api/pronunciation ---


@pytest.mark.asyncio
async def test_list_overrides_requires_auth(client: AsyncClient):
    resp = await client.get("/api/pronunciation")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_list_overrides_empty(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.get("/api/pronunciation", headers=headers)

    assert resp.status_code == 200
    assert resp.json() == []


# --- POST /api/pronunciation ---


@pytest.mark.asyncio
async def test_create_override_requires_auth(client: AsyncClient):
    resp = await client.post(
        "/api/pronunciation",
        json={"word": "Kara", "replacement": "KAH-rah"},
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_create_override(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.post(
            "/api/pronunciation",
            json={"word": "Kara", "replacement": "KAH-rah"},
            headers=headers,
        )

    assert resp.status_code == 201
    data = resp.json()
    assert data["word"] == "Kara"
    assert data["replacement"] == "KAH-rah"
    assert data["case_sensitive"] is False
    assert "id" in data


@pytest.mark.asyncio
async def test_create_override_duplicate_returns_400(
    client: AsyncClient, db_session: AsyncSession
):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        await client.post(
            "/api/pronunciation",
            json={"word": "Kara", "replacement": "KAH-rah"},
            headers=headers,
        )
        resp = await client.post(
            "/api/pronunciation",
            json={"word": "Kara", "replacement": "KARR-ah"},
            headers=headers,
        )

    assert resp.status_code == 400


# --- PATCH /api/pronunciation/{id} ---


@pytest.mark.asyncio
async def test_update_override_requires_auth(client: AsyncClient):
    resp = await client.patch(
        "/api/pronunciation/1",
        json={"replacement": "new-value"},
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_update_override(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        create_resp = await client.post(
            "/api/pronunciation",
            json={"word": "Kara", "replacement": "KAH-rah"},
            headers=headers,
        )
        override_id = create_resp.json()["id"]

        resp = await client.patch(
            f"/api/pronunciation/{override_id}",
            json={"replacement": "KARR-ah"},
            headers=headers,
        )

    assert resp.status_code == 200
    assert resp.json()["replacement"] == "KARR-ah"


@pytest.mark.asyncio
async def test_update_override_not_found(
    client: AsyncClient, db_session: AsyncSession
):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.patch(
            "/api/pronunciation/99999",
            json={"replacement": "whatever"},
            headers=headers,
        )

    assert resp.status_code == 404


# --- DELETE /api/pronunciation/{id} ---


@pytest.mark.asyncio
async def test_delete_override_requires_auth(client: AsyncClient):
    resp = await client.delete("/api/pronunciation/1")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_delete_override(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        create_resp = await client.post(
            "/api/pronunciation",
            json={"word": "Kara", "replacement": "KAH-rah"},
            headers=headers,
        )
        override_id = create_resp.json()["id"]

        resp = await client.delete(
            f"/api/pronunciation/{override_id}", headers=headers
        )

    assert resp.status_code == 200
    assert resp.json()["deleted"] is True


@pytest.mark.asyncio
async def test_delete_override_not_found(
    client: AsyncClient, db_session: AsyncSession
):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.delete("/api/pronunciation/99999", headers=headers)

    assert resp.status_code == 404


# --- list ordering ---


@pytest.mark.asyncio
async def test_list_overrides_ordered_by_word(
    client: AsyncClient, db_session: AsyncSession
):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        await client.post(
            "/api/pronunciation",
            json={"word": "Zephyr", "replacement": "ZEF-er"},
            headers=headers,
        )
        await client.post(
            "/api/pronunciation",
            json={"word": "Alara", "replacement": "ah-LAR-ah"},
            headers=headers,
        )
        await client.post(
            "/api/pronunciation",
            json={"word": "Mira", "replacement": "MEER-ah"},
            headers=headers,
        )

        resp = await client.get("/api/pronunciation", headers=headers)

    assert resp.status_code == 200
    words = [o["word"] for o in resp.json()]
    assert words == ["Alara", "Mira", "Zephyr"]


# --- case_sensitive flag ---


@pytest.mark.asyncio
async def test_create_override_case_sensitive(
    client: AsyncClient, db_session: AsyncSession
):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.post(
            "/api/pronunciation",
            json={"word": "Drow", "replacement": "DRAU", "case_sensitive": True},
            headers=headers,
        )

    assert resp.status_code == 201
    data = resp.json()
    assert data["case_sensitive"] is True
    assert data["word"] == "Drow"


@pytest.mark.asyncio
async def test_update_override_case_sensitive(
    client: AsyncClient, db_session: AsyncSession
):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        create_resp = await client.post(
            "/api/pronunciation",
            json={"word": "Lloth", "replacement": "LOTH"},
            headers=headers,
        )
        override_id = create_resp.json()["id"]
        assert create_resp.json()["case_sensitive"] is False

        resp = await client.patch(
            f"/api/pronunciation/{override_id}",
            json={"case_sensitive": True},
            headers=headers,
        )

    assert resp.status_code == 200
    assert resp.json()["case_sensitive"] is True
    assert resp.json()["replacement"] == "LOTH"


# --- cache invalidation on create/update/delete ---


@pytest.mark.asyncio
async def test_create_override_invalidates_cache(
    client: AsyncClient, db_session: AsyncSession
):
    import backend.tts.xtts_engine as xtts

    xtts._pronunciation_cache = {"stale": "data"}

    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.post(
            "/api/pronunciation",
            json={"word": "CacheClear", "replacement": "cleared"},
            headers=headers,
        )

    assert resp.status_code == 201
    assert xtts._pronunciation_cache is None


@pytest.mark.asyncio
async def test_update_override_invalidates_cache(
    client: AsyncClient, db_session: AsyncSession
):
    import backend.tts.xtts_engine as xtts

    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        create_resp = await client.post(
            "/api/pronunciation",
            json={"word": "CacheWord", "replacement": "old"},
            headers=headers,
        )
        override_id = create_resp.json()["id"]

        xtts._pronunciation_cache = {"stale": "data"}

        resp = await client.patch(
            f"/api/pronunciation/{override_id}",
            json={"replacement": "new"},
            headers=headers,
        )

    assert resp.status_code == 200
    assert xtts._pronunciation_cache is None


@pytest.mark.asyncio
async def test_delete_override_invalidates_cache(
    client: AsyncClient, db_session: AsyncSession
):
    import backend.tts.xtts_engine as xtts

    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        create_resp = await client.post(
            "/api/pronunciation",
            json={"word": "RemoveMe", "replacement": "gone"},
            headers=headers,
        )
        override_id = create_resp.json()["id"]

        xtts._pronunciation_cache = {"stale": "data"}

        resp = await client.delete(
            f"/api/pronunciation/{override_id}", headers=headers
        )

    assert resp.status_code == 200
    assert xtts._pronunciation_cache is None


# --- whitespace trimming ---


@pytest.mark.asyncio
async def test_create_override_strips_whitespace(
    client: AsyncClient, db_session: AsyncSession
):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.post(
            "/api/pronunciation",
            json={"word": "  padded  ", "replacement": "  trimmed  "},
            headers=headers,
        )

    assert resp.status_code == 201
    data = resp.json()
    assert data["word"] == "padded"
    assert data["replacement"] == "trimmed"
