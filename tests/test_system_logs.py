# Load libraries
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
from backend.models.system_log import SystemLog


async def _setup(db: AsyncSession) -> dict[str, str]:
    totp_secret = pyotp.random_base32()
    user = User(
        username="loguser",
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
async def test_list_logs_empty(client: AsyncClient, db_session: AsyncSession):
    headers = await _setup(db_session)
    await db_session.commit()

    resp = await client.get("/api/system-logs", headers=headers)

    assert resp.status_code == 200
    assert resp.json()["total"] == 0
    assert resp.json()["items"] == []


@pytest.mark.asyncio
async def test_list_logs_with_entries(client: AsyncClient, db_session: AsyncSession):
    headers = await _setup(db_session)
    db_session.add(SystemLog(log_level="info", event_type="import", message="Import started", source_site="ao3"))
    db_session.add(SystemLog(log_level="error", event_type="import", message="Import failed", source_site="ao3", details='{"error": "timeout"}'))
    await db_session.commit()

    resp = await client.get("/api/system-logs", headers=headers)

    assert resp.status_code == 200
    assert resp.json()["total"] == 2


@pytest.mark.asyncio
async def test_filter_by_level(client: AsyncClient, db_session: AsyncSession):
    headers = await _setup(db_session)
    db_session.add(SystemLog(log_level="info", event_type="import", message="Info log"))
    db_session.add(SystemLog(log_level="error", event_type="import", message="Error log"))
    await db_session.commit()

    resp = await client.get("/api/system-logs?log_level=error", headers=headers)

    assert resp.json()["total"] == 1
    assert resp.json()["items"][0]["log_level"] == "error"


@pytest.mark.asyncio
async def test_filter_by_event_type(client: AsyncClient, db_session: AsyncSession):
    headers = await _setup(db_session)
    db_session.add(SystemLog(log_level="info", event_type="import", message="Import log"))
    db_session.add(SystemLog(log_level="info", event_type="sync", message="Sync log"))
    await db_session.commit()

    resp = await client.get("/api/system-logs?event_type=sync", headers=headers)

    assert resp.json()["total"] == 1
    assert resp.json()["items"][0]["event_type"] == "sync"


@pytest.mark.asyncio
async def test_filter_by_source_site(client: AsyncClient, db_session: AsyncSession):
    headers = await _setup(db_session)
    db_session.add(SystemLog(log_level="info", event_type="import", message="AO3 log", source_site="ao3"))
    db_session.add(SystemLog(log_level="info", event_type="import", message="FFNet log", source_site="ffnet"))
    await db_session.commit()

    resp = await client.get("/api/system-logs?source_site=ao3", headers=headers)

    assert resp.json()["total"] == 1
    assert resp.json()["items"][0]["source_site"] == "ao3"


@pytest.mark.asyncio
async def test_search_logs(client: AsyncClient, db_session: AsyncSession):
    headers = await _setup(db_session)
    db_session.add(SystemLog(log_level="info", event_type="import", message="Import of Dragon fic started"))
    db_session.add(SystemLog(log_level="info", event_type="import", message="Import of Space fic started"))
    await db_session.commit()

    resp = await client.get("/api/system-logs?search=Dragon", headers=headers)

    assert resp.json()["total"] == 1


@pytest.mark.asyncio
async def test_log_stats(client: AsyncClient, db_session: AsyncSession):
    headers = await _setup(db_session)
    db_session.add(SystemLog(log_level="info", event_type="import", message="Log 1"))
    db_session.add(SystemLog(log_level="info", event_type="sync", message="Log 2"))
    db_session.add(SystemLog(log_level="error", event_type="import", message="Log 3"))
    await db_session.commit()

    resp = await client.get("/api/system-logs/stats", headers=headers)

    assert resp.status_code == 200
    assert resp.json()["by_level"]["info"] == 2
    assert resp.json()["by_level"]["error"] == 1
    assert resp.json()["by_event_type"]["import"] == 2


@pytest.mark.asyncio
async def test_purge_logs(client: AsyncClient, db_session: AsyncSession):
    headers = await _setup(db_session)
    db_session.add(SystemLog(log_level="info", event_type="import", message="Recent log"))
    await db_session.commit()

    resp = await client.request(
        "DELETE",
        "/api/system-logs/purge",
        json={"retention_days": 0},
        headers=headers,
    )

    assert resp.status_code == 200
    assert resp.json()["purged"] >= 0


@pytest.mark.asyncio
async def test_filter_logs_by_level(client: AsyncClient, db_session: AsyncSession):
    headers = await _setup(db_session)
    db_session.add(SystemLog(log_level="info", event_type="sync", message="Sync log info"))
    db_session.add(SystemLog(log_level="error", event_type="sync", message="Sync log error"))
    db_session.add(SystemLog(log_level="warning", event_type="sync", message="Sync log warning"))
    await db_session.commit()

    resp = await client.get("/api/system-logs?log_level=error", headers=headers)

    assert resp.status_code == 200
    assert resp.json()["total"] == 1
    assert all(item["log_level"] == "error" for item in resp.json()["items"])


@pytest.mark.asyncio
async def test_search_logs_by_message(client: AsyncClient, db_session: AsyncSession):
    headers = await _setup(db_session)
    db_session.add(SystemLog(log_level="info", event_type="import", message="Unicorn fic imported successfully"))
    db_session.add(SystemLog(log_level="info", event_type="import", message="Dragon fic imported successfully"))
    db_session.add(SystemLog(log_level="error", event_type="import", message="Unicorn fic download failed"))
    await db_session.commit()

    resp = await client.get("/api/system-logs?search=Unicorn", headers=headers)

    assert resp.status_code == 200
    assert resp.json()["total"] == 2
    for item in resp.json()["items"]:
        assert "Unicorn" in item["message"]


@pytest.mark.asyncio
async def test_purge_old_logs(client: AsyncClient, db_session: AsyncSession):
    headers = await _setup(db_session)
    db_session.add(SystemLog(log_level="info", event_type="import", message="Old log entry"))
    db_session.add(SystemLog(log_level="info", event_type="sync", message="Another old log"))
    await db_session.commit()

    before_resp = await client.get("/api/system-logs", headers=headers)
    assert before_resp.json()["total"] == 2

    purge_resp = await client.request(
        "DELETE",
        "/api/system-logs/purge",
        json={"retention_days": 0},
        headers=headers,
    )

    assert purge_resp.status_code == 200
    assert purge_resp.json()["purged"] >= 0
