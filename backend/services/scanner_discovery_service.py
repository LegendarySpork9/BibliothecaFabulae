# Load libraries
import asyncio
import json
import logging
import os
import sqlite3
from datetime import datetime, timezone

from sqlalchemy import func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.utils import utcnow
from backend.models.scanner import ScannerDiscovery, ScannerSyncState
from backend.services.scanner_config_service import _get_config_path, _read_config_file, resolve_scanner_db_path

logger = logging.getLogger(__name__)

_poll_lock = asyncio.Lock()

SCANNER_FLARESOLVERR_SESSION = "ScannerEnrichment"
_scanner_ao3_authenticated = False


# Authenticates a dedicated FlareSolverr session for scanner AO3 enrichment
async def _ensure_scanner_ao3_session() -> bool:
    global _scanner_ao3_authenticated

    if _scanner_ao3_authenticated:
        return True

    from backend.core.config import settings as app_settings

    if not app_settings.FLARESOLVERR_URL:
        return False

    from backend.core.database import async_session
    from backend.services.source_service import get_source_credentials

    async with async_session() as db:
        auth_data = await get_source_credentials(db, "ao3")

    if not auth_data:
        logger.debug("Scanner AO3 auth skipped: no AO3 credentials available")
        return False

    try:
        creds = json.loads(auth_data)
        username = creds.get("username", "").strip()
        password = creds.get("password", "").strip()

    except (json.JSONDecodeError, AttributeError):
        logger.debug("Scanner AO3 auth skipped: failed to parse credentials")
        return False

    if not username or not password:
        logger.debug("Scanner AO3 auth skipped: no AO3 credentials")
        return False

    import re
    import time
    import httpx

    try:
        async with httpx.AsyncClient(timeout=120) as client:
            try:
                await client.post(f"{app_settings.FLARESOLVERR_URL}/v1", json={
                    "cmd": "sessions.destroy",
                    "session": SCANNER_FLARESOLVERR_SESSION,
                })

            except Exception:
                pass

            create_resp = await client.post(f"{app_settings.FLARESOLVERR_URL}/v1", json={
                "cmd": "sessions.create",
                "session": SCANNER_FLARESOLVERR_SESSION,
            })

            if create_resp.json().get("status") != "ok":
                logger.error("Scanner AO3 auth: failed to create FlareSolverr session", extra={"event_type": "scanner", "source_site": "ao3"})
                return False

            get_resp = await client.post(f"{app_settings.FLARESOLVERR_URL}/v1", json={
                "cmd": "request.get",
                "url": "https://archiveofourown.org/users/login",
                "maxTimeout": 60000,
                "session": SCANNER_FLARESOLVERR_SESSION,
            })
            get_data = get_resp.json()

            if get_data.get("status") != "ok":
                logger.error("Scanner AO3 auth: FlareSolverr GET login page failed", extra={"event_type": "scanner", "source_site": "ao3"})
                return False

            html = get_data["solution"]["response"]
            fs_cookies = get_data["solution"].get("cookies", [])
            user_agent = get_data["solution"].get("userAgent", "")

            token_match = re.search(r'name="csrf-token"\s+content="([^"]+)"', html)

            if not token_match:
                token_match = re.search(r'name="authenticity_token"[^>]*value="([^"]+)"', html)

            if not token_match:
                logger.error("Scanner AO3 auth: could not find CSRF token", extra={"event_type": "scanner", "source_site": "ao3"})
                return False

            token = token_match.group(1)
            cookie_header = "; ".join(f"{c['name']}={c['value']}" for c in fs_cookies)

            from backend.downloader.fanficfare_wrapper import _ao3_curl_login

            auth_cookies = await asyncio.to_thread(
                _ao3_curl_login, username, password, token, cookie_header, user_agent,
            )

            if auth_cookies is None:
                return False

            inject_resp = await client.post(f"{app_settings.FLARESOLVERR_URL}/v1", json={
                "cmd": "request.get",
                "url": "https://archiveofourown.org/",
                "maxTimeout": 60000,
                "session": SCANNER_FLARESOLVERR_SESSION,
                "cookies": auth_cookies,
            })

            if inject_resp.json().get("status") != "ok":
                logger.error("Scanner AO3 auth: failed to inject cookies", extra={"event_type": "scanner", "source_site": "ao3"})
                return False

            _scanner_ao3_authenticated = True
            logger.info("Scanner AO3 auth: session authenticated successfully", extra={"event_type": "scanner", "source_site": "ao3"})
            return True

    except Exception:
        logger.exception("Scanner AO3 auth failed")
        return False


SITE_URL_TEMPLATES = {
    "ao3": "https://archiveofourown.org/works/{work_id}",
    "fimfiction": "https://www.fimfiction.net/story/{work_id}",
    "spacebattles": "https://forums.spacebattles.com/threads/{work_id}",
    "sufficientvelocity": "https://forums.sufficientvelocity.com/threads/{work_id}",
    "wattpad": "https://www.wattpad.com/story/{work_id}",
    "quotev": "https://www.quotev.com/story/{work_id}",
    "ffnet": "https://www.fanfiction.net/s/{work_id}",
}


