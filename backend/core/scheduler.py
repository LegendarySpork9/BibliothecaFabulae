# Load libraries
import json
import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from backend.models.source import Source

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()
_session_factory: async_sessionmaker | None = None


# Initialises the scheduler and loads existing source jobs
async def init_scheduler(session_factory: async_sessionmaker) -> None:
    global _session_factory
    _session_factory = session_factory

    async with session_factory() as db:
        result = await db.execute(select(Source).where(Source.is_enabled == True))  # noqa: E712
        sources = result.scalars().all()

        await _enforce_minimum_rate_limits(db, sources)

        for source in sources:
            _add_source_jobs(source)

        await db.commit()

    async with session_factory() as db:
        from backend.services.download_job_service import purge_old_jobs

        purged = await purge_old_jobs(db)

        from backend.models.source import BookmarkSyncState

        stuck = await db.execute(
            select(BookmarkSyncState).where(BookmarkSyncState.sync_status == "syncing")
        )

        for state in stuck.scalars().all():
            state.sync_status = "idle"
            state.sync_message = "Reset after restart"
            logger.info("Reset stuck sync state", extra={"event_type": "maintenance", "source_site": state.source_site})

        from sqlalchemy import update
        from backend.models.download_job import DownloadJob
        from backend.core.utils import utcnow

        stuck_jobs = await db.execute(
            update(DownloadJob)
            .where(DownloadJob.status.in_(["queued", "downloading"]))
            .values(status="failed", status_message="Interrupted — app restarted", completed_at=utcnow())
        )

        if stuck_jobs.rowcount:
            logger.info("Reset stuck download jobs after restart", extra={"event_type": "maintenance", "details": json.dumps({"count": stuck_jobs.rowcount})})

        from backend.models.audio import AudioJob

        stuck_audio = await db.execute(
            update(AudioJob)
            .where(AudioJob.status.in_(["queued", "generating"]))
            .values(status="failed", status_message="Interrupted — app restarted", completed_at=utcnow())
        )

        if stuck_audio.rowcount:
            logger.info("Reset stuck audio jobs after restart", extra={"event_type": "maintenance", "details": json.dumps({"count": stuck_audio.rowcount})})

        await db.commit()

        if purged:
            logger.info("Startup purge: removed old download jobs", extra={"event_type": "maintenance", "details": json.dumps({"count": purged})})

    _add_job("download_cleanup", _run_download_cleanup, "0 7 * * *")
    _add_job("log_purge", _run_log_purge, "0 4 * * *")
    _add_job("audio_cache_cleanup", _run_audio_cache_cleanup, "0 5 * * *")
    _add_job("audio_preview_cleanup", _run_audio_preview_cleanup, "0 * * * *")
    _add_job("gpu_queue_processor", _run_gpu_queue_processor, "*/5 * * * *")
    _add_job("storage_check", _run_storage_check, "0 6 * * *")

    async with session_factory() as db:
        from backend.models.settings import Settings

        settings_result = await db.execute(select(Settings).where(Settings.id == 1))
        settings_row = settings_result.scalar_one_or_none()

        if settings_row and settings_row.scanner_config_path:
            _add_job("scanner_poll", _run_scanner_poll, "*/15 * * * *")
            logger.info("Scanner poll job scheduled", extra={"event_type": "scanner", "details": json.dumps({"interval": "every 15 minutes"})})

        if settings_row and settings_row.backup_schedule:
            _add_job("scheduled_backup", _run_scheduled_backup, settings_row.backup_schedule)
            logger.info("Scheduled backup job registered", extra={"event_type": "backup", "details": json.dumps({"schedule": settings_row.backup_schedule})})

    logger.info("Scheduler initialised", extra={"event_type": "maintenance", "details": json.dumps({"source_count": len(sources)})})


# Adds or updates bookmark sync and update check jobs for a source
def schedule_source_jobs(source_id: int, bookmark_cron: str, update_cron: str) -> None:
    _add_job(
        f"bookmark_sync_{source_id}",
        _run_bookmark_sync,
        bookmark_cron,
        args=[source_id],
    )
    _add_job(
        f"update_check_{source_id}",
        _run_update_check,
        update_cron,
        args=[source_id],
    )


# Removes all scheduled jobs for a source
def remove_source_jobs(source_id: int) -> None:
    for prefix in ("bookmark_sync_", "update_check_"):
        job_id = f"{prefix}{source_id}"

        if scheduler.get_job(job_id):
            scheduler.remove_job(job_id)
            logger.info("Removed scheduled job", extra={"event_type": "maintenance", "details": json.dumps({"job_id": job_id})})


# Returns a list of all scheduled jobs with next run times
def get_scheduled_jobs() -> list[dict]:
    jobs = []

    for job in scheduler.get_jobs():
        jobs.append({
            "id": job.id,
            "name": job.name,
            "next_run_time": job.next_run_time.isoformat() if getattr(job, "next_run_time", None) else None,
            "trigger": str(job.trigger),
        })

    return jobs


