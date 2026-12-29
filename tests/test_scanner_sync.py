# Load libraries
import json
import os
from unittest.mock import MagicMock, patch

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.settings import Settings
from backend.services.scanner_config_service import sync_ao3_credentials_to_scanner


@pytest.mark.asyncio
async def test_sync_writes_to_config_json(db_session: AsyncSession, tmp_path):
    config_file = tmp_path / "config.json"
    config_file.write_text(json.dumps({"relationships": [], "storage": {"mode": "sqlite"}}))

    settings_row = Settings(id=1, storage_path="/tmp", setup_complete=True, scanner_config_path=str(config_file))
    db_session.add(settings_row)
    await db_session.flush()

    ao3_creds = json.dumps({"username": "testuser", "password": "testpass"})

    with patch("backend.services.source_service.get_source_credentials", return_value=ao3_creds):
        result = await sync_ao3_credentials_to_scanner(db_session)

    assert result is True
    written = json.loads(config_file.read_text())
    assert written["ao3"]["username"] == "testuser"
    assert written["ao3"]["password"] == "testpass"


@pytest.mark.asyncio
async def test_sync_writes_to_vault_when_scanner_has_vault(db_session: AsyncSession, tmp_path):
    config_data = {
        "relationships": [],
        "vault": {"address": "https://vault:8200", "role_id": "test-role"},
    }
    config_file = tmp_path / "config.json"
    config_file.write_text(json.dumps(config_data))

    settings_row = Settings(id=1, storage_path="/tmp", setup_complete=True, scanner_config_path=str(config_file))
    db_session.add(settings_row)
    await db_session.flush()

    ao3_creds = json.dumps({"username": "vaultuser", "password": "vaultpass"})
    mock_client = MagicMock()

    with (
        patch("backend.services.source_service.get_source_credentials", return_value=ao3_creds),
        patch("backend.core.vault.get_vault_client", return_value=mock_client),
    ):
        result = await sync_ao3_credentials_to_scanner(db_session)

    assert result is True
    mock_client.secrets.kv.v2.create_or_update_secret.assert_called_once_with(
        path="archive-scanner/ao3",
        secret={"username": "vaultuser", "password": "vaultpass"},
    )


@pytest.mark.asyncio
async def test_sync_returns_false_when_no_credentials(db_session: AsyncSession, tmp_path):
    config_file = tmp_path / "config.json"
    config_file.write_text(json.dumps({"relationships": []}))

    settings_row = Settings(id=1, storage_path="/tmp", setup_complete=True, scanner_config_path=str(config_file))
    db_session.add(settings_row)
    await db_session.flush()

    with patch("backend.services.source_service.get_source_credentials", return_value=None):
        result = await sync_ao3_credentials_to_scanner(db_session)

    assert result is False


@pytest.mark.asyncio
async def test_sync_returns_false_when_no_config_path(db_session: AsyncSession):
    settings_row = Settings(id=1, storage_path="/tmp", setup_complete=True, scanner_config_path=None)
    db_session.add(settings_row)
    await db_session.flush()

    ao3_creds = json.dumps({"username": "u", "password": "p"})

    with patch("backend.services.source_service.get_source_credentials", return_value=ao3_creds):
        result = await sync_ao3_credentials_to_scanner(db_session)

    assert result is False


@pytest.mark.asyncio
async def test_sync_noop_when_credentials_unchanged(db_session: AsyncSession, tmp_path):
    config_data = {
        "relationships": [],
        "ao3": {"username": "same", "password": "same"},
    }
    config_file = tmp_path / "config.json"
    config_file.write_text(json.dumps(config_data))

    settings_row = Settings(id=1, storage_path="/tmp", setup_complete=True, scanner_config_path=str(config_file))
    db_session.add(settings_row)
    await db_session.flush()

    ao3_creds = json.dumps({"username": "same", "password": "same"})

    with patch("backend.services.source_service.get_source_credentials", return_value=ao3_creds):
        result = await sync_ao3_credentials_to_scanner(db_session)

    assert result is False


@pytest.mark.asyncio
async def test_sync_returns_false_when_vault_client_unavailable(db_session: AsyncSession, tmp_path):
    config_data = {
        "relationships": [],
        "vault": {"address": "https://vault:8200", "role_id": "role"},
    }
    config_file = tmp_path / "config.json"
    config_file.write_text(json.dumps(config_data))

    settings_row = Settings(id=1, storage_path="/tmp", setup_complete=True, scanner_config_path=str(config_file))
    db_session.add(settings_row)
    await db_session.flush()

    ao3_creds = json.dumps({"username": "u", "password": "p"})

    with (
        patch("backend.services.source_service.get_source_credentials", return_value=ao3_creds),
        patch("backend.core.vault.get_vault_client", return_value=None),
    ):
        result = await sync_ao3_credentials_to_scanner(db_session)

    assert result is False


@pytest.mark.asyncio
async def test_sync_returns_false_for_empty_username(db_session: AsyncSession, tmp_path):
    config_file = tmp_path / "config.json"
    config_file.write_text(json.dumps({"relationships": []}))

    settings_row = Settings(id=1, storage_path="/tmp", setup_complete=True, scanner_config_path=str(config_file))
    db_session.add(settings_row)
    await db_session.flush()

    ao3_creds = json.dumps({"username": "", "password": "pass"})

    with patch("backend.services.source_service.get_source_credentials", return_value=ao3_creds):
        result = await sync_ao3_credentials_to_scanner(db_session)

    assert result is False
