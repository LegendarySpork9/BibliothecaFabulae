# Load libraries
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.scanner import ScannerDiscovery
from backend.services.scanner_discovery_service import (
    _enrich_ao3,
    _enrich_fimfiction,
    _enrich_quotev,
    _enrich_wattpad,
    _enrich_xenforo,
    get_discoveries,
    get_discovery_stats,
)


def _mock_httpx_response(status_code=200, json_data=None, text_data=""):
    resp = MagicMock()
    resp.status_code = status_code
    resp.text = text_data

    if json_data is not None:
        resp.json.return_value = json_data

    return resp


async def _add_discovery(db: AsyncSession, source_id: str, status: str = "enriched", **kwargs) -> ScannerDiscovery:
    d = ScannerDiscovery(
        scanner_tag="ao3:Test/Tag",
        source_site="ao3",
        source_id=source_id,
        source_url=f"https://archiveofourown.org/works/{source_id}",
        enrichment_status=status,
        **kwargs,
    )
    db.add(d)
    await db.flush()
    return d


@pytest.mark.asyncio
@patch("backend.services.scanner_discovery_service._ensure_scanner_ao3_session", new_callable=AsyncMock)
@patch("backend.core.config.settings")
async def test_ao3_direct_404(mock_settings, mock_ensure_session):
    mock_settings.FLARESOLVERR_URL = ""

    mock_client = AsyncMock()
    mock_client.get.return_value = _mock_httpx_response(status_code=404)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("httpx.AsyncClient", return_value=mock_client):
        result = await _enrich_ao3("99999")

    assert result == {"_not_found": True}


@pytest.mark.asyncio
@patch("backend.services.scanner_discovery_service._ensure_scanner_ao3_session", new_callable=AsyncMock)
@patch("backend.core.config.settings")
async def test_ao3_flaresolverr_404(mock_settings, mock_ensure_session):
    mock_settings.FLARESOLVERR_URL = "http://localhost:8191"

    mock_client = AsyncMock()
    mock_client.post.return_value = _mock_httpx_response(
        json_data={"status": "ok", "solution": {"status": 404, "response": ""}}
    )
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("httpx.AsyncClient", return_value=mock_client):
        result = await _enrich_ao3("99999")

    assert result == {"_not_found": True}


@pytest.mark.asyncio
@patch("backend.services.scanner_discovery_service._ensure_scanner_ao3_session", new_callable=AsyncMock)
@patch("backend.core.config.settings")
async def test_ao3_error_404_heading(mock_settings, mock_ensure_session):
    mock_settings.FLARESOLVERR_URL = ""

    html = '<html><body><h2 class="heading">Error 404</h2><p>Not found</p></body></html>'
    mock_client = AsyncMock()
    mock_client.get.return_value = _mock_httpx_response(status_code=200, text_data=html)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("httpx.AsyncClient", return_value=mock_client):
        result = await _enrich_ao3("99999")

    assert result == {"_not_found": True}


@pytest.mark.asyncio
@patch("backend.services.scanner_discovery_service._ensure_scanner_ao3_session", new_callable=AsyncMock)
@patch("backend.core.config.settings")
async def test_ao3_deleted_notice(mock_settings, mock_ensure_session):
    mock_settings.FLARESOLVERR_URL = ""

    html = '<html><body><div class="flash error">This work has been deleted.</div></body></html>'
    mock_client = AsyncMock()
    mock_client.get.return_value = _mock_httpx_response(status_code=200, text_data=html)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("httpx.AsyncClient", return_value=mock_client):
        result = await _enrich_ao3("99999")

    assert result == {"_not_found": True}


@pytest.mark.asyncio
async def test_fimfiction_404():
    mock_client = AsyncMock()
    mock_client.get.return_value = _mock_httpx_response(status_code=404)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("httpx.AsyncClient", return_value=mock_client):
        result = await _enrich_fimfiction("99999")

    assert result == {"_not_found": True}


@pytest.mark.asyncio
async def test_xenforo_404():
    mock_client = AsyncMock()
    mock_client.get.return_value = _mock_httpx_response(status_code=404)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("httpx.AsyncClient", return_value=mock_client):
        result = await _enrich_xenforo("spacebattles", "99999", "https://forums.spacebattles.com/threads/99999")

    assert result == {"_not_found": True}


@pytest.mark.asyncio
async def test_wattpad_404():
    mock_client = AsyncMock()
    mock_client.get.return_value = _mock_httpx_response(status_code=404)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("httpx.AsyncClient", return_value=mock_client):
        result = await _enrich_wattpad("99999")

    assert result == {"_not_found": True}


@pytest.mark.asyncio
async def test_quotev_404():
    mock_client = AsyncMock()
    mock_client.get.return_value = _mock_httpx_response(status_code=404)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("httpx.AsyncClient", return_value=mock_client):
        result = await _enrich_quotev("99999", "https://www.quotev.com/story/99999")

    assert result == {"_not_found": True}


@pytest.mark.asyncio
async def test_get_discoveries_excludes_not_found(db_session: AsyncSession):
    await _add_discovery(db_session, "1", status="enriched", title="Visible")
    await _add_discovery(db_session, "2", status="not_found", title="Gone")
    await _add_discovery(db_session, "3", status="pending")

    result = await get_discoveries(db_session)
    ids = {item["source_id"] for item in result["items"]}

    assert "1" in ids
    assert "3" in ids
    assert "2" not in ids
    assert result["total"] == 2


@pytest.mark.asyncio
async def test_get_discovery_stats_excludes_not_found(db_session: AsyncSession):
    await _add_discovery(db_session, "1", status="enriched")
    await _add_discovery(db_session, "2", status="not_found")
    await _add_discovery(db_session, "3", status="enriched")

    stats = await get_discovery_stats(db_session)
    assert len(stats) == 1
    assert stats[0]["total"] == 2
    assert stats[0]["new"] == 2