# Ensures each source's rate limit meets the site-defined minimum
async def _enforce_minimum_rate_limits(db, sources: list[Source]) -> None:
    import json
    from backend.services.source_service import SUPPORTED_SITES

    for source in sources:
        site_info = SUPPORTED_SITES.get(source.site_key)

        if not site_info:
            continue

        min_delay = site_info["default_rate_limit"]["delay_ms"]
        current = {}

        if source.rate_limit_config:
            try:
                current = json.loads(source.rate_limit_config)

            except (json.JSONDecodeError, TypeError):
                pass

        current_delay = current.get("delay_ms", 0)

        if current_delay < min_delay:
            current["delay_ms"] = min_delay
            source.rate_limit_config = json.dumps(current)
            logger.info(
                "Bumped rate limit to site minimum",
                extra={"event_type": "sync", "source_site": source.site_key, "details": json.dumps({"from_ms": current_delay, "to_ms": min_delay})},
            )
            await db.flush()


# Registers bookmark sync and update check jobs for a single source
def _add_source_jobs(source: Source) -> None:
    schedule_source_jobs(
        source.id,
        source.sync_interval_bookmarks or "0 2 * * *",
        source.sync_interval_updates or "0 3 * * *",
    )


# Adds or reschedules a single APScheduler cron job
def ensure_scanner_poll_job() -> None:
    if scheduler.get_job("scanner_poll"):
        return
    
    _add_job("scanner_poll", _run_scanner_poll, "*/15 * * * *")
    logger.info("Scanner poll job registered dynamically", extra={"event_type": "scanner"})


_SCHEDULE_MAP = {
    "daily": "0 2 * * *",
    "weekly": "0 2 * * 0",
    "monthly": "0 2 1 * *",
}


def _add_job(job_id: str, func, cron_expr: str, args: list | None = None) -> None:
    try:
        trigger = CronTrigger.from_crontab(_SCHEDULE_MAP.get(cron_expr, cron_expr))

        if scheduler.get_job(job_id):
            scheduler.reschedule_job(job_id, trigger=trigger)

        else:
            scheduler.add_job(func, trigger, id=job_id, args=args or [], replace_existing=True)

    except Exception:
        logger.exception("Failed to schedule job", extra={"event_type": "maintenance", "details": json.dumps({"job_id": job_id, "cron": cron_expr})})


# Scheduled task: runs bookmark sync for a source
async def _run_bookmark_sync(source_id: int) -> None:
    if _session_factory is None:
        return

    logger.info("Bookmark sync starting", extra={"event_type": "sync", "details": json.dumps({"source_id": source_id})})

    async with _session_factory() as db:
        try:
            from backend.services.sync_service import run_bookmark_sync

            await run_bookmark_sync(db, source_id)
            await db.commit()

        except Exception:
            await db.rollback()
            logger.exception("Bookmark sync failed", extra={"event_type": "sync", "details": json.dumps({"source_id": source_id})})


# Scheduled task: checks all fics for updates
async def _run_update_check(source_id: int) -> None:
    if _session_factory is None:
        return

    logger.info("Update check starting", extra={"event_type": "update_check", "details": json.dumps({"source_id": source_id})})

    async with _session_factory() as db:
        try:
            from backend.services.update_service import check_all_fic_updates

            await check_all_fic_updates(db)
            await db.commit()

        except Exception:
            await db.rollback()
            logger.exception("Update check failed", extra={"event_type": "update_check", "details": json.dumps({"source_id": source_id})})


# Scheduled task: purges old system log entries
async def _run_log_purge() -> None:
    if _session_factory is None:
        return

    logger.info("Log purge starting", extra={"event_type": "maintenance"})

    async with _session_factory() as db:
        try:
            from backend.services.system_log_service import purge_old_logs

            purged = await purge_old_logs(db)
            await db.commit()

            logger.info("Log purge complete", extra={"event_type": "maintenance", "details": json.dumps({"removed": purged})})

        except Exception:
            await db.rollback()
            logger.exception("Log purge failed", extra={"event_type": "maintenance"})


# Scheduled task: purges old completed download jobs
async def _run_download_cleanup() -> None:
    if _session_factory is None:
        return

    logger.info("Download cleanup starting", extra={"event_type": "maintenance"})

    async with _session_factory() as db:
        try:
            from backend.services.download_job_service import purge_old_jobs

            purged = await purge_old_jobs(db)
            await db.commit()

            logger.info("Download cleanup complete", extra={"event_type": "maintenance", "details": json.dumps({"removed": purged})})

        except Exception:
            await db.rollback()
            logger.exception("Download cleanup failed", extra={"event_type": "maintenance"})


