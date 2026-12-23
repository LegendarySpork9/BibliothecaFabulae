import json
import os
import sqlite3
import tempfile
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.scanner import ScannerDiscovery, ScannerSyncState
from backend.models.settings import Settings
from backend.services.scanner_discovery_service import (
    _enrich_ao3,
    _enrich_ffnet,
    _enrich_fimfiction,
    _enrich_quotev,
    _enrich_wattpad,
    _enrich_xenforo,
    _fetch_work_metadata,
    archive_discovery,
    bulk_archive,
    bulk_dismiss,
    dismiss_discovery,
    enrich_pending_discoveries,
    get_discoveries,
    get_discovery_stats,
    is_poll_running,
    poll_scanner_for_new_works,
)


async def _setup_with_config(db: AsyncSession, config_path: str) -> None:
    settings = Settings(id=1, storage_path="/app/data", setup_complete=True, scanner_config_path=config_path)
    db.add(settings)
    await db.flush()


def _create_scanner_db(db_path: str) -> None:
    conn = sqlite3.connect(db_path)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS ScannerTag ("
        "Id INTEGER PRIMARY KEY AUTOINCREMENT, Tag TEXT NOT NULL UNIQUE)"
    )
    conn.execute(
        "CREATE TABLE IF NOT EXISTS SeenWorks ("
        "Id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "ScannerTagId INTEGER NOT NULL, WorkId INTEGER NOT NULL, "
        "DateAdded TEXT NOT NULL DEFAULT (datetime('now')), "
        "UNIQUE(ScannerTagId, WorkId))"
    )
    conn.execute(
        "CREATE TABLE IF NOT EXISTS ScannerState ("
        "ScannerTagId INTEGER PRIMARY KEY, LastScan TEXT NOT NULL)"
    )
    conn.commit()
    conn.close()


def _add_scanner_data(db_path: str, tag: str, work_ids: list[int]) -> None:
    conn = sqlite3.connect(db_path)
    conn.execute("INSERT OR IGNORE INTO ScannerTag (Tag) VALUES (?)", (tag,))
    tag_id = conn.execute("SELECT Id FROM ScannerTag WHERE Tag = ?", (tag,)).fetchone()[0]

    for wid in work_ids:
        conn.execute("INSERT OR IGNORE INTO SeenWorks (ScannerTagId, WorkId) VALUES (?, ?)", (tag_id, wid))

    conn.commit()
    conn.close()


@pytest.mark.asyncio
async def test_poll_no_config(db_session: AsyncSession):
    settings = Settings(id=1, storage_path="/data", setup_complete=True)
    db_session.add(settings)
    await db_session.flush()

    count = await poll_scanner_for_new_works(db_session)
    assert count == 0


@pytest.mark.asyncio
async def test_poll_json_mode(db_session: AsyncSession):
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
        json.dump({"storage": {"mode": "json"}, "ao3": {"username": "u", "password": "p"}, "relationships": [], "smtp": {"host": "h", "port": 587, "username": "u", "password": "p"}, "email": {"from_address": "a", "to_address": "b"}}, f)
        config_path = f.name

    try:
        await _setup_with_config(db_session, config_path)
        count = await poll_scanner_for_new_works(db_session)
        assert count == 0
    finally:
        os.unlink(config_path)


