# Load libraries
from unittest.mock import AsyncMock, patch

import pyotp
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.auth import create_access_token, hash_password
from backend.core.config import settings as app_settings
from backend.core.encryption import encrypt
from backend.models.settings import Settings
from backend.models.user import User


async def _setup_auth(db: AsyncSession) -> str:
    totp_secret = pyotp.random_base32()
    user = User(
        username="testadmin",
        password_hash=hash_password("TestPassword123!"),
        totp_secret_encrypted=encrypt(totp_secret, app_settings.ENCRYPTION_KEY),
        totp_verified=True,
    )
    db.add(user)

    s = Settings(id=1, storage_path="/data", setup_complete=True)
    db.add(s)
    await db.flush()

    return create_access_token(user.id)


@pytest.mark.asyncio
async def test_run_backup_unauthenticated(client: AsyncClient):
    resp = await client.post("/api/settings/backup/run")
    assert resp.status_code in (401, 403)


@pytest.mark.asyncio
async def test_run_backup_success(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)

    mock_result = {
        "name": "backup_2026-12-29_120000",
        "path": "/backups/backup_2026-12-29_120000",
        "size_bytes": 1024,
        "created_at": "2026-12-29T12:00:00",
    }

    with patch("backend.services.backup_service.create_backup", new_callable=AsyncMock, return_value=mock_result) as mock_create:
        resp = await client.post(
            "/api/settings/backup/run",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "backup_2026-12-29_120000"
    assert data["size_bytes"] == 1024
    mock_create.assert_awaited_once()


@pytest.mark.asyncio
async def test_run_backup_not_configured(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)

    with patch(
        "backend.services.backup_service.create_backup",
        new_callable=AsyncMock,
        side_effect=ValueError("Backup location not configured"),
    ):
        resp = await client.post(
            "/api/settings/backup/run",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert resp.status_code == 400
    assert "Backup location not configured" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_list_backups_success(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)

    mock_backups = [
        {
            "name": "backup_2026-12-29_120000",
            "path": "/backups/backup_2026-12-29_120000",
            "size_bytes": 2048,
            "created_at": "2026-12-29T12:00:00",
        },
        {
            "name": "backup_2026-12-28_120000",
            "path": "/backups/backup_2026-12-28_120000",
            "size_bytes": 1024,
            "created_at": "2026-12-28T12:00:00",
        },
    ]

    with patch("backend.services.backup_service.list_backups", new_callable=AsyncMock, return_value=mock_backups):
        resp = await client.get(
            "/api/settings/backups",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2
    assert data[0]["name"] == "backup_2026-12-29_120000"


@pytest.mark.asyncio
async def test_list_backups_unauthenticated(client: AsyncClient):
    resp = await client.get("/api/settings/backups")
    assert resp.status_code in (401, 403)


@pytest.mark.asyncio
async def test_delete_backup_success(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)

    with patch(
        "backend.services.backup_service.delete_backup",
        new_callable=AsyncMock,
        return_value={"deleted": "backup_2026-12-29_120000"},
    ) as mock_delete:
        resp = await client.delete(
            "/api/settings/backup/backup_2026-12-29_120000",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert resp.status_code == 200
    assert resp.json()["deleted"] == "backup_2026-12-29_120000"
    mock_delete.assert_awaited_once()


@pytest.mark.asyncio
async def test_delete_backup_invalid_name(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)

    with patch(
        "backend.services.backup_service.delete_backup",
        new_callable=AsyncMock,
        side_effect=ValueError("Invalid backup name"),
    ):
        resp = await client.delete(
            "/api/settings/backup/not_a_valid_name",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert resp.status_code == 400
    assert "Invalid backup name" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_delete_backup_not_found(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)

    with patch(
        "backend.services.backup_service.delete_backup",
        new_callable=AsyncMock,
        side_effect=ValueError("Backup not found"),
    ):
        resp = await client.delete(
            "/api/settings/backup/backup_2026-01-01_000000",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert resp.status_code == 400
    assert "Backup not found" in resp.json()["detail"]