# Returns whether a scanner poll is currently in progress
def is_poll_running() -> bool:
    return _poll_lock.locked()


# Runs a full poll cycle: discovers new works then enriches pending ones
async def run_poll_cycle(db: AsyncSession) -> tuple[int, int]:
    if _poll_lock.locked():
        logger.info("Scanner poll skipped: another poll is already running", extra={"event_type": "scanner"})
        return 0, 0

    async with _poll_lock:
        global _scanner_ao3_authenticated
        _scanner_ao3_authenticated = False

        logger.info("Poll cycle started", extra={"event_type": "scanner"})
        new_count = await _poll_scanner_inner(db)
        logger.info("Poll cycle: poll complete, starting enrichment", extra={"event_type": "scanner", "details": json.dumps({"new_discoveries": new_count})})
        enriched = await _enrich_discoveries_inner(db)
        logger.info("Poll cycle complete", extra={"event_type": "scanner", "details": json.dumps({"new_discoveries": new_count, "enriched": enriched})})
        return new_count, enriched


# Public wrapper for polling the scanner database for new works
async def poll_scanner_for_new_works(db: AsyncSession) -> int:
    return await _poll_scanner_inner(db)


# Reads the scanner database and creates discovery rows for unseen works
async def _poll_scanner_inner(db: AsyncSession = None) -> int:
    logger.info("Scanner poll started", extra={"event_type": "scanner"})

    from backend.core.database import async_session as _async_session

    async with _async_session() as cfg_session:
        config_path = await _get_config_path(cfg_session)

    if not config_path:
        logger.debug("Scanner poll skipped: no config path configured")
        return 0

    config = _read_config_file(config_path)

    if config is None:
        logger.warning("Scanner poll skipped: config file unreadable", extra={"event_type": "scanner", "details": json.dumps({"config_path": config_path})})
        return 0

    scanner_db_path, db_status = resolve_scanner_db_path(config_path, config)

    if scanner_db_path is None:
        logger.warning("Scanner poll skipped: scanner database not found", extra={"event_type": "scanner", "details": json.dumps({"reason": db_status})})
        return 0

    try:
        scanner_conn = sqlite3.connect(scanner_db_path)
        scanner_cursor = scanner_conn.cursor()

    except Exception as e:
        logger.error("Scanner poll skipped: failed to open scanner database", extra={"event_type": "scanner", "details": json.dumps({"db_path": scanner_db_path, "error": str(e)})})
        return 0

    try:
        scanner_cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='ScannerTag'")

        if scanner_cursor.fetchone() is None:
            logger.warning("Scanner poll skipped: ScannerTag table not found", extra={"event_type": "scanner", "details": json.dumps({"db_path": scanner_db_path})})
            return 0

        scanner_cursor.execute("SELECT Id, Tag FROM ScannerTag ORDER BY Id")
        tags = scanner_cursor.fetchall()

        logger.info("Scanner poll: found %d tags to check", len(tags), extra={"event_type": "scanner", "details": json.dumps({"tags_count": len(tags)})})
        total_new = 0

        from backend.core.database import async_session

        for tag_id, tag_key in tags:
            site = tag_key.split(":", 1)[0] if ":" in tag_key else "unknown"

            scanner_cursor.execute(
                "SELECT COUNT(*) FROM SeenWorks WHERE ScannerTagId = ?", (tag_id,)
            )
            current_count = scanner_cursor.fetchone()[0] or 0

            async with async_session() as tag_session:
                sync_result = await tag_session.execute(
                    select(ScannerSyncState).where(ScannerSyncState.scanner_tag == tag_key)
                )
                sync_state = sync_result.scalar_one_or_none()
                last_count = sync_state.last_seen_work_count if sync_state else 0

                if current_count <= last_count:
                    if sync_state:
                        sync_state.last_checked = utcnow()
                        await tag_session.commit()

                    continue

                scanner_cursor.execute(
                    "SELECT WorkId FROM SeenWorks WHERE ScannerTagId = ? ORDER BY Id DESC LIMIT ?",
                    (tag_id, current_count - last_count),
                )
                new_work_ids = [row[0] for row in scanner_cursor.fetchall()]

                logger.info("Scanner poll: new works found for tag '%s'", tag_key, extra={"event_type": "scanner", "details": json.dumps({"tag": tag_key, "new_works": len(new_work_ids), "total": current_count, "previously_seen": last_count})})

                for work_id in new_work_ids:
                    existing = await tag_session.execute(
                        select(ScannerDiscovery).where(
                            ScannerDiscovery.scanner_tag == tag_key,
                            ScannerDiscovery.source_site == site,
                            ScannerDiscovery.source_id == str(work_id),
                        )
                    )

                    if existing.scalar_one_or_none() is not None:
                        continue

                    url_template = SITE_URL_TEMPLATES.get(site, "")
                    source_url = url_template.format(work_id=work_id) if url_template else ""

                    discovery = ScannerDiscovery(
                        scanner_tag=tag_key,
                        source_site=site,
                        source_id=str(work_id),
                        source_url=source_url,
                        enrichment_status="pending",
                    )
                    tag_session.add(discovery)
                    total_new += 1

                if sync_state is None:
                    sync_state = ScannerSyncState(
                        scanner_tag=tag_key,
                        last_seen_work_count=current_count,
                        last_checked=utcnow(),
                    )
                    tag_session.add(sync_state)

                else:
                    sync_state.last_seen_work_count = current_count
                    sync_state.last_checked = utcnow()

                await tag_session.commit()

    finally:
        scanner_conn.close()

    if total_new:
        logger.info("Scanner poll complete: %d new discoveries", total_new, extra={"event_type": "scanner", "details": json.dumps({"new_discoveries": total_new, "tags_checked": len(tags)})})

    else:
        logger.info("Scanner poll complete: no new discoveries", extra={"event_type": "scanner", "details": json.dumps({"tags_checked": len(tags)})})

    return total_new


