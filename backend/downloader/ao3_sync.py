# Load libraries
import asyncio
import json
import logging
import tempfile
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.fic import Fic
from backend.models.settings import Settings
from backend.models.source import BookmarkSyncState, Source
from backend.services.notification_service import create_notification
from backend.services.source_service import get_source_auth_data

logger = logging.getLogger(__name__)


# Tracks aggregate results of a bookmark sync operation
@dataclass
class SyncResult:
    total_found: int = 0
    total_new: int = 0
    total_unchanged: int = 0
    total_updated: int = 0
    total_not_archived: int = 0
    total_failed: int = 0
    total_rec_updated: int = 0
    total_collection_linked: int = 0
    errors: list[str] = field(default_factory=list)
    success: bool = True

    @property
    def total_skipped(self) -> int:
        return self.total_unchanged + self.total_not_archived


# Performs a full AO3 bookmark sync for a configured source
async def sync_ao3_bookmarks(db: AsyncSession, source_id: int) -> SyncResult:
    result = SyncResult()

    logger.info("AO3 sync started", extra={"event_type": "sync", "source_site": "ao3"})

    source_row = await db.execute(select(Source).where(Source.id == source_id))
    source = source_row.scalar_one_or_none()

    if source is None or source.site_key != "ao3":
        result.success = False
        result.errors.append("AO3 source not found")

        return result

    if not source.is_enabled:
        result.success = False
        result.errors.append("AO3 source is disabled")

        return result

    auth_data = await get_source_auth_data(db, source_id)

    if not auth_data:
        source.auth_status = "expired"
        await db.flush()

        await create_notification(
            db, type="auth_required",
            title="AO3 Authentication Required",
            message="AO3 credentials are not configured. Please update your auth settings.",
            severity="warning",
        )
        result.success = False
        result.errors.append("No auth data configured")

        return result

    settings_result = await db.execute(select(Settings).where(Settings.id == 1))
    settings_row = settings_result.scalar_one_or_none()

    if not settings_row or not settings_row.storage_path:
        result.success = False
        result.errors.append("Storage path not configured")

        return result

    rl_config = json.loads(source.rate_limit_config) if source.rate_limit_config else {}
    delay_ms = rl_config.get("delay_ms", 5000)

    sync_state = await _get_or_create_sync_state(db, "ao3")
    sync_state.sync_status = "syncing"
    sync_state.sync_progress_current = 0
    sync_state.sync_progress_total = None
    sync_state.sync_message = ""
    await db.flush()
    await db.commit()

    try:
        from backend.downloader.fanficfare_wrapper import _prepare_ao3_flaresolverr_session
        from backend.core.config import settings as app_settings

        creds = json.loads(auth_data)

        if source.auth_type == "credentials" and app_settings.FLARESOLVERR_URL:
            try:
                await _prepare_ao3_flaresolverr_session(
                    creds["username"], creds["password"], app_settings.FLARESOLVERR_URL
                )

            except Exception:
                logger.warning("Could not pre-authenticate FlareSolverr for AO3 sync", extra={"event_type": "sync", "source_site": "ao3"})

        async def _update_status(message: str) -> None:
            sync_state.sync_message = message
            await db.flush()
            await db.commit()

        async def _reauth():
            await _prepare_ao3_flaresolverr_session(
                creds["username"], creds["password"], app_settings.FLARESOLVERR_URL
            )

        from backend.services.sync_service import is_sync_cancelled

        await asyncio.sleep(delay_ms / 1000 * 2)
        bookmarks = await _fetch_ao3_bookmarks_via_flaresolverr(
            app_settings.FLARESOLVERR_URL, creds.get("username", ""), delay_ms,
            status_callback=_update_status, reauth_fn=_reauth,
            cancel_check=lambda: is_sync_cancelled("ao3"),
        )
        result.total_found = len(bookmarks)

        from sqlalchemy import func as sa_func

        fic_count_result = await db.execute(
            select(sa_func.count(Fic.id)).where(
                Fic.source_site == "ao3", Fic.is_source_available == True  # noqa: E712
            )
        )
        update_check_count = fic_count_result.scalar() or 0

        sync_state.sync_progress_total = result.total_found + update_check_count
        sync_state.sync_message = f"Found {result.total_found} bookmarks"
        await db.flush()
        await db.commit()

        newly_downloaded_ids: set[int] = set()

        for i, bookmark in enumerate(bookmarks):
            if is_sync_cancelled("ao3"):
                break

            work_url = bookmark.get("url", "")
            work_id = bookmark.get("work_id", "")

            if not work_url or not work_id:
                continue

            existing = await db.execute(
                select(Fic).where(Fic.source_site == "ao3", Fic.source_id == work_id)
            )

            existing_fic = existing.scalar_one_or_none()

            if existing_fic is not None:
                fic_changed = False

                new_rec = bool(bookmark.get("recommended"))

                if existing_fic.bookmark_rec != new_rec:
                    result.total_rec_updated += 1
                    fic_changed = True

                existing_fic.bookmark_rec = new_rec

                new_private = bool(bookmark.get("private"))

                if existing_fic.bookmark_private != new_private:
                    fic_changed = True

                existing_fic.bookmark_private = new_private

                if bookmark.get("bookmark_tags"):
                    new_tags = json.dumps(bookmark["bookmark_tags"])

                    if existing_fic.bookmark_tags_json != new_tags:
                        fic_changed = True

                    existing_fic.bookmark_tags_json = new_tags

                if bookmark.get("series_id"):
                    await _link_fic_to_series_collection(
                        db, existing_fic.id, bookmark,
                    )
                    result.total_collection_linked += 1

                if fic_changed:
                    result.total_updated += 1

                else:
                    result.total_unchanged += 1

                sync_state.sync_progress_current = i + 1

                if (i + 1) % 50 == 0:
                    sync_state.sync_message = f"Processing bookmarks — {i + 1}/{result.total_found}"
                    await db.flush()
                    await db.commit()

                continue

            from backend.services.download_job_service import create_job, update_job_status

            sync_state.sync_progress_current = i + 1
            sync_state.sync_message = f"Downloading — {i + 1}/{result.total_found} ({work_id})"
            await db.flush()
            await db.commit()

            job = await create_job(db, work_url, source_site="ao3", source_id=work_id)
            await db.flush()
            await db.commit()

            try:
                await update_job_status(db, job.id, "downloading", f"Downloading {work_url}")
                await db.flush()
                await db.commit()

                import tempfile

                with tempfile.TemporaryDirectory() as tmpdir:
                    from backend.downloader.fanficfare_wrapper import download_fic
                    from backend.services.fic_service import store_downloaded_fic

                    dl_result = await download_fic(
                        url=work_url, output_dir=tmpdir,
                        site_key="ao3", auth_data=auth_data,
                        auth_type=source.auth_type, delay_ms=delay_ms,
                    )

                    if dl_result.success:
                        fic = await store_downloaded_fic(
                            db, dl_result, "ao3", work_id, work_url, "bookmark_sync",
                        )

                        newly_downloaded_ids.add(fic.id)

                        if bookmark.get("recommended"):
                            fic.bookmark_rec = True

                        if bookmark.get("private"):
                            fic.bookmark_private = True

                        if bookmark.get("bookmark_tags"):
                            fic.bookmark_tags_json = json.dumps(bookmark["bookmark_tags"])

                        if bookmark.get("series_id"):
                            await _link_fic_to_series_collection(
                                db, fic.id, bookmark,
                            )

                        await db.flush()

                        await update_job_status(
                            db, job.id, "complete", "Import complete",
                            fic_title=fic.title, fic_id=fic.id,
                        )
                        result.total_new += 1

                    else:
                        await update_job_status(
                            db, job.id, "failed", dl_result.error or "Download failed",
                        )
                        result.total_failed += 1
                        result.errors.append(f"Failed: {work_url}: {dl_result.error}")

            except Exception as e:
                await update_job_status(db, job.id, "failed", str(e))
                result.total_failed += 1
                result.errors.append(f"Error: {work_url}: {str(e)}")

            sync_state.sync_progress_current = i + 1
            sync_state.sync_message = f"Processing bookmarks — {i + 1}/{result.total_found}"
            await db.flush()
            await db.commit()

        from backend.core.utils import utcnow

        cancelled = is_sync_cancelled("ao3")

        sync_state.total_bookmarks = result.total_found
        sync_state.last_synced = utcnow()

        if bookmarks:
            sync_state.last_bookmark_id = bookmarks[-1].get("work_id")

        if source.auth_status != "valid":
            source.auth_status = "valid"
            source.auth_last_checked = utcnow()

        notify_parts = []
        if result.total_new:
            notify_parts.append(f"{result.total_new} new")

        if result.total_updated:
            notify_parts.append(f"{result.total_updated} updated")

        if result.total_unchanged:
            notify_parts.append(f"{result.total_unchanged} already archived")

        if result.total_not_archived:
            notify_parts.append(f"{result.total_not_archived} not archived")

        if result.total_failed:
            notify_parts.append(f"{result.total_failed} failed")

        summary = ", ".join(notify_parts) if notify_parts else "no changes"

        if cancelled:
            logger.info("Sync cancelled", extra={"event_type": "sync", "source_site": "ao3", "details": json.dumps({"total_found": result.total_found, "new": result.total_new, "updated": result.total_updated})})
            sync_state.total_synced = result.total_new + result.total_updated + result.total_unchanged

            sync_state.sync_message = f"Finalising — cancelled"
            await db.flush()
            await db.commit()

            logger.info(
                "AO3 sync cancelled",
                extra={"event_type": "sync", "source_site": "ao3",
                       "details": json.dumps({"total_found": result.total_found, "new": result.total_new, "updated": result.total_updated, "unchanged": result.total_unchanged, "not_archived": result.total_not_archived})},
            )

            await create_notification(
                db, type="sync_complete",
                title="AO3 Sync Cancelled",
                message=f"Sync was cancelled after finding {result.total_found} bookmarks.",
                severity="warning",
            )
            await db.flush()
            await db.commit()

            sync_state.sync_status = "idle"
            sync_state.sync_message = f"Cancelled: {summary}"
            await db.flush()
            await db.commit()

        else:
            logger.info("Sync loop complete", extra={"event_type": "sync", "source_site": "ao3", "details": json.dumps({"total_found": result.total_found, "new": result.total_new, "updated": result.total_updated, "unchanged": result.total_unchanged, "not_archived": result.total_not_archived, "failed": result.total_failed})})

            from backend.services.update_service import check_all_fic_updates

            bookmark_count = result.total_found

            async def _update_check_progress(idx: int, total: int, title: str, status: str) -> None:
                sync_state.sync_progress_current = bookmark_count + idx + 1
                if status == "updating":
                    sync_state.sync_message = f"Updating — {title}"

                elif status == "updated":
                    sync_state.sync_message = f"Updated — {title}"

                else:
                    sync_state.sync_message = f"Checking for updates — {idx + 1}/{total} ({title})"

                await db.flush()
                await db.commit()

            sync_state.sync_message = f"Checking for updates — 0/{update_check_count}"
            await db.flush()
            await db.commit()

            update_result = await check_all_fic_updates(
                db, source_site="ao3", skip_fic_ids=newly_downloaded_ids,
                progress_callback=_update_check_progress,
                suppress_notification=True,
            )
            await db.flush()
            await db.commit()

            update_checked = update_result.get("total_checked", 0)
            update_content_updated = update_result.get("total_updated", 0)
            update_failed = update_result.get("total_failed", 0)

            sync_state.total_synced = result.total_new + update_checked

            sync_state.sync_message = f"Finalising — writing sync log"
            await db.flush()
            await db.commit()

            log_details = {
                "total_found": result.total_found,
                "new": result.total_new,
                "updated": result.total_updated,
                "unchanged": result.total_unchanged,
                "not_archived": result.total_not_archived,
                "failed": result.total_failed,
                "rec_updated": result.total_rec_updated,
                "collection_linked": result.total_collection_linked,
                "update_check": {
                    "checked": update_checked,
                    "content_updated": update_content_updated,
                    "failed": update_failed,
                },
                "errors": result.errors[:5],
            }

            logger.info(
                "AO3 sync complete: %s", summary,
                extra={"event_type": "sync", "source_site": "ao3", "details": json.dumps(log_details)},
            )

            sync_state.sync_message = f"Finalising — sending notification"
            await db.flush()
            await db.commit()

            notif_msg = f"Found {result.total_found} bookmarks: {summary}."
            if update_content_updated:
                notif_msg += f" {update_content_updated} fic{'s' if update_content_updated != 1 else ''} updated with new content."

            if update_checked and not update_content_updated:
                notif_msg += f" {update_checked} fic{'s' if update_checked != 1 else ''} checked, no content changes."

            await create_notification(
                db, type="sync_complete",
                title="AO3 Sync Complete",
                message=notif_msg,
                severity="success",
            )
            await db.flush()
            await db.commit()

            sync_state.sync_status = "idle"
            sync_state.sync_message = f"Complete: {summary}"
            await db.flush()
            await db.commit()

    except Exception as e:
        logger.exception("AO3 bookmark sync failed", extra={"event_type": "sync", "source_site": "ao3"})
        result.success = False
        result.errors.append(str(e))

        sync_state.sync_status = "failed" if "cloudflare" not in str(e).lower() else "blocked"
        sync_state.sync_message = str(e)
        await db.flush()

        logger.error(
            "AO3 sync failed: %s", e,
            extra={"event_type": "sync", "source_site": "ao3", "details": json.dumps({"error": str(e)})},
        )

        await create_notification(
            db, type="sync_failed",
            title="AO3 Bookmark Sync Failed",
            message=str(e),
            severity="error",
        )

    return result


