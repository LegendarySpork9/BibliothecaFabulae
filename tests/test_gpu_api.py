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


# --- GET /api/gpu/config ---


@pytest.mark.asyncio
async def test_get_config_requires_auth(client: AsyncClient):
    resp = await client.get("/api/gpu/config")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_get_config_returns_default(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.get("/api/gpu/config", headers=headers)

    assert resp.status_code == 200
    data = resp.json()
    assert data["mode"] == "disabled"
    assert data["worker_url"] is None
    assert data["api_key"] is None


# --- PATCH /api/gpu/config ---


@pytest.mark.asyncio
async def test_update_config_requires_auth(client: AsyncClient):
    resp = await client.patch("/api/gpu/config", json={"mode": "local_cpu"})
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_update_config_to_local_cpu(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.patch(
            "/api/gpu/config", json={"mode": "local_cpu"}, headers=headers
        )

    assert resp.status_code == 200
    assert resp.json()["mode"] == "local_cpu"


@pytest.mark.asyncio
async def test_update_config_to_remote_gpu(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.patch(
            "/api/gpu/config",
            json={"mode": "remote_gpu", "worker_url": "http://gpu:8080"},
            headers=headers,
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["mode"] == "remote_gpu"
    assert data["worker_url"] == "http://gpu:8080"


@pytest.mark.asyncio
async def test_update_config_to_disabled(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        await client.patch(
            "/api/gpu/config", json={"mode": "local_cpu"}, headers=headers
        )
        resp = await client.patch(
            "/api/gpu/config", json={"mode": "disabled"}, headers=headers
        )

    assert resp.status_code == 200
    assert resp.json()["mode"] == "disabled"


@pytest.mark.asyncio
async def test_update_config_invalid_mode(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.patch(
            "/api/gpu/config", json={"mode": "turbo"}, headers=headers
        )

    assert resp.status_code == 400


# --- POST /api/gpu/health-check ---


@pytest.mark.asyncio
async def test_health_check_requires_auth(client: AsyncClient):
    resp = await client.post("/api/gpu/health-check")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_health_check_disabled(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.post("/api/gpu/health-check", headers=headers)

    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "disabled"
    assert data["mode"] == "disabled"


@pytest.mark.asyncio
async def test_health_check_local_cpu(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        await client.patch(
            "/api/gpu/config", json={"mode": "local_cpu"}, headers=headers
        )
        resp = await client.post("/api/gpu/health-check", headers=headers)

    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "online"
    assert data["mode"] == "local_cpu"


# --- GET /api/gpu/queue ---


@pytest.mark.asyncio
async def test_get_queue_requires_auth(client: AsyncClient):
    resp = await client.get("/api/gpu/queue")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_get_queue_empty(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.get("/api/gpu/queue", headers=headers)

    assert resp.status_code == 200
    assert resp.json() == []


# --- POST /api/gpu/queue/process ---


@pytest.mark.asyncio
async def test_process_queue_requires_auth(client: AsyncClient):
    resp = await client.post("/api/gpu/queue/process")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_process_queue_returns_503_when_disabled(
    client: AsyncClient, db_session: AsyncSession
):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.post("/api/gpu/queue/process", headers=headers)

    assert resp.status_code == 503