# Groups discoveries by enrichment status and returns counts
def _count_by_status(discoveries) -> list[tuple[str, int]]:
    counts: dict[str, int] = {}

    for d in discoveries:
        counts[d.enrichment_status] = counts.get(d.enrichment_status, 0) + 1

    return list(counts.items())


# Public wrapper for enriching pending discoveries with metadata
async def enrich_pending_discoveries(db: AsyncSession) -> int:
    return await _enrich_discoveries_inner(db)


# Fetches metadata for all pending and failed discoveries from their source sites
async def _enrich_discoveries_inner(db: AsyncSession) -> int:
    logger.info("Enrichment started", extra={"event_type": "enrichment"})
    result = await db.execute(
        select(
            ScannerDiscovery.id,
            ScannerDiscovery.source_site,
            ScannerDiscovery.source_id,
            ScannerDiscovery.source_url,
            ScannerDiscovery.enrichment_status,
        )
        .where(ScannerDiscovery.enrichment_status.in_(["pending", "failed"]))
        .order_by(ScannerDiscovery.created_at)
    )
    pending_items = result.all()

    if not pending_items:
        logger.info("Enrichment complete: no pending discoveries", extra={"event_type": "enrichment"})
        return 0

    logger.info("Enriching %d discoveries", len(pending_items), extra={"event_type": "enrichment", "details": json.dumps({"pending_count": len(pending_items)})})
    enriched = 0
    total = len(pending_items)

    for idx, (disc_id, source_site, source_id, source_url, _) in enumerate(pending_items, 1):
        metadata = None
        error_msg = None

        logger.info("Enriching discovery: fetching metadata", extra={"event_type": "enrichment", "source_site": source_site, "details": json.dumps({"index": f"{idx}/{total}", "source_id": source_id})})

        max_retries = 2

        for attempt in range(1, max_retries + 1):
            try:
                metadata = await _fetch_work_metadata(source_site, source_id, source_url)

                if metadata is None:
                    error_msg = "No metadata returned"
                    logger.warning("Enrichment returned no metadata", extra={"event_type": "enrichment", "source_site": source_site, "details": json.dumps({"index": f"{idx}/{total}", "source_id": source_id})})

                break

            except Exception as e:
                error_msg = str(e)[:500]

                if attempt < max_retries:
                    logger.warning("Enrichment attempt failed, retrying", extra={"event_type": "enrichment", "source_site": source_site, "details": json.dumps({"index": f"{idx}/{total}", "attempt": attempt, "source_id": source_id, "error": str(e)})})
                    await asyncio.sleep(3)

                else:
                    logger.error("Enrichment failed after all attempts", extra={"event_type": "enrichment", "source_site": source_site, "details": json.dumps({"index": f"{idx}/{total}", "source_id": source_id, "attempts": max_retries, "error": str(e)})})

        try:
            from backend.core.database import async_session

            async with async_session() as write_session:
                row_result = await write_session.execute(
                    select(ScannerDiscovery).where(ScannerDiscovery.id == disc_id)
                )
                discovery = row_result.scalar_one_or_none()

                if discovery is None:
                    continue

                if metadata and metadata.get("_not_found"):
                    discovery.enrichment_status = "not_found"
                    discovery.enrichment_error = None
                    logger.info("Enrichment: work no longer exists", extra={"event_type": "enrichment", "source_site": source_site, "details": json.dumps({"index": f"{idx}/{total}", "source_id": source_id})})

                elif metadata:
                    discovery.title = metadata.get("title")
                    discovery.authors_json = json.dumps(metadata.get("authors", []))
                    discovery.summary = metadata.get("summary")
                    discovery.word_count = metadata.get("word_count")
                    discovery.chapter_count = metadata.get("chapters")
                    discovery.is_complete = metadata.get("is_complete")
                    discovery.completion_status = "complete" if metadata.get("is_complete") else "unknown"
                    discovery.rating = metadata.get("rating")
                    discovery.is_restricted = metadata.get("is_restricted", False)

                    if metadata.get("date_published"):
                        discovery.date_posted = metadata["date_published"]

                    if metadata.get("url"):
                        discovery.source_url = metadata["url"]

                    discovery.enrichment_status = "enriched"
                    discovery.enrichment_error = None
                    enriched += 1
                    logger.info("Enrichment successful: %s", metadata.get("title", "untitled"), extra={"event_type": "enrichment", "source_site": source_site, "details": json.dumps({"index": f"{idx}/{total}", "source_id": source_id, "title": metadata.get("title", "untitled")})})

                else:
                    discovery.enrichment_status = "failed"
                    discovery.enrichment_error = error_msg

                await write_session.commit()

        except Exception as e:
            logger.error("Enrichment DB update failed", extra={"event_type": "enrichment", "details": json.dumps({"discovery_id": disc_id, "error": str(e)})})

    if enriched:
        try:
            from backend.core.database import async_session
            from backend.services.notification_service import create_notification

            async with async_session() as notif_session:
                await create_notification(
                    notif_session,
                    type="scanner_new_works",
                    title="New Works Discovered",
                    message=f"{enriched} new work{'s' if enriched != 1 else ''} found by the Archive Scanner.",
                    severity="info",
                )
                await notif_session.commit()

        except Exception:
            logger.warning("Failed to create scanner notification", extra={"event_type": "scanner"})

    logger.info("Enrichment complete", extra={"event_type": "enrichment", "details": json.dumps({"enriched": enriched, "total": total})})
    return enriched