@pytest.mark.asyncio
async def test_poll_finds_new_works(db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmpdir:
        scanner_db_path = os.path.join(tmpdir, "Data.db")
        config_path = os.path.join(tmpdir, "config.json")

        _create_scanner_db(scanner_db_path)
        _add_scanner_data(scanner_db_path, "ao3:A/B", [100, 200, 300])

        with open(config_path, "w") as f:
            json.dump({
                "storage": {"mode": "sqlite", "sqlite_path": scanner_db_path},
                "ao3": {"username": "u", "password": "p"},
                "relationships": [],
                "smtp": {"host": "h", "port": 587, "username": "u", "password": "p"},
                "email": {"from_address": "a", "to_address": "b"},
            }, f)

        await _setup_with_config(db_session, config_path)

        count = await poll_scanner_for_new_works(db_session)
        assert count == 3

        result = await db_session.execute(select(ScannerDiscovery))
        discoveries = result.scalars().all()
        assert len(discoveries) == 3

        ids = {d.source_id for d in discoveries}
        assert ids == {"100", "200", "300"}

        for d in discoveries:
            assert d.scanner_tag == "ao3:A/B"
            assert d.source_site == "ao3"
            assert d.enrichment_status == "pending"


@pytest.mark.asyncio
async def test_poll_no_duplicates(db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmpdir:
        scanner_db_path = os.path.join(tmpdir, "Data.db")
        config_path = os.path.join(tmpdir, "config.json")

        _create_scanner_db(scanner_db_path)
        _add_scanner_data(scanner_db_path, "ao3:A/B", [100, 200])

        with open(config_path, "w") as f:
            json.dump({
                "storage": {"mode": "sqlite", "sqlite_path": scanner_db_path},
                "ao3": {"username": "u", "password": "p"},
                "relationships": [],
                "smtp": {"host": "h", "port": 587, "username": "u", "password": "p"},
                "email": {"from_address": "a", "to_address": "b"},
            }, f)

        await _setup_with_config(db_session, config_path)

        count1 = await poll_scanner_for_new_works(db_session)
        assert count1 == 2

        _add_scanner_data(scanner_db_path, "ao3:A/B", [300])

        sync = await db_session.execute(
            select(ScannerSyncState).where(ScannerSyncState.scanner_tag == "ao3:A/B")
        )
        state = sync.scalar_one()
        state.last_seen_work_count = 2
        await db_session.flush()

        count2 = await poll_scanner_for_new_works(db_session)
        assert count2 == 1

        result = await db_session.execute(select(ScannerDiscovery))
        all_discoveries = result.scalars().all()
        assert len(all_discoveries) == 3


@pytest.mark.asyncio
async def test_get_discoveries_pagination(db_session: AsyncSession):
    for i in range(5):
        d = ScannerDiscovery(
            scanner_tag="ao3:Tag",
            source_site="ao3",
            source_id=str(i),
            source_url=f"https://archiveofourown.org/works/{i}",
            enrichment_status="enriched",
            title=f"Fic {i}",
        )
        db_session.add(d)
    await db_session.flush()

    result = await get_discoveries(db_session, limit=2, offset=0)
    assert result["total"] == 5
    assert len(result["items"]) == 2


@pytest.mark.asyncio
async def test_get_discoveries_filter_dismissed(db_session: AsyncSession):
    d1 = ScannerDiscovery(
        scanner_tag="ao3:Tag", source_site="ao3", source_id="1",
        source_url="https://ao3.org/works/1", is_dismissed=False,
    )
    d2 = ScannerDiscovery(
        scanner_tag="ao3:Tag", source_site="ao3", source_id="2",
        source_url="https://ao3.org/works/2", is_dismissed=True,
    )
    db_session.add_all([d1, d2])
    await db_session.flush()

    result = await get_discoveries(db_session, show_dismissed=False)
    assert result["total"] == 1
    assert result["items"][0]["source_id"] == "1"

    result_all = await get_discoveries(db_session, show_dismissed=True)
    assert result_all["total"] == 2


@pytest.mark.asyncio
async def test_dismiss_discovery(db_session: AsyncSession):
    d = ScannerDiscovery(
        scanner_tag="ao3:Tag", source_site="ao3", source_id="1",
        source_url="https://ao3.org/works/1",
    )
    db_session.add(d)
    await db_session.flush()

    result = await dismiss_discovery(db_session, d.id)
    assert result["success"] is True

    refreshed = await db_session.execute(
        select(ScannerDiscovery).where(ScannerDiscovery.id == d.id)
    )
    assert refreshed.scalar_one().is_dismissed is True


@pytest.mark.asyncio
async def test_dismiss_not_found(db_session: AsyncSession):
    with pytest.raises(ValueError, match="Discovery not found"):
        await dismiss_discovery(db_session, 99999)


@pytest.mark.asyncio
async def test_get_discovery_stats(db_session: AsyncSession):
    d1 = ScannerDiscovery(
        scanner_tag="ao3:A/B", source_site="ao3", source_id="1",
        source_url="https://ao3.org/1",
    )
    d2 = ScannerDiscovery(
        scanner_tag="ao3:A/B", source_site="ao3", source_id="2",
        source_url="https://ao3.org/2", is_archived=True,
    )
    d3 = ScannerDiscovery(
        scanner_tag="wattpad:drarry", source_site="wattpad", source_id="3",
        source_url="https://wattpad.com/3", is_dismissed=True,
    )
    db_session.add_all([d1, d2, d3])
    await db_session.flush()

    stats = await get_discovery_stats(db_session)
    assert len(stats) == 2

    ao3_stat = next(s for s in stats if s["scanner_tag"] == "ao3:A/B")
    assert ao3_stat["total"] == 2
    assert ao3_stat["archived"] == 1
    assert ao3_stat["new"] == 1


# --- Enrichment handler tests ---

AO3_WORK_HTML = """
<html>
<body>
<h2 class="title">The Test Fic</h2>
<a rel="author" href="/users/AuthorOne">AuthorOne</a>
<a rel="author" href="/users/AuthorTwo">AuthorTwo</a>
<div class="summary"><blockquote class="userstuff"><p>A great summary.</p></blockquote></div>
<dd class="rating tags"><ul><li><a>Explicit</a></li></ul></dd>
<dd class="words">12,345</dd>
<dd class="chapters">3/10</dd>
<dd class="published">2026-06-15</dd>
</body>
</html>
"""

AO3_COMPLETE_HTML = """
<html>
<body>
<h2 class="title">Complete Fic</h2>
<a rel="author" href="/users/Writer">Writer</a>
<dd class="rating tags"><ul><li><a>General Audiences</a></li></ul></dd>
<dd class="words">500</dd>
<dd class="chapters">1/1</dd>
<dd class="published">2026-01-01</dd>
<img class="restricted" />
</body>
</html>
"""

AO3_RESTRICTED_HTML = """
<html>
<body>
<div id="signin">This work is only available to registered users of the Archive.</div>
</body>
</html>
"""

FFNET_HTML = """
<html>
<body>
<div id="profile_top">
<b class="xcontrast_txt">Harry Potter and Tests</b>
<a href="/u/12345/TestAuthor">TestAuthor</a>
<span class="xgray">Rated: Fiction T - English - Words: 45,678 - Chapters: 12 - Complete -
<span data-xutime="1700000000"></span>
</span>
</div>
</body>
</html>
"""

XENFORO_HTML = """
<html>
<body>
<h1 class="p-title-value">The Forum Thread</h1>
<div class="message-name"><a href="/members/forumuser.1/">ForumUser</a></div>
<time class="u-dt" datetime="2026-03-10T12:00:00+00:00">Mar 10, 2026</time>
</body>
</html>
"""

QUOTEV_HTML = """
<html>
<body>
<h1>My Quotev Story</h1>
<a href="https://www.quotev.com/quotevauthor">QuotevAuthor</a>
<time datetime="2026-05-20T10:00:00Z">May 20, 2026</time>
<p>5 pages Completed</p>
</body>
</html>
"""


def _mock_httpx_response(status_code=200, json_data=None, text_data=""):
    resp = MagicMock()
    resp.status_code = status_code
    resp.text = text_data

    if json_data is not None:
        resp.json.return_value = json_data

    return resp


def _mock_flaresolverr_response(html):
    return _mock_httpx_response(json_data={"status": "ok", "solution": {"response": html}})


@pytest.mark.asyncio
@patch("backend.services.scanner_discovery_service._ensure_scanner_ao3_session", new_callable=AsyncMock)
@patch("backend.core.config.settings")
async def test_enrich_ao3_success(mock_settings, mock_ensure_session):
    mock_settings.FLARESOLVERR_URL = "http://localhost:8191"

    mock_client = AsyncMock()
    mock_client.post.return_value = _mock_flaresolverr_response(AO3_WORK_HTML)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("httpx.AsyncClient", return_value=mock_client):
        result = await _enrich_ao3("12345")

    assert result is not None
    assert result["title"] == "The Test Fic"
    assert result["authors"] == ["AuthorOne", "AuthorTwo"]
    assert result["word_count"] == 12345
    assert result["chapters"] == "3/10"
    assert result["rating"] == "Explicit"
    assert result["is_complete"] is False
    assert result["is_restricted"] is False
    assert result["date_published"] == datetime(2026, 6, 15, tzinfo=timezone.utc)
    assert result["url"] == "https://archiveofourown.org/works/12345"


@pytest.mark.asyncio
@patch("backend.services.scanner_discovery_service._ensure_scanner_ao3_session", new_callable=AsyncMock)
@patch("backend.core.config.settings")
async def test_enrich_ao3_complete_and_restricted(mock_settings, mock_ensure_session):
    mock_settings.FLARESOLVERR_URL = "http://localhost:8191"

    mock_client = AsyncMock()
    mock_client.post.return_value = _mock_flaresolverr_response(AO3_COMPLETE_HTML)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("httpx.AsyncClient", return_value=mock_client):
        result = await _enrich_ao3("99999")

    assert result is not None
    assert result["title"] == "Complete Fic"
    assert result["chapters"] == "1/1"
    assert result["is_complete"] is True
    assert result["is_restricted"] is True


@pytest.mark.asyncio
@patch("backend.services.scanner_discovery_service._ensure_scanner_ao3_session", new_callable=AsyncMock)
@patch("backend.core.config.settings")
async def test_enrich_ao3_restricted_page(mock_settings, mock_ensure_session):
    mock_settings.FLARESOLVERR_URL = "http://localhost:8191"

    mock_client = AsyncMock()
    mock_client.post.return_value = _mock_flaresolverr_response(AO3_RESTRICTED_HTML)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("httpx.AsyncClient", return_value=mock_client):
        result = await _enrich_ao3("77777")

    assert result is not None
    assert result["title"] == "Restricted Work #77777"
    assert result["authors"] == []
    assert result["is_restricted"] is True
    assert "registered AO3 users" in result["summary"]


@pytest.mark.asyncio
@patch("backend.services.scanner_discovery_service._ensure_scanner_ao3_session", new_callable=AsyncMock)
@patch("backend.core.config.settings")
async def test_enrich_ao3_direct_fallback(mock_settings, mock_ensure_session):
    mock_settings.FLARESOLVERR_URL = ""

    mock_client = AsyncMock()
    mock_client.get.return_value = _mock_httpx_response(status_code=200, text_data=AO3_WORK_HTML)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("httpx.AsyncClient", return_value=mock_client):
        result = await _enrich_ao3("12345")

    assert result is not None
    assert result["title"] == "The Test Fic"


@pytest.mark.asyncio
async def test_enrich_fimfiction_success():
    api_response = {
        "data": {
            "attributes": {
                "title": "Friendship is Testing",
                "author": {"name": "PonyWriter"},
                "short_description": "A test story about ponies.",
                "num_words": 8000,
                "num_chapters": 4,
                "total_num_chapters": 10,
                "completion_status": "incomplete",
                "content_rating": 1,
                "date_published": "2026-04-01T00:00:00Z",
            }
        }
    }

    mock_client = AsyncMock()
    mock_client.get.return_value = _mock_httpx_response(status_code=200, json_data=api_response)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("httpx.AsyncClient", return_value=mock_client):
        result = await _enrich_fimfiction("555")

    assert result is not None
    assert result["title"] == "Friendship is Testing"
    assert result["authors"] == ["PonyWriter"]
    assert result["word_count"] == 8000
    assert result["chapters"] == "4/10"
    assert result["is_complete"] is False
    assert result["rating"] == "Teen"
    assert result["is_restricted"] is False
    assert result["url"] == "https://www.fimfiction.net/story/555"


@pytest.mark.asyncio
async def test_enrich_fimfiction_mature():
    api_response = {
        "data": {
            "attributes": {
                "title": "Mature Story",
                "author": {"name": "Author"},
                "short_description": "",
                "num_words": 1000,
                "num_chapters": 1,
                "total_num_chapters": 1,
                "completion_status": "complete",
                "content_rating": 2,
                "date_published": "2026-01-01T00:00:00Z",
            }
        }
    }

    mock_client = AsyncMock()
    mock_client.get.return_value = _mock_httpx_response(status_code=200, json_data=api_response)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("httpx.AsyncClient", return_value=mock_client):
        result = await _enrich_fimfiction("666")

    assert result["is_complete"] is True
    assert result["rating"] == "Mature"
    assert result["is_restricted"] is True


@pytest.mark.asyncio
async def test_enrich_xenforo_success():
    source_url = "https://forums.spacebattles.com/threads/test.12345"

    mock_client = AsyncMock()
    mock_client.get.return_value = _mock_httpx_response(status_code=200, text_data=XENFORO_HTML)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("httpx.AsyncClient", return_value=mock_client):
        result = await _enrich_xenforo("spacebattles", "12345", source_url)

    assert result is not None
    assert result["title"] == "The Forum Thread"
    assert result["authors"] == ["ForumUser"]
    assert result["url"] == source_url
    assert result["date_published"] == datetime(2026, 3, 10, 12, 0, tzinfo=timezone.utc)


@pytest.mark.asyncio
async def test_enrich_xenforo_unknown_site():
    result = await _enrich_xenforo("unknownforum", "1", "https://example.com")
    assert result is None


@pytest.mark.asyncio
async def test_enrich_wattpad_success():
    api_response = {
        "title": "Wattpad Love Story",
        "user": {"name": "WattpadWriter", "username": "wattpadwriter"},
        "description": "A romantic tale.",
        "length": 25000,
        "numParts": 8,
        "completed": False,
        "mature": False,
        "createDate": "2026-02-14T00:00:00Z",
    }

    mock_client = AsyncMock()
    mock_client.get.return_value = _mock_httpx_response(status_code=200, json_data=api_response)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("httpx.AsyncClient", return_value=mock_client):
        result = await _enrich_wattpad("777")

    assert result is not None
    assert result["title"] == "Wattpad Love Story"
    assert result["authors"] == ["WattpadWriter"]
    assert result["word_count"] == 25000
    assert result["chapters"] == "8/?"
    assert result["is_complete"] is False
    assert result["rating"] == "Everyone"
    assert result["is_restricted"] is False
    assert result["url"] == "https://www.wattpad.com/story/777"


@pytest.mark.asyncio
async def test_enrich_wattpad_mature_completed():
    api_response = {
        "title": "Mature Complete",
        "user": {"name": "", "username": "fallback_user"},
        "description": "x" * 600,
        "length": 50000,
        "numParts": 20,
        "completed": True,
        "mature": True,
        "modifyDate": "1700000000000",
    }

    mock_client = AsyncMock()
    mock_client.get.return_value = _mock_httpx_response(status_code=200, json_data=api_response)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("httpx.AsyncClient", return_value=mock_client):
        result = await _enrich_wattpad("888")

    assert result["is_complete"] is True
    assert result["chapters"] == "20/20"
    assert result["rating"] == "Mature"
    assert result["is_restricted"] is True
    assert result["authors"] == ["fallback_user"]
    assert len(result["summary"]) <= 503


@pytest.mark.asyncio
async def test_enrich_quotev_success():
    source_url = "https://www.quotev.com/story/999"

    mock_client = AsyncMock()
    mock_client.get.return_value = _mock_httpx_response(status_code=200, text_data=QUOTEV_HTML)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("httpx.AsyncClient", return_value=mock_client):
        result = await _enrich_quotev("999", source_url)

    assert result is not None
    assert result["title"] == "My Quotev Story"
    assert result["authors"] == ["QuotevAuthor"]
    assert result["word_count"] == 5
    assert result["chapters"] == "5/?"
    assert result["is_complete"] is True
    assert result["url"] == source_url
    assert result["date_published"] == datetime(2026, 5, 20, 10, 0, tzinfo=timezone.utc)


@pytest.mark.asyncio
@patch("backend.core.config.settings")
async def test_enrich_ffnet_success(mock_settings):
    mock_settings.FLARESOLVERR_URL = "http://localhost:8191"
    source_url = "https://www.fanfiction.net/s/12345"

    mock_response = MagicMock()
    mock_response.json.return_value = {"status": "ok", "solution": {"response": FFNET_HTML}}

    with patch("httpx.post", return_value=mock_response):
        result = await _enrich_ffnet("12345", source_url)

    assert result is not None
    assert result["title"] == "Harry Potter and Tests"
    assert result["authors"] == ["TestAuthor"]
    assert result["word_count"] == 45678
    assert result["chapters"] == "12/12"
    assert result["is_complete"] is True
    assert result["rating"] == "Teen"
    assert result["url"] == source_url


@pytest.mark.asyncio
@patch("backend.core.config.settings")
async def test_enrich_ffnet_no_flaresolverr(mock_settings):
    mock_settings.FLARESOLVERR_URL = ""

    result = await _enrich_ffnet("12345", "https://www.fanfiction.net/s/12345")
    assert result is None


@pytest.mark.asyncio
async def test_fetch_work_metadata_routing():
    with patch("backend.services.scanner_discovery_service._enrich_ao3", new_callable=AsyncMock, return_value={"title": "AO3"}) as mock_ao3:
        result = await _fetch_work_metadata("ao3", "1", "https://ao3.org/works/1")
        assert result["title"] == "AO3"
        mock_ao3.assert_called_once_with("1")

    with patch("backend.services.scanner_discovery_service._enrich_fimfiction", new_callable=AsyncMock, return_value={"title": "Fim"}) as mock_fim:
        result = await _fetch_work_metadata("fimfiction", "2", "https://fimfiction.net/story/2")
        assert result["title"] == "Fim"
        mock_fim.assert_called_once_with("2")

    with patch("backend.services.scanner_discovery_service._enrich_xenforo", new_callable=AsyncMock, return_value={"title": "SB"}) as mock_xf:
        result = await _fetch_work_metadata("spacebattles", "3", "https://forums.spacebattles.com/threads/3")
        assert result["title"] == "SB"
        mock_xf.assert_called_once_with("spacebattles", "3", "https://forums.spacebattles.com/threads/3")

    with patch("backend.services.scanner_discovery_service._enrich_xenforo", new_callable=AsyncMock, return_value={"title": "SV"}) as mock_sv:
        result = await _fetch_work_metadata("sufficientvelocity", "4", "https://forums.sufficientvelocity.com/threads/4")
        assert result["title"] == "SV"
        mock_sv.assert_called_once_with("sufficientvelocity", "4", "https://forums.sufficientvelocity.com/threads/4")

    with patch("backend.services.scanner_discovery_service._enrich_wattpad", new_callable=AsyncMock, return_value={"title": "WP"}) as mock_wp:
        result = await _fetch_work_metadata("wattpad", "5", "https://wattpad.com/story/5")
        assert result["title"] == "WP"
        mock_wp.assert_called_once_with("5")

    with patch("backend.services.scanner_discovery_service._enrich_quotev", new_callable=AsyncMock, return_value={"title": "QV"}) as mock_qv:
        result = await _fetch_work_metadata("quotev", "6", "https://quotev.com/story/6")
        assert result["title"] == "QV"
        mock_qv.assert_called_once_with("6", "https://quotev.com/story/6")

    with patch("backend.services.scanner_discovery_service._enrich_ffnet", new_callable=AsyncMock, return_value={"title": "FF"}) as mock_ff:
        result = await _fetch_work_metadata("ffnet", "7", "https://fanfiction.net/s/7")
        assert result["title"] == "FF"
        mock_ff.assert_called_once_with("7", "https://fanfiction.net/s/7")


# Test that is_poll_running returns the lock state
def test_is_poll_running():
    assert is_poll_running() is False


# Test that archive_discovery marks discovery as archived
@pytest.mark.asyncio
async def test_archive_discovery(db_session: AsyncSession):
    d = ScannerDiscovery(
        scanner_tag="ao3:Tag", source_site="ao3", source_id="1",
        source_url="https://archiveofourown.org/works/1",
        enrichment_status="enriched", title="Test Fic",
    )
    db_session.add(d)
    await db_session.flush()

    with patch("backend.services.scanner_discovery_service.import_fic_from_url", new_callable=AsyncMock) as mock_import:
        mock_import.return_value = {"fic_id": 42, "title": "Test Fic"}
        result = await archive_discovery(db_session, d.id)

    assert result["fic_id"] == 42

    refreshed = await db_session.execute(
        select(ScannerDiscovery).where(ScannerDiscovery.id == d.id)
    )
    assert refreshed.scalar_one().is_archived is True


# Test that archive_discovery raises ValueError for missing discovery
@pytest.mark.asyncio
async def test_archive_discovery_not_found(db_session: AsyncSession):
    with pytest.raises(ValueError, match="Discovery not found"):
        await archive_discovery(db_session, 99999)


# Test that bulk_archive archives multiple discoveries
@pytest.mark.asyncio
async def test_bulk_archive(db_session: AsyncSession):
    d1 = ScannerDiscovery(scanner_tag="ao3:T", source_site="ao3", source_id="1", source_url="u1", enrichment_status="enriched")
    d2 = ScannerDiscovery(scanner_tag="ao3:T", source_site="ao3", source_id="2", source_url="u2", enrichment_status="enriched")
    db_session.add_all([d1, d2])
    await db_session.flush()

    with patch("backend.services.scanner_discovery_service.import_fic_from_url", new_callable=AsyncMock) as mock_import:
        mock_import.return_value = {"fic_id": 99, "title": "Fic"}
        result = await bulk_archive(db_session, [d1.id, d2.id])

    assert result["archived"] == 2
    assert len(result["errors"]) == 0


# Test that bulk_dismiss dismisses multiple discoveries
@pytest.mark.asyncio
async def test_bulk_dismiss(db_session: AsyncSession):
    d1 = ScannerDiscovery(scanner_tag="ao3:T", source_site="ao3", source_id="1", source_url="u1")
    d2 = ScannerDiscovery(scanner_tag="ao3:T", source_site="ao3", source_id="2", source_url="u2")
    db_session.add_all([d1, d2])
    await db_session.flush()

    result = await bulk_dismiss(db_session, [d1.id, d2.id])
    assert result["dismissed"] == 2


@pytest.mark.asyncio
async def test_fetch_work_metadata_unknown_site():
    result = await _fetch_work_metadata("unknownsite", "1", "https://example.com")
    assert result is None


def test_is_poll_running_when_idle():
    assert is_poll_running() is False


@pytest.mark.asyncio
async def test_archive_discovery_success(db_session: AsyncSession):
    d = ScannerDiscovery(
        scanner_tag="ao3:A/B", source_site="ao3", source_id="123",
        source_url="https://archiveofourown.org/works/123",
        enrichment_status="enriched", title="Test Fic",
    )
    db_session.add(d)
    await db_session.flush()

    with patch("backend.services.scanner_discovery_service.import_fic_from_url", new_callable=AsyncMock) as mock_import:
        mock_import.return_value = {"fic_id": 42, "title": "Test Fic"}

        result = await archive_discovery(db_session, d.id)
        assert result["fic_id"] == 42
        assert result["title"] == "Test Fic"

    refreshed = await db_session.execute(
        select(ScannerDiscovery).where(ScannerDiscovery.id == d.id)
    )
    disc = refreshed.scalar_one()
    assert disc.is_archived is True
    assert disc.archived_fic_id == 42


@pytest.mark.asyncio
async def test_archive_discovery_not_found(db_session: AsyncSession):
    with pytest.raises(ValueError, match="Discovery not found"):
        await archive_discovery(db_session, 99999)


@pytest.mark.asyncio
async def test_archive_discovery_already_archived(db_session: AsyncSession):
    d = ScannerDiscovery(
        scanner_tag="ao3:A/B", source_site="ao3", source_id="123",
        source_url="https://archiveofourown.org/works/123",
        is_archived=True,
    )
    db_session.add(d)
    await db_session.flush()

    with pytest.raises(ValueError, match="already archived"):
        await archive_discovery(db_session, d.id)


@pytest.mark.asyncio
async def test_bulk_archive_success(db_session: AsyncSession):
    d1 = ScannerDiscovery(
        scanner_tag="ao3:T", source_site="ao3", source_id="1",
        source_url="u1", enrichment_status="enriched",
    )
    d2 = ScannerDiscovery(
        scanner_tag="ao3:T", source_site="ao3", source_id="2",
        source_url="u2", enrichment_status="enriched",
    )
    db_session.add_all([d1, d2])
    await db_session.flush()

    with patch("backend.services.scanner_discovery_service.import_fic_from_url", new_callable=AsyncMock) as mock_import:
        mock_import.return_value = {"fic_id": 99, "title": "Fic"}

        result = await bulk_archive(db_session, [d1.id, d2.id])
        assert result["archived"] == 2
        assert result["errors"] == []


@pytest.mark.asyncio
async def test_bulk_dismiss_success(db_session: AsyncSession):
    d1 = ScannerDiscovery(
        scanner_tag="ao3:T", source_site="ao3", source_id="1", source_url="u1",
    )
    d2 = ScannerDiscovery(
        scanner_tag="ao3:T", source_site="ao3", source_id="2", source_url="u2",
    )
    db_session.add_all([d1, d2])
    await db_session.flush()

    result = await bulk_dismiss(db_session, [d1.id, d2.id])
    assert result["dismissed"] == 2

    r1 = await db_session.execute(
        select(ScannerDiscovery).where(ScannerDiscovery.id == d1.id)
    )
    assert r1.scalar_one().is_dismissed is True

    r2 = await db_session.execute(
        select(ScannerDiscovery).where(ScannerDiscovery.id == d2.id)
    )
    assert r2.scalar_one().is_dismissed is True