# Scheduled task: removes expired, over-budget, and old preview audio files
async def _run_audio_cache_cleanup() -> None:
    if _session_factory is None:
        return

    logger.info("Audio cache cleanup starting", extra={"event_type": "maintenance"})

    async with _session_factory() as db:
        try:
            from backend.services.audio_service import enforce_storage_budget, purge_expired_audio, purge_old_previews

            expired = await purge_expired_audio(db)
            evicted = await enforce_storage_budget(db)
            previews = await purge_old_previews(db)
            await db.commit()

            logger.info(
                "Audio cache cleanup complete",
                extra={"event_type": "maintenance", "details": json.dumps({"expired": expired, "evicted": evicted, "previews_removed": previews})},
            )

        except Exception:
            await db.rollback()
            logger.exception("Audio cache cleanup failed", extra={"event_type": "maintenance"})


# Scheduled task: processes queued GPU synthesis jobs when the worker is online
async def _run_gpu_queue_processor() -> None:
    if _session_factory is None:
        return

    logger.info("GPU queue processing starting", extra={"event_type": "gpu"})

    async with _session_factory() as db:
        try:
            from backend.services.gpu_service import process_gpu_queue

            processed = await process_gpu_queue(db)
            await db.commit()

            logger.info("GPU queue processing complete", extra={"event_type": "gpu", "details": json.dumps({"processed": processed})})

        except Exception:
            await db.rollback()
            logger.exception("GPU queue processing failed", extra={"event_type": "gpu"})


# Scheduled task: removes stale voice profile preview audio files
async def _run_audio_preview_cleanup() -> None:
    if _session_factory is None:
        return

    logger.info("Audio preview cleanup starting", extra={"event_type": "maintenance"})

    async with _session_factory() as db:
        try:
            from backend.services.audio_service import purge_old_previews

            purged = await purge_old_previews(db)
            await db.commit()

            logger.info("Audio preview cleanup complete", extra={"event_type": "maintenance", "details": json.dumps({"removed": purged})})

        except Exception:
            await db.rollback()
            logger.exception("Audio preview cleanup failed", extra={"event_type": "maintenance"})


async def _run_scanner_poll() -> None:
    if _session_factory is None:
        return

    logger.info("Scanner poll starting", extra={"event_type": "scanner"})

    from backend.services.scanner_discovery_service import is_poll_running

    if is_poll_running():
        logger.info("Scanner poll skipped: manual poll in progress", extra={"event_type": "scanner"})
        return

    async with _session_factory() as db:
        try:
            from backend.services.scanner_discovery_service import run_poll_cycle

            new_count, enriched = await run_poll_cycle(db)
            await db.commit()

            logger.info("Scanner poll complete", extra={"event_type": "scanner", "details": json.dumps({"new": new_count, "enriched": enriched})})

        except Exception:
            await db.rollback()
            logger.exception("Scanner poll failed", extra={"event_type": "scanner"})


async def _run_storage_check() -> None:
    if _session_factory is None:
        return

    logger.info("Storage check starting", extra={"event_type": "maintenance"})

    async with _session_factory() as db:
        try:
            from backend.services.storage_service import get_storage_warnings
            from backend.services.notification_service import create_notification
            from backend.models.notification import Notification
            from datetime import UTC, datetime, timedelta

            warnings = await get_storage_warnings(db)

            if not warnings:
                logger.info("Storage check complete: no warnings", extra={"event_type": "maintenance"})
                return

            cutoff = datetime.now(UTC).replace(tzinfo=None) - timedelta(hours=24)
            recent = await db.execute(
                select(Notification)
                .where(Notification.type == "storage_low")
                .where(Notification.created_at > cutoff)
            )

            if recent.scalar_one_or_none():
                logger.info("Storage check complete: warning exists within 24h, skipping", extra={"event_type": "maintenance"})
                return

            for warning in warnings:
                await create_notification(
                    db,
                    type="storage_low",
                    title="Low Storage Warning",
                    message=warning["message"],
                    severity="warning",
                )

            await db.commit()
            logger.info("Storage check complete: warnings sent", extra={"event_type": "maintenance", "details": json.dumps({"warnings": len(warnings)})})

        except Exception:
            await db.rollback()
            logger.exception("Storage check failed", extra={"event_type": "maintenance"})


async def _run_scheduled_backup() -> None:
    if _session_factory is None:
        return

    logger.info("Scheduled backup starting", extra={"event_type": "backup"})

    async with _session_factory() as db:
        try:
            from backend.services.backup_service import create_backup

            result = await create_backup(db)
            await db.commit()

            logger.info("Scheduled backup complete", extra={"event_type": "backup", "details": json.dumps({"name": result["name"]})})

        except Exception:
            await db.rollback()
            logger.exception("Scheduled backup failed", extra={"event_type": "backup"})