# Routes metadata fetching to the appropriate site-specific enrichment handler
async def _fetch_work_metadata(site: str, work_id: str, source_url: str) -> dict | None:
    if site == "ao3":
        return await _enrich_ao3(work_id)
    
    elif site == "fimfiction":
        return await _enrich_fimfiction(work_id)
    
    elif site in ("spacebattles", "sufficientvelocity"):
        return await _enrich_xenforo(site, work_id, source_url)
    
    elif site == "wattpad":
        return await _enrich_wattpad(work_id)
    
    elif site == "quotev":
        return await _enrich_quotev(work_id, source_url)
    
    elif site == "ffnet":
        return await _enrich_ffnet(work_id, source_url)
    
    else:
        logger.warning("No enrichment handler for site", extra={"event_type": "enrichment", "source_site": site})
        return None


# Fetches metadata for an AO3 work via FlareSolverr or direct HTTP
async def _enrich_ao3(work_id: str) -> dict | None:
    import re

    import httpx
    from bs4 import BeautifulSoup

    from backend.core.config import settings as app_settings

    url = f"https://archiveofourown.org/works/{work_id}?view_adult=true"
    html = None

    if app_settings.FLARESOLVERR_URL:
        await _ensure_scanner_ao3_session()

        try:
            async with httpx.AsyncClient(timeout=90) as client:
                resp = await client.post(
                    f"{app_settings.FLARESOLVERR_URL}/v1",
                    json={
                        "cmd": "request.get",
                        "url": url,
                        "session": SCANNER_FLARESOLVERR_SESSION,
                        "maxTimeout": 60000,
                    },
                )
                data = resp.json()

                if data.get("status") == "ok":
                    status_code = data["solution"].get("status", 200)

                    if status_code == 404:
                        return {"_not_found": True}

                    html = data["solution"]["response"]

        except Exception as e:
            logger.warning("AO3 enrichment: FlareSolverr fetch failed", extra={"event_type": "enrichment", "source_site": "ao3", "details": json.dumps({"work_id": work_id, "error": str(e)})})

    if html is None:
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                resp = await client.get(url, follow_redirects=True)

                if resp.status_code == 200:
                    html = resp.text

                elif resp.status_code == 404:
                    return {"_not_found": True}

                else:
                    logger.warning("AO3 enrichment: unexpected HTTP status", extra={"event_type": "enrichment", "source_site": "ao3", "details": json.dumps({"work_id": work_id, "status_code": resp.status_code})})
                    return None
                
        except Exception as e:
            logger.warning("AO3 enrichment: direct fetch failed", extra={"event_type": "enrichment", "source_site": "ao3", "details": json.dumps({"work_id": work_id, "error": str(e)})})
            return None

    try:
        soup = BeautifulSoup(html, "html.parser")

        error_heading = soup.select_one("h2.heading")

        if error_heading and "error 404" in error_heading.get_text().lower():
            return {"_not_found": True}

        deleted_notice = soup.select_one(".flash.error")

        if deleted_notice:
            notice_text = deleted_notice.get_text().lower()
            
            if "deleted" in notice_text or "not found" in notice_text:
                return {"_not_found": True}

        restricted_notice = soup.select_one("#signin, .flash.error")

        if restricted_notice and "registered users" in restricted_notice.get_text().lower():
            return {
                "title": f"Restricted Work #{work_id}",
                "authors": [],
                "summary": "This work is only available to registered AO3 users.",
                "url": f"https://archiveofourown.org/works/{work_id}",
                "word_count": 0,
                "chapters": "?/?",
                "is_complete": False,
                "rating": "Not Rated",
                "is_restricted": True,
                "date_published": None,
            }

        title_el = soup.select_one("h2.title")
        title = title_el.get_text(strip=True) if title_el else "Untitled"

        author_els = soup.select("a[rel='author']")
        authors = [a.get_text(strip=True) for a in author_els] or ["Anonymous"]

        summary_el = soup.select_one(".summary .userstuff")
        summary = summary_el.get_text(strip=True) if summary_el else ""

        rating_el = soup.select_one("dd.rating.tags a")
        rating = rating_el.get_text(strip=True) if rating_el else "Not Rated"

        word_count = 0
        stats_dd = soup.select_one("dd.words")

        if stats_dd:
            word_text = stats_dd.get_text(strip=True).replace(",", "")

            if word_text.isdigit():
                word_count = int(word_text)

        chapters_text = "?/?"
        chapters_dd = soup.select_one("dd.chapters")

        if chapters_dd:
            chapters_text = chapters_dd.get_text(strip=True)

        is_complete = False
        ch_match = re.match(r"(\d+)/(\d+)", chapters_text)

        if ch_match and ch_match.group(1) == ch_match.group(2):
            is_complete = True

        is_restricted = soup.select_one("img.restricted") is not None

        date_published = None
        date_dd = soup.select_one("dd.published")

        if date_dd:
            try:
                date_published = datetime.strptime(date_dd.get_text(strip=True), "%Y-%m-%d").replace(tzinfo=timezone.utc)

            except ValueError:
                pass

        return {
            "title": title,
            "authors": authors,
            "summary": summary,
            "url": f"https://archiveofourown.org/works/{work_id}",
            "word_count": word_count,
            "chapters": chapters_text,
            "is_complete": is_complete,
            "rating": rating,
            "is_restricted": is_restricted,
            "date_published": date_published,
        }

    except Exception as e:
        logger.warning("AO3 enrichment: HTML parse failed", extra={"event_type": "enrichment", "source_site": "ao3", "details": json.dumps({"work_id": work_id, "error": str(e)})})
        return None


