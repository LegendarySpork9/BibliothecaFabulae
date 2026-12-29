# Load libraries
import json
from unittest.mock import patch

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import settings
from backend.core.encryption import encrypt
from backend.models.source import Source
from backend.services.source_service import (
    _get_vault_source_auth,
    get_source_auth_data,
    get_source_credentials,
)


VAULT_PATCH = "backend.core.vault.get_vault_secrets"


def test_get_vault_source_auth_returns_none_when_vault_empty():
    with patch(VAULT_PATCH, return_value=None):
        assert _get_vault_source_auth("ao3") is None


def test_get_vault_source_auth_returns_json_for_dict():
    vault_data = {"ao3": {"username": "user", "password": "pass"}}

    with patch(VAULT_PATCH, return_value=vault_data):
        result = _get_vault_source_auth("ao3")

    assert result is not None
    parsed = json.loads(result)
    assert parsed["username"] == "user"
    assert parsed["password"] == "pass"


def test_get_vault_source_auth_returns_string_as_is():
    vault_data = {"ao3": '{"username":"u","password":"p"}'}

    with patch(VAULT_PATCH, return_value=vault_data):
        result = _get_vault_source_auth("ao3")

    assert result == '{"username":"u","password":"p"}'


def test_get_vault_source_auth_returns_none_for_missing_site():
    vault_data = {"ffnet": {"cookies": "abc"}}

    with patch(VAULT_PATCH, return_value=vault_data):
        assert _get_vault_source_auth("ao3") is None


@pytest.mark.asyncio
async def test_get_source_credentials_from_vault(db_session: AsyncSession):
    vault_data = {"ao3": {"username": "vault_user", "password": "vault_pass"}}

    with patch(VAULT_PATCH, return_value=vault_data):
        result = await get_source_credentials(db_session, "ao3")

    assert result is not None
    parsed = json.loads(result)
    assert parsed["username"] == "vault_user"


@pytest.mark.asyncio
async def test_get_source_credentials_falls_back_to_db(db_session: AsyncSession):
    auth = json.dumps({"username": "db_user", "password": "db_pass"})
    encrypted = encrypt(auth, settings.ENCRYPTION_KEY)

    source = Source(site_key="ao3", is_enabled=True, auth_type="credentials", auth_data_encrypted=encrypted)
    db_session.add(source)
    await db_session.flush()

    with patch(VAULT_PATCH, return_value=None):
        result = await get_source_credentials(db_session, "ao3")

    assert result is not None
    parsed = json.loads(result)
    assert parsed["username"] == "db_user"


@pytest.mark.asyncio
async def test_get_source_credentials_returns_none_when_both_empty(db_session: AsyncSession):
    source = Source(site_key="ao3", is_enabled=True, auth_type="none", auth_data_encrypted=None)
    db_session.add(source)
    await db_session.flush()

    with patch(VAULT_PATCH, return_value=None):
        result = await get_source_credentials(db_session, "ao3")

    assert result is None


@pytest.mark.asyncio
async def test_get_source_auth_data_from_vault(db_session: AsyncSession):
    source = Source(site_key="ao3", is_enabled=True, auth_type="credentials", auth_data_encrypted=None)
    db_session.add(source)
    await db_session.flush()

    vault_json = '{"username":"vu","password":"vp"}'

    with patch("backend.services.source_service._get_vault_source_auth", return_value=vault_json):
        result = await get_source_auth_data(db_session, source.id)

    assert result == vault_json


@pytest.mark.asyncio
async def test_get_source_auth_data_falls_back_to_db(db_session: AsyncSession):
    auth = json.dumps({"username": "db_u", "password": "db_p"})
    encrypted = encrypt(auth, settings.ENCRYPTION_KEY)

    source = Source(site_key="ao3", is_enabled=True, auth_type="credentials", auth_data_encrypted=encrypted)
    db_session.add(source)
    await db_session.flush()

    with patch("backend.services.source_service._get_vault_source_auth", return_value=None):
        result = await get_source_auth_data(db_session, source.id)

    assert result is not None
    parsed = json.loads(result)
    assert parsed["username"] == "db_u"


@pytest.mark.asyncio
async def test_get_source_auth_data_not_found_raises(db_session: AsyncSession):
    with patch("backend.services.source_service._get_vault_source_auth", return_value=None):
        with pytest.raises(ValueError, match="Source not found"):
            await get_source_auth_data(db_session, 9999)
