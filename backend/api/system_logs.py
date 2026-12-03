# Load libraries
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.dependencies import get_current_user
from backend.core.database import get_db
from backend.models.user import User
from backend.services.system_log_service import (
    get_log_stats,
    get_logs,
    purge_old_logs,
)

router = APIRouter(prefix="/api/system-logs", tags=["system-logs"])


class PurgeRequest(BaseModel):
    retention_days: int = 30


@router.get("")
async def list_logs(
    log_level: str | None = Query(None),
    source_site: str | None = Query(None),
    event_type: str | None = Query(None),
    search: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await get_logs(
        db,
        log_level=log_level,
        source_site=source_site,
        event_type=event_type,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.delete("/purge")
async def purge_logs(
    body: PurgeRequest,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    count = await purge_old_logs(db, body.retention_days)

    return {"purged": count}


@router.get("/stats")
async def log_stats(
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await get_log_stats(db)