# Fetches metadata for a Fimfiction story via the REST API
async def _enrich_fimfiction(work_id: str) -> dict | None:
    import httpx

    try:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.get(
                f"https://www.fimfiction.net/api/v2/stories/{work_id}",
                headers={"Accept": "application/json"},
            )

            if resp.status_code == 404:
                return {"_not_found": True}

            if resp.status_code != 200:
                return None

            data = resp.json()
            story = data.get("data", {})
            attrs = story.get("attributes", {})

            num_chapters = attrs.get("num_chapters", 0)
            total_chapters = attrs.get("total_num_chapters")
            chapters = f"{num_chapters}/{total_chapters or '?'}"

            status = attrs.get("completion_status", "incomplete")
            is_complete = status == "complete"

            content_rating_map = {0: "Everyone", 1: "Teen", 2: "Mature", 3: "Everyone"}
            rating_value = attrs.get("content_rating", 0)

            date_published = None
            raw_date = attrs.get("date_published")

            if raw_date:
                date_published = datetime.fromisoformat(raw_date.replace("Z", "+00:00"))

            return {
                "title": attrs.get("title", "Untitled"),
                "authors": [attrs.get("author", {}).get("name", "Unknown")],
                "summary": attrs.get("short_description", ""),
                "url": f"https://www.fimfiction.net/story/{work_id}",
                "word_count": attrs.get("num_words", 0),
                "chapters": chapters,
                "is_complete": is_complete,
                "rating": content_rating_map.get(rating_value, "Not Rated"),
                "is_restricted": rating_value >= 2,
                "date_published": date_published,
            }

    except Exception as e:
        logger.warning("Fimfiction enrichment failed", extra={"event_type": "enrichment", "source_site": "fimfiction", "details": json.dumps({"work_id": work_id, "error": str(e)})})
        return None


