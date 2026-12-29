# Load libraries
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.settings import Settings as SettingsModel


@pytest.mark.asyncio
async def test_health_always_allowed(client: AsyncClient):
    resp = await client.get("/api/health")
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_setup_always_allowed(client: AsyncClient):
    resp = await client.get("/api/setup/status")
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_non_api_routes_bypass_guard(client: AsyncClient):
    resp = await client.get("/")
    assert resp.status_code != 403


@pytest.mark.asyncio
async def test_middleware_returns_503_on_db_error(client: AsyncClient):
    mock_session = MagicMock()
    mock_session.__aenter__ = AsyncMock(side_effect=Exception("DB connection failed"))
    mock_session.__aexit__ = AsyncMock(return_value=None)

    with patch("backend.api.middleware.async_session", return_value=mock_session):
        resp = await client.get("/api/settings")

    assert resp.status_code == 503
    assert resp.json()["detail"] == "Service temporarily unavailable"
