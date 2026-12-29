# Load libraries
import json
import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.dependencies import get_current_user
from backend.core.database import get_db
from backend.models.settings import Settings
from backend.models.user import User

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/scanner", tags=["scanner"])


# Scanner config path update request body
class ScannerConfigUpdate(BaseModel):
    scanner_config_path: str


# Tracked tag creation request body
class TrackedTagCreate(BaseModel):
    site: str
    tag: str
    track_from: str
    display_name: str = ""


# Tracked tag update request body
class TrackedTagUpdate(BaseModel):
    track_from: str | None = None
    display_name: str | None = None


# Bulk operation ID list request body
class BulkIds(BaseModel):
    ids: list[int]


# Return the scanner configuration status
@router.get("/config")
async def get_config(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    from backend.services.scanner_config_service import get_scanner_config

    return await get_scanner_config(db)


# Update the scanner config file path
@router.patch("/config")
async def update_config(
    body: ScannerConfigUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    result = await db.execute(select(Settings).where(Settings.id == 1))
    settings_row = result.scalar_one_or_none()

    if settings_row is None:
        raise HTTPException(status_code=400, detail="Settings not configured")

    settings_row.scanner_config_path = body.scanner_config_path
    await db.flush()

    logger.info("Scanner config path updated", extra={"event_type": "scanner", "details": json.dumps({"path": body.scanner_config_path})})

    from backend.core.scheduler import ensure_scanner_poll_job
    ensure_scanner_poll_job()

    from backend.services.scanner_config_service import sync_ao3_credentials_to_scanner
    await sync_ao3_credentials_to_scanner(db)

    from backend.services.scanner_config_service import get_scanner_config

    return await get_scanner_config(db)


# Generate a storage config snippet for the Scanner's config.json
@router.get("/config/snippet")
async def get_config_snippet(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    from backend.services.scanner_config_service import generate_config_snippet

    try:
        return await generate_config_snippet(db)

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# List all supported scanner sites with tier information
@router.get("/sites")
async def list_sites(user: User = Depends(get_current_user)):
    from backend.services.scanner_config_service import get_scannable_sites

    return get_scannable_sites()


# List tracked relationship tags from the Scanner's config.json
@router.get("/tags")
async def list_tags(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    from backend.services.scanner_config_service import get_tracked_tags

    return await get_tracked_tags(db)


# Add a new tracked tag to the Scanner's config.json
@router.post("/tags", status_code=status.HTTP_201_CREATED)
async def create_tag(
    body: TrackedTagCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    from backend.services.scanner_config_service import add_tracked_tag

    try:
        return await add_tracked_tag(
            db, body.site, body.tag, body.track_from, body.display_name,
        )

    except ValueError as e:
        logger.warning("Failed to create tracked tag", extra={"event_type": "scanner", "details": json.dumps({"error": str(e)})})
        raise HTTPException(status_code=400, detail=str(e))


# Update a tracked tag's display name or track-from date
@router.put("/tags/{index}")
async def update_tag(
    index: int,
    body: TrackedTagUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    from backend.services.scanner_config_service import update_tracked_tag

    try:
        return await update_tracked_tag(db, index, body.track_from, body.display_name)

    except ValueError as e:
        logger.warning("Failed to update tracked tag", extra={"event_type": "scanner", "details": json.dumps({"index": index, "error": str(e)})})
        raise HTTPException(status_code=400, detail=str(e))


# Remove a tracked tag from the Scanner's config.json
@router.delete("/tags/{index}")
async def delete_tag(
    index: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    from backend.services.scanner_config_service import remove_tracked_tag

    try:
        await remove_tracked_tag(db, index)
        return {"success": True}

    except ValueError as e:
        logger.warning("Failed to delete tracked tag", extra={"event_type": "scanner", "details": json.dumps({"index": index, "error": str(e)})})
        raise HTTPException(status_code=400, detail=str(e))


# List scanner discoveries with filtering and pagination
@router.get("/discoveries")
async def list_discoveries(
    tag: str | None = None,
    show_archived: bool = False,
    show_dismissed: bool = False,
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    from backend.services.scanner_discovery_service import get_discoveries

    return await get_discoveries(
        db, tag_filter=tag, show_archived=show_archived,
        show_dismissed=show_dismissed, limit=limit, offset=offset,
    )


# Return discovery counts grouped by tag
@router.get("/discoveries/stats")
async def discovery_stats(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    from backend.services.scanner_discovery_service import get_discovery_stats

    return await get_discovery_stats(db)


# Archive a discovery by importing it into the library
@router.post("/discoveries/{discovery_id}/archive")
async def archive_discovery_endpoint(
    discovery_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    from backend.services.scanner_discovery_service import archive_discovery

    try:
        return await archive_discovery(db, discovery_id)

    except ValueError as e:
        logger.warning("Failed to archive discovery", extra={"event_type": "scanner", "details": json.dumps({"discovery_id": discovery_id, "error": str(e)})})
        raise HTTPException(status_code=400, detail=str(e))


# Dismiss a discovery from the feed
@router.post("/discoveries/{discovery_id}/dismiss")
async def dismiss_discovery_endpoint(
    discovery_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    from backend.services.scanner_discovery_service import dismiss_discovery

    try:
        return await dismiss_discovery(db, discovery_id)

    except ValueError as e:
        logger.warning("Failed to dismiss discovery", extra={"event_type": "scanner", "details": json.dumps({"discovery_id": discovery_id, "error": str(e)})})
        raise HTTPException(status_code=400, detail=str(e))


# Archive multiple discoveries at once
@router.post("/discoveries/bulk-archive")
async def bulk_archive_endpoint(
    body: BulkIds,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    from backend.services.scanner_discovery_service import bulk_archive

    return await bulk_archive(db, body.ids)


# Dismiss multiple discoveries at once
@router.post("/discoveries/bulk-dismiss")
async def bulk_dismiss_endpoint(
    body: BulkIds,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    from backend.services.scanner_discovery_service import bulk_dismiss

    return await bulk_dismiss(db, body.ids)


# Return whether a scanner poll is currently running
@router.get("/poll/status")
async def poll_status(user: User = Depends(get_current_user)):
    from backend.services.scanner_discovery_service import is_poll_running

    return {"is_running": is_poll_running()}


# Trigger an immediate scanner poll in the background
@router.post("/poll")
async def trigger_poll(
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    from backend.services.scanner_discovery_service import is_poll_running

    if is_poll_running():
        raise HTTPException(status_code=409, detail="A poll is already running")

    logger.info("Manual scanner poll triggered by user %s", user.username, extra={"event_type": "scanner"})

    async def _run_poll_background():
        from backend.core.database import async_session
        from backend.services.scanner_discovery_service import run_poll_cycle

        async with async_session() as session:
            try:
                new_count, enriched = await run_poll_cycle(session)
                await session.commit()

                logger.info("Manual poll complete", extra={"event_type": "scanner", "details": json.dumps({"new": new_count, "enriched": enriched})})

            except Exception:
                await session.rollback()
                logger.exception("Manual scanner poll failed", extra={"event_type": "scanner"})

    import asyncio
    asyncio.ensure_future(_run_poll_background())

    return {
        "status": "started",
    }