# Fetches metadata for a SpaceBattles or Sufficient Velocity thread
async def _enrich_xenforo(site: str, work_id: str, source_url: str) -> dict | None:
    import feedparser
    import httpx

    base_urls = {
        "spacebattles": "https://forums.spacebattles.com",
        "sufficientvelocity": "https://forums.sufficientvelocity.com",
    }
    base = base_urls.get(site, "")

    if not base:
        return None

    try:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.get(f"{source_url}")

            if resp.status_code == 404:
                return {"_not_found": True}

            if resp.status_code != 200:
                return None

            from bs4 import BeautifulSoup
            import re

            soup = BeautifulSoup(resp.text, "html.parser")
            title_el = soup.select_one("h1.p-title-value")
            title = title_el.get_text(strip=True) if title_el else "Untitled"

            author_el = soup.select_one(".message-name a")
            author = author_el.get_text(strip=True) if author_el else "Unknown"

            date_el = soup.select_one("time.u-dt[datetime]")
            date_published = None

            if date_el:
                try:
                    date_published = datetime.fromisoformat(
                        date_el["datetime"].replace("Z", "+00:00")
                    )

                except (ValueError, TypeError):
                    pass

            return {
                "title": title,
                "authors": [author],
                "summary": "",
                "url": source_url,
                "word_count": 0,
                "chapters": "?/?",
                "is_complete": False,
                "rating": "Not Rated",
                "is_restricted": False,
                "date_published": date_published,
            }

    except Exception as e:
        logger.warning("XenForo enrichment failed", extra={"event_type": "enrichment", "source_site": site, "details": json.dumps({"work_id": work_id, "error": str(e)})})
        return None


# Fetches metadata for a Wattpad story via the undocumented API
async def _enrich_wattpad(work_id: str) -> dict | None:
    import httpx

    try:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.get(
                f"https://www.wattpad.com/api/v3/stories/{work_id}",
            )

            if resp.status_code == 404:
                return {"_not_found": True}

            if resp.status_code != 200:
                return None

            story = resp.json()
            num_parts = story.get("numParts", 0)
            completed = story.get("completed", False)
            chapters = f"{num_parts}/{'?' if not completed else num_parts}"
            is_mature = story.get("mature", False)
            user = story.get("user", {})
            author = user.get("name", "") or user.get("username", "Unknown")

            date_published = None
            date_raw = story.get("modifyDate") or story.get("createDate")

            if date_raw:
                date_raw = str(date_raw)

                if date_raw.isdigit():
                    ts = int(date_raw)

                    if ts > 1e12:
                        ts = ts // 1000

                    date_published = datetime.fromtimestamp(ts, tz=timezone.utc)

                else:
                    date_published = datetime.fromisoformat(date_raw.replace("Z", "+00:00"))

            summary = story.get("description", "")

            if summary and len(summary) > 500:
                summary = summary[:500].rsplit(" ", 1)[0] + "..."

            return {
                "title": story.get("title", "Untitled"),
                "authors": [author],
                "summary": summary,
                "url": f"https://www.wattpad.com/story/{work_id}",
                "word_count": story.get("length", 0),
                "chapters": chapters,
                "is_complete": completed,
                "rating": "Mature" if is_mature else "Everyone",
                "is_restricted": is_mature,
                "date_published": date_published,
            }

    except Exception as e:
        logger.warning("Wattpad enrichment failed", extra={"event_type": "enrichment", "source_site": "wattpad", "details": json.dumps({"work_id": work_id, "error": str(e)})})
        return None


# Fetches metadata for a Quotev story by scraping the story page
async def _enrich_quotev(work_id: str, source_url: str) -> dict | None:
    import re

    import httpx
    from bs4 import BeautifulSoup

    try:
        async with httpx.AsyncClient(timeout=30, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        }) as client:
            resp = await client.get(source_url)

            if resp.status_code == 404:
                return {"_not_found": True}

            if resp.status_code != 200:
                return None

            soup = BeautifulSoup(resp.text, "html.parser")
            title_el = soup.select_one("h1")
            title = title_el.get_text(strip=True) if title_el else "Untitled"

            author = "Unknown"

            for link in soup.select("a"):
                href = link.get("href", "")

                if re.match(r"^https://www\.quotev\.com/[a-zA-Z0-9_]+$", href) and "/story" not in href:
                    author = link.get_text(strip=True)
                    break

            date_published = None
            time_el = soup.select_one("time[datetime]")

            if time_el:
                try:
                    date_published = datetime.fromisoformat(
                        time_el["datetime"].replace("Z", "+00:00")
                    )

                except (ValueError, TypeError):
                    pass

            page_text = soup.get_text()
            page_count = 0
            pages_match = re.search(r"(\d+)\s*pages?", page_text, re.IGNORECASE)

            if pages_match:
                page_count = int(pages_match.group(1))

            is_complete = "Completed" in page_text

            return {
                "title": title,
                "authors": [author],
                "summary": "",
                "url": source_url,
                "word_count": page_count,
                "chapters": f"{page_count}/?",
                "is_complete": is_complete,
                "rating": "Not Rated",
                "is_restricted": False,
                "date_published": date_published,
            }

    except Exception as e:
        logger.warning("Quotev enrichment failed", extra={"event_type": "enrichment", "source_site": "quotev", "details": json.dumps({"work_id": work_id, "error": str(e)})})
        return None