# Fetches all AO3 bookmarks, series works, and recs via FlareSolverr
async def _fetch_ao3_bookmarks_via_flaresolverr(
    flaresolverr_url: str, username: str, delay_ms: int,
    status_callback=None, reauth_fn=None, cancel_check=None,
) -> list[dict]:
    import html as html_mod
    import re
    import httpx
    from backend.downloader.fanficfare_wrapper import FLARESOLVERR_SESSION_NAME

    cooldown_seconds = 120

    def _is_cancelled() -> bool:
        return cancel_check() if cancel_check else False

    async def _report(msg: str) -> None:
        if status_callback:
            await status_callback(msg)

    async def _countdown(seconds: int, reason: str) -> bool:
        remaining = seconds
        last_commit = remaining
        while remaining > 0:
            if _is_cancelled():
                return True
            
            mins, secs = divmod(remaining, 60)
            time_str = f"{mins}m {secs:02d}s" if mins else f"{secs}s"
            should_commit = (last_commit - remaining) >= 15 or remaining == seconds

            if should_commit:
                await _report(f"{reason} — resuming in {time_str}")
                last_commit = remaining

            step = min(5, remaining)
            await asyncio.sleep(step)
            remaining -= step
        return False

    async def _reauth() -> None:
        if reauth_fn:
            logger.info("Re-authenticating FlareSolverr session", extra={"event_type": "sync", "source_site": "ao3"})
            await _report("Re-authenticating with AO3...")

            try:
                await reauth_fn()

            except Exception:
                logger.warning("Re-auth failed, continuing with existing session", extra={"event_type": "sync", "source_site": "ao3"})

    async def _fetch_page_html(url: str, client: httpx.AsyncClient) -> str | None:
        resp = await client.post(f"{flaresolverr_url}/v1", json={
            "cmd": "request.get",
            "url": url,
            "maxTimeout": 60000,
            "session": FLARESOLVERR_SESSION_NAME,
        })
        data = resp.json()

        if data.get("status") != "ok":
            logger.error("FlareSolverr fetch failed", extra={"event_type": "sync", "source_site": "ao3", "details": json.dumps({"url": url, "error": data.get("message")})})
            return None

        return data["solution"]["response"]

    def _get_total_pages(html: str) -> int | None:
        m = re.search(r'<a[^>]*>(\d+)</a></li>\s*<li class="next"', html)

        if m:
            return int(m.group(1))
        
        return None

    async def _fetch_bookmark_pages(
        base_url: str, client: httpx.AsyncClient, label: str = "bookmarks",
    ) -> tuple[set[str], list[tuple[str, str]]]:
        work_ids: set[str] = set()
        series_items: list[tuple[str, str]] = []
        page = 1
        known_total_pages: int | None = None

        while True:
            if _is_cancelled():
                logger.info("Sync cancelled during fetch", extra={"event_type": "sync", "source_site": "ao3", "details": json.dumps({"label": label, "page": page})})
                break

            sep = "&" if "?" in base_url else "?"
            url = f"{base_url}{sep}page={page}&view_adult=true"

            page_label = f"page {page}/{known_total_pages}" if known_total_pages else f"page {page}"
            await _report(f"Fetching {label} — {page_label}...")

            html = await _fetch_page_html(url, client)

            if html is None:
                break

            if known_total_pages is None:
                known_total_pages = _get_total_pages(html)

                if known_total_pages:
                    logger.info("Detected total pages", extra={"event_type": "sync", "source_site": "ao3", "details": json.dumps({"total_pages": known_total_pages, "label": label})})

            page_works = re.findall(
                r'<h4[^>]*class="heading"[^>]*>\s*<a href="/works/(\d+)"', html,
            )
            page_series = re.findall(
                r'<h4[^>]*class="heading"[^>]*>\s*<a href="/series/(\d+)">([^<]+)</a>',
                html,
            )

            if not page_works and not page_series:
                if known_total_pages and page < known_total_pages:
                    logger.warning(
                        "Page returned no results — Cloudflare likely blocking, cooling down",
                        extra={"event_type": "sync", "source_site": "ao3", "details": json.dumps({"page": page, "expected_pages": known_total_pages})},
                    )
                    cancelled = await _countdown(
                        cooldown_seconds,
                        f"Cloudflare cooldown after {label} page {page - 1}",
                    )

                    if cancelled:
                        break

                    await _reauth()
                    await asyncio.sleep(delay_ms / 1000 * 2)
                    continue

                break

            work_ids.update(page_works)
            series_items.extend(page_series)
            logger.info(
                "Bookmark page fetched",
                extra={"event_type": "sync", "source_site": "ao3", "details": json.dumps({"page": page, "works": len(page_works), "series": len(page_series), "total_works": len(work_ids)})},
            )

            if not re.search(r'class="next"[^>]*>\s*<a\s', html):
                break

            page += 1
            await asyncio.sleep(max(delay_ms / 1000, 12))

        return work_ids, series_items

    async def _fetch_series_work_ids(
        series_id: str, client: httpx.AsyncClient,
    ) -> list[str]:
        url = f"https://archiveofourown.org/series/{series_id}"
        html = await _fetch_page_html(url, client)

        if html is None:
            return []

        return re.findall(r'<li id="work_(\d+)"', html)

    async with httpx.AsyncClient(timeout=90) as client:
        all_work_ids, all_series = await _fetch_bookmark_pages(
            f"https://archiveofourown.org/users/{username}/bookmarks", client,
        )
        logger.info(
            "Fetched bookmarks",
            extra={"event_type": "sync", "source_site": "ao3", "details": json.dumps({"direct_works": len(all_work_ids), "series_bookmarks": len(all_series)})},
        )

        if _is_cancelled():
            return []

        seen_series: dict[str, list[tuple[str, str]]] = {}
        unique_series = {
            sid: html_mod.unescape(name) for sid, name in all_series
        }

        for s_idx, (series_id, series_name) in enumerate(unique_series.items(), 1):
            if _is_cancelled():
                break

            await _report(f"Fetching series {s_idx}/{len(unique_series)} — {series_name}")
            await asyncio.sleep(max(delay_ms / 1000, 12))
            series_works = await _fetch_series_work_ids(series_id, client)
            logger.info(
                "Series works fetched",
                extra={"event_type": "sync", "source_site": "ao3", "details": json.dumps({"series_name": series_name, "series_id": series_id, "works": len(series_works)})},
            )
            seen_series[series_id] = [
                (wid, series_name) for wid in series_works
            ]

        if _is_cancelled():
            return []

        await _report("Fetching recommended bookmarks...")
        await asyncio.sleep(max(delay_ms / 1000, 12))

        rec_work_ids, rec_series = await _fetch_bookmark_pages(
            f"https://archiveofourown.org/users/{username}/bookmarks?bookmark_search[rec]=1",
            client, label="recommended",
        )
        rec_series_ids = {sid for sid, _ in rec_series}
        logger.info(
            "Fetched recommended bookmarks",
            extra={"event_type": "sync", "source_site": "ao3", "details": json.dumps({"rec_works": len(rec_work_ids), "rec_series": len(rec_series_ids)})},
        )

    series_work_map: dict[str, dict] = {}
    for series_id, works in seen_series.items():
        series_name = unique_series[series_id]
        is_rec = series_id in rec_series_ids

        for position, (work_id, _) in enumerate(works, 1):
            if work_id in series_work_map:
                continue

            series_work_map[work_id] = {
                "series_id": series_id,
                "series_name": series_name,
                "series_url": f"https://archiveofourown.org/series/{series_id}",
                "series_position": position,
                "series_recommended": is_rec,
            }

    all_ids = all_work_ids | set(series_work_map.keys())

    bookmarks = []
    for work_id in all_ids:
        entry: dict = {
            "work_id": work_id,
            "url": f"https://archiveofourown.org/works/{work_id}",
            "bookmark_tags": [],
            "private": False,
            "recommended": work_id in rec_work_ids,
        }

        if work_id in series_work_map:
            sm = series_work_map[work_id]
            entry.update(sm)

            if sm["series_recommended"]:
                entry["recommended"] = True

        bookmarks.append(entry)

    logger.info(
        "Bookmark processing complete",
        extra={"event_type": "sync", "source_site": "ao3", "details": json.dumps({"total": len(bookmarks), "direct": len(all_work_ids), "from_series": len(series_work_map), "series_count": len(unique_series), "recommended": sum(1 for b in bookmarks if b["recommended"])})},
    )
    
    return bookmarks


# Links a fic to its series collection, creating the collection if needed
async def _link_fic_to_series_collection(
    db: AsyncSession, fic_id: int, bookmark: dict,
) -> None:
    from backend.services.collection_service import (
        add_fic_to_collection,
        get_or_create_source_collection,
    )

    col = await get_or_create_source_collection(
        db,
        source_site="ao3",
        source_id=bookmark["series_id"],
        name=bookmark["series_name"],
        source_url=bookmark.get("series_url"),
    )

    await add_fic_to_collection(
        db, col.id, fic_id,
        position=bookmark.get("series_position"),
    )


# Gets or creates a BookmarkSyncState for a site
async def _get_or_create_sync_state(
    db: AsyncSession, source_site: str
) -> BookmarkSyncState:
    result = await db.execute(
        select(BookmarkSyncState).where(BookmarkSyncState.source_site == source_site)
    )
    state = result.scalar_one_or_none()

    if state is None:
        state = BookmarkSyncState(source_site=source_site)
        db.add(state)
        await db.flush()

    return state
