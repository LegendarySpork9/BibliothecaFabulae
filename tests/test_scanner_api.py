import json
import os
import tempfile
from unittest.mock import AsyncMock, patch

import pyotp
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from sqlalchemy import select

from backend.core.auth import create_access_token, hash_password
from backend.core.config import settings as app_settings
from backend.core.encryption import encrypt
from backend.models.scanner import ScannerDiscovery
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
async def test_get_config_unauthenticated(client: AsyncClient):
    resp = await client.get("/api/scanner/config")
    assert resp.status_code in (401, 403)


@pytest.mark.asyncio
async def test_get_config_authenticated(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)
    resp = await client.get("/api/scanner/config", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    data = resp.json()
    assert "config_path" in data
    assert "config_exists" in data


@pytest.mark.asyncio
async def test_patch_config(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)
    resp = await client.patch(
        "/api/scanner/config",
        json={"scanner_config_path": "/some/path/config.json"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["config_path"] == "/some/path/config.json"


@pytest.mark.asyncio
async def test_list_sites(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)
    resp = await client.get("/api/scanner/sites", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    sites = resp.json()
    assert len(sites) == 7
    assert any(s["key"] == "ao3" for s in sites)


@pytest.mark.asyncio
async def test_list_tags_no_config(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)
    resp = await client.get("/api/scanner/tags", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_create_tag(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)

    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
        json.dump({
            "ao3": {"username": "u", "password": "p"},
            "relationships": [],
            "smtp": {"host": "h", "port": 587, "username": "u", "password": "p"},
            "email": {"from_address": "a", "to_address": "b"},
        }, f)
        config_path = f.name

    try:
        await client.patch(
            "/api/scanner/config",
            json={"scanner_config_path": config_path},
            headers={"Authorization": f"Bearer {token}"},
        )

        resp = await client.post(
            "/api/scanner/tags",
            json={"site": "ao3", "tag": "X/Y", "track_from": "2026-01-01T00:00:00Z"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["site"] == "ao3"
        assert data["tag"] == "X/Y"
    finally:
        os.unlink(config_path)


@pytest.mark.asyncio
async def test_delete_tag(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)

    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
        json.dump({
            "ao3": {"username": "u", "password": "p"},
            "relationships": [{"site": "ao3", "tag": "A/B", "track_from": "2026-01-01T00:00:00Z"}],
            "smtp": {"host": "h", "port": 587, "username": "u", "password": "p"},
            "email": {"from_address": "a", "to_address": "b"},
        }, f)
        config_path = f.name

    try:
        await client.patch(
            "/api/scanner/config",
            json={"scanner_config_path": config_path},
            headers={"Authorization": f"Bearer {token}"},
        )

        resp = await client.delete(
            "/api/scanner/tags/0",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        assert resp.json()["success"] is True
    finally:
        os.unlink(config_path)


@pytest.mark.asyncio
async def test_list_discoveries(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)

    d = ScannerDiscovery(
        scanner_tag="ao3:A/B", source_site="ao3", source_id="1",
        source_url="https://ao3.org/1", title="Test", enrichment_status="enriched",
    )
    db_session.add(d)
    await db_session.flush()

    resp = await client.get(
        "/api/scanner/discoveries",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert data["items"][0]["title"] == "Test"


@pytest.mark.asyncio
async def test_dismiss_discovery_endpoint(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)

    d = ScannerDiscovery(
        scanner_tag="ao3:A/B", source_site="ao3", source_id="1",
        source_url="https://ao3.org/1",
    )
    db_session.add(d)
    await db_session.flush()

    resp = await client.post(
        f"/api/scanner/discoveries/{d.id}/dismiss",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_bulk_dismiss(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)

    d1 = ScannerDiscovery(scanner_tag="ao3:T", source_site="ao3", source_id="1", source_url="u1")
    d2 = ScannerDiscovery(scanner_tag="ao3:T", source_site="ao3", source_id="2", source_url="u2")
    db_session.add_all([d1, d2])
    await db_session.flush()

    resp = await client.post(
        "/api/scanner/discoveries/bulk-dismiss",
        json={"ids": [d1.id, d2.id]},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    assert resp.json()["dismissed"] == 2


@pytest.mark.asyncio
async def test_discovery_stats(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)

    d = ScannerDiscovery(scanner_tag="ao3:A/B", source_site="ao3", source_id="1", source_url="u")
    db_session.add(d)
    await db_session.flush()

    resp = await client.get(
        "/api/scanner/discoveries/stats",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    stats = resp.json()
    assert len(stats) == 1
    assert stats[0]["total"] == 1


@pytest.mark.asyncio
async def test_poll_endpoint(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)

    resp = await client.post(
        "/api/scanner/poll",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "started"


@pytest.mark.asyncio
async def test_config_snippet(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)

    result = await db_session.execute(select(Settings).where(Settings.id == 1))
    s = result.scalar_one()
    s.scanner_config_path = "/app/scanner-config/config.json"
    await db_session.flush()

    resp = await client.get(
        "/api/scanner/config/snippet",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "snippet_json" in data
    assert "sqlite" in data["snippet_json"]
    assert "Data.db" in data["db_path"]


@pytest.mark.asyncio
async def test_update_tag(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)

    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
        json.dump({
            "ao3": {"username": "u", "password": "p"},
            "relationships": [{"site": "ao3", "tag": "A/B", "track_from": "2026-01-01T00:00:00Z"}],
            "smtp": {"host": "h", "port": 587, "username": "u", "password": "p"},
            "email": {"from_address": "a", "to_address": "b"},
        }, f)
        config_path = f.name

    try:
        await client.patch(
            "/api/scanner/config",
            json={"scanner_config_path": config_path},
            headers={"Authorization": f"Bearer {token}"},
        )

        resp = await client.put(
            "/api/scanner/tags/0",
            json={"track_from": "2025-06-01T00:00:00Z", "display_name": "Test Name"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["track_from"] == "2025-06-01T00:00:00Z"
        assert data["display_name"] == "Test Name"
    finally:
        os.unlink(config_path)


@pytest.mark.asyncio
async def test_archive_discovery_endpoint(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)

    d = ScannerDiscovery(
        scanner_tag="ao3:A/B", source_site="ao3", source_id="12345",
        source_url="https://archiveofourown.org/works/12345",
        enrichment_status="enriched", title="Test Fic",
    )
    db_session.add(d)
    await db_session.flush()

    with patch("backend.services.import_service.import_fic_from_url", new_callable=AsyncMock) as mock_import:
        mock_import.return_value = {"fic_id": 42, "title": "Test Fic"}

        resp = await client.post(
            f"/api/scanner/discoveries/{d.id}/archive",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["fic_id"] == 42


@pytest.mark.asyncio
async def test_bulk_archive_endpoint(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)

    d1 = ScannerDiscovery(scanner_tag="ao3:T", source_site="ao3", source_id="1", source_url="u1", enrichment_status="enriched")
    d2 = ScannerDiscovery(scanner_tag="ao3:T", source_site="ao3", source_id="2", source_url="u2", enrichment_status="enriched")
    db_session.add_all([d1, d2])
    await db_session.flush()

    with patch("backend.services.import_service.import_fic_from_url", new_callable=AsyncMock) as mock_import:
        mock_import.return_value = {"fic_id": 99, "title": "Fic"}

        resp = await client.post(
            "/api/scanner/discoveries/bulk-archive",
            json={"ids": [d1.id, d2.id]},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["archived"] == 2


@pytest.mark.asyncio
async def test_poll_status_endpoint(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)

    with patch("backend.services.scanner_discovery_service.is_poll_running", return_value=False):
        resp = await client.get(
            "/api/scanner/poll/status",
            headers={"Authorization": f"Bearer {token}"},
        )
    assert resp.status_code == 200
    data = resp.json()
    assert data["is_running"] is False