# Fetches metadata for an FFNet story via FlareSolverr
async def _enrich_ffnet(work_id: str, source_url: str) -> dict | None:
    import asyncio
    import re

    from bs4 import BeautifulSoup

    from backend.core.config import settings as app_settings

    if not app_settings.FLARESOLVERR_URL:
        logger.debug("FFNet enrichment requires FlareSolverr")
        return None

    def _fetch():
        import httpx as httpx_sync

        try:
            resp = httpx_sync.post(
                f"{app_settings.FLARESOLVERR_URL}/v1",
                json={
                    "cmd": "request.get",
                    "url": source_url,
                    "maxTimeout": 60000,
                },
                timeout=90,
            )
            data = resp.json()

            if data.get("status") != "ok":
                return None

            status_code = data["solution"].get("status", 200)

            if status_code == 404:
                return {"_not_found": True}

            html = data["solution"]["response"]
            soup = BeautifulSoup(html, "html.parser")

            title_el = soup.select_one("#profile_top b.xcontrast_txt")
            title = title_el.get_text(strip=True) if title_el else "Untitled"

            author = "Unknown"

            for link in soup.select("#profile_top a"):
                href = link.get("href", "")

                if href.startswith("/u/"):
                    author = link.get_text(strip=True)
                    break

            meta_el = soup.select_one("#profile_top .xgray")
            meta_text = meta_el.get_text() if meta_el else ""

            rating_match = re.search(r"Rated:\s*(?:Fiction\s+)?([KTMA][+]?)", meta_text)
            rating_map = {"K": "General", "K+": "General", "T": "Teen", "M": "Mature"}
            rating = rating_map.get(rating_match.group(1), "Not Rated") if rating_match else "Not Rated"

            words_match = re.search(r"Words:\s*([\d,]+)", meta_text)
            word_count = int(words_match.group(1).replace(",", "")) if words_match else 0

            chapters_match = re.search(r"Chapters:\s*([\d,]+)", meta_text)
            chapters_posted = int(chapters_match.group(1).replace(",", "")) if chapters_match else 1

            is_complete = "Complete" in meta_text

            date_published = None

            if meta_el:
                spans = meta_el.select("span[data-xutime]")

                if spans:
                    timestamps = []

                    for span in spans:
                        try:
                            timestamps.append(int(span["data-xutime"]))

                        except (ValueError, KeyError):
                            pass
                        
                    if timestamps:
                        date_published = datetime.fromtimestamp(max(timestamps), tz=timezone.utc)

            return {
                "title": title,
                "authors": [author],
                "summary": "",
                "url": source_url,
                "word_count": word_count,
                "chapters": f"{chapters_posted}/{'?' if not is_complete else chapters_posted}",
                "is_complete": is_complete,
                "rating": rating,
                "is_restricted": False,
                "date_published": date_published,
            }

        except Exception as e:
            logger.warning("FFNet enrichment failed", extra={"event_type": "enrichment", "source_site": "ffnet", "details": json.dumps({"work_id": work_id, "error": str(e)})})
            return None

    return await asyncio.to_thread(_fetch)


# Retrieves a paginated list of scanner discoveries with optional filters
async def get_discoveries(
    db: AsyncSession,
    tag_filter: str | None = None,
    show_archived: bool = False,
    show_dismissed: bool = False,
    limit: int = 50,
    offset: int = 0,
) -> dict:
    query = select(ScannerDiscovery)
    count_query = select(func.count(ScannerDiscovery.id))

    query = query.where(ScannerDiscovery.enrichment_status != "not_found")
    count_query = count_query.where(ScannerDiscovery.enrichment_status != "not_found")

    if not show_archived:
        query = query.where(ScannerDiscovery.is_archived == False)  # noqa: E712
        count_query = count_query.where(ScannerDiscovery.is_archived == False)  # noqa: E712

    if not show_dismissed:
        query = query.where(ScannerDiscovery.is_dismissed == False)  # noqa: E712
        count_query = count_query.where(ScannerDiscovery.is_dismissed == False)  # noqa: E712

    if tag_filter:
        query = query.where(ScannerDiscovery.scanner_tag == tag_filter)
        count_query = count_query.where(ScannerDiscovery.scanner_tag == tag_filter)

    query = query.order_by(ScannerDiscovery.created_at.desc()).offset(offset).limit(limit)

    result = await db.execute(query)
    discoveries = result.scalars().all()

    total_result = await db.execute(count_query)
    total = total_result.scalar()

    items = []

    for d in discoveries:
        items.append({
            "id": d.id,
            "scanner_tag": d.scanner_tag,
            "source_site": d.source_site,
            "source_id": d.source_id,
            "source_url": d.source_url,
            "title": d.title,
            "authors": json.loads(d.authors_json) if d.authors_json else [],
            "summary": d.summary,
            "word_count": d.word_count,
            "chapter_count": d.chapter_count,
            "is_complete": d.is_complete,
            "completion_status": d.completion_status,
            "rating": d.rating,
            "is_restricted": d.is_restricted,
            "date_posted": d.date_posted.isoformat() if d.date_posted else None,
            "is_archived": d.is_archived,
            "is_dismissed": d.is_dismissed,
            "archived_fic_id": d.archived_fic_id,
            "enrichment_status": d.enrichment_status,
            "enrichment_error": d.enrichment_error,
            "created_at": d.created_at.isoformat() if d.created_at else None,
        })

    return {"items": items, "total": total}


