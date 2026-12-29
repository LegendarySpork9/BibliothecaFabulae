# Load libraries
from unittest.mock import patch

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import settings
from backend.core.encryption import encrypt
from backend.models.settings import Settings as SettingsModel
from backend.models.source import Source
from backend.services.auth_health_service import check_source_auth


async def _ensure_settings(db: AsyncSession):
    db.add(SettingsModel(id=1, storage_path="/tmp/test", setup_complete=True))
    await db.flush()


@pytest.mark.asyncio
async def test_auth_none_returns_valid(db_session: AsyncSession):
    await _ensure_settings(db_session)
    source = Source(site_key="ao3", auth_type="none", is_enabled=True)
    db_session.add(source)
    await db_session.flush()

    result = await check_source_auth(db_session, source.id)

    assert result["auth_status"] == "valid"


@pytest.mark.asyncio
async def test_no_creds_no_vault_returns_expired(db_session: AsyncSession):
    await _ensure_settings(db_session)
    source = Source(site_key="ao3", auth_type="credentials", is_enabled=True)
    db_session.add(source)
    await db_session.flush()

    with patch("backend.services.source_service._get_vault_source_auth", return_value=None):
        result = await check_source_auth(db_session, source.id)

    assert result["auth_status"] == "expired"


@pytest.mark.asyncio
async def test_db_creds_returns_valid(db_session: AsyncSession):
    await _ensure_settings(db_session)
    auth_data = encrypt('{"username": "user", "password": "pass"}', settings.ENCRYPTION_KEY)
    source = Source(
        site_key="ao3",
        auth_type="credentials",
        is_enabled=True,
        auth_data_encrypted=auth_data,
    )
    db_session.add(source)
    await db_session.flush()

    with patch("backend.services.source_service._get_vault_source_auth", return_value=None):
        result = await check_source_auth(db_session, source.id)

    assert result["auth_status"] == "valid"


@pytest.mark.asyncio
async def test_vault_creds_returns_valid_even_without_db(db_session: AsyncSession):
    await _ensure_settings(db_session)
    source = Source(site_key="ao3", auth_type="credentials", is_enabled=True)
    db_session.add(source)
    await db_session.flush()

    with patch(
        "backend.services.source_service._get_vault_source_auth",
        return_value='{"username": "user", "password": "pass"}',
    ):
        result = await check_source_auth(db_session, source.id)

    assert result["auth_status"] == "valid"


@pytest.mark.asyncio
async def test_source_not_found_raises(db_session: AsyncSession):
    with pytest.raises(ValueError, match="Source not found"):
        await check_source_auth(db_session, 9999)