# Archives a discovery by importing the work into the library
async def archive_discovery(db: AsyncSession, discovery_id: int) -> dict:
    result = await db.execute(
        select(ScannerDiscovery).where(ScannerDiscovery.id == discovery_id)
    )
    discovery = result.scalar_one_or_none()

    if discovery is None:
        raise ValueError("Discovery not found")

    if discovery.is_archived:
        raise ValueError("Discovery already archived")

    logger.info("Archiving discovery %d (%s/%s)", discovery_id, discovery.source_site, discovery.source_id, extra={"event_type": "scanner", "source_site": discovery.source_site})

    from backend.services.import_service import import_fic_from_url

    fic_result = await import_fic_from_url(db, discovery.source_url)
    discovery.is_archived = True
    discovery.archived_fic_id = fic_result["fic_id"]
    await db.flush()

    logger.info(
        'Discovery archived: "%s"', fic_result["title"],
        extra={"event_type": "scanner", "source_site": discovery.source_site},
    )

    return {
        "discovery_id": discovery.id,
        "fic_id": fic_result["fic_id"],
        "title": fic_result["title"],
    }


# Marks a discovery as dismissed so it no longer appears in the feed
async def dismiss_discovery(db: AsyncSession, discovery_id: int) -> dict:
    result = await db.execute(
        select(ScannerDiscovery).where(ScannerDiscovery.id == discovery_id)
    )
    discovery = result.scalar_one_or_none()

    if discovery is None:
        raise ValueError("Discovery not found")

    logger.info("Dismissing discovery %d (%s/%s)", discovery_id, discovery.source_site, discovery.source_id, extra={"event_type": "scanner", "source_site": discovery.source_site})

    discovery.is_dismissed = True
    await db.flush()

    logger.info("Discovery dismissed: %d (%s/%s)", discovery_id, discovery.source_site, discovery.source_id, extra={"event_type": "scanner", "source_site": discovery.source_site})

    return {"success": True}


# Dismisses multiple discoveries at once
async def bulk_dismiss(db: AsyncSession, discovery_ids: list[int]) -> dict:
    logger.info("Bulk dismissing %d discoveries", len(discovery_ids), extra={"event_type": "scanner"})
    await db.execute(
        update(ScannerDiscovery)
        .where(ScannerDiscovery.id.in_(discovery_ids))
        .values(is_dismissed=True)
    )
    await db.flush()

    logger.info("Bulk dismissed %d discoveries", len(discovery_ids), extra={"event_type": "scanner"})

    return {"dismissed": len(discovery_ids)}


# Archives multiple discoveries by importing each into the library
async def bulk_archive(db: AsyncSession, discovery_ids: list[int]) -> dict:
    logger.info("Bulk archiving %d discoveries", len(discovery_ids), extra={"event_type": "scanner"})
    archived = 0
    errors = []

    for did in discovery_ids:
        try:
            await archive_discovery(db, did)
            archived += 1

        except Exception as e:
            logger.error("Bulk archive failed for discovery", extra={"event_type": "scanner", "details": json.dumps({"discovery_id": did, "error": str(e)})})
            errors.append({"discovery_id": did, "error": str(e)})

    logger.info("Bulk archive: %d archived, %d errors", archived, len(errors), extra={"event_type": "scanner"})

    return {"archived": archived, "errors": errors}


# Returns discovery counts grouped by scanner tag
async def get_discovery_stats(db: AsyncSession) -> list[dict]:
    result = await db.execute(text(
        "SELECT scanner_tag, "
        "COUNT(*) as total, "
        "SUM(CASE WHEN enrichment_status = 'pending' THEN 1 ELSE 0 END) as pending, "
        "SUM(CASE WHEN is_archived = 1 THEN 1 ELSE 0 END) as archived, "
        "SUM(CASE WHEN is_dismissed = 1 THEN 1 ELSE 0 END) as dismissed, "
        "SUM(CASE WHEN is_archived = 0 AND is_dismissed = 0 AND enrichment_status != 'not_found' THEN 1 ELSE 0 END) as new "
        "FROM scanner_discoveries WHERE enrichment_status != 'not_found' "
        "GROUP BY scanner_tag ORDER BY scanner_tag"
    ))

    return [
        {
            "scanner_tag": row[0],
            "total": row[1],
            "pending": row[2],
            "archived": row[3],
            "dismissed": row[4],
            "new": row[5],
        }
        for row in result.fetchall()
    ]
