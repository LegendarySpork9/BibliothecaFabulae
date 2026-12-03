# Load libraries
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.system_log import SystemLog


# Creates a new system log entry
async def create_log(
    db: AsyncSession,
    log_level: str,
    event_type: str,
    message: str,
    source_site: str | None = None,
    details: str | None = None,
) -> SystemLog:
    log = SystemLog(
        log_level=log_level,
        event_type=event_type,
        message=message,
        source_site=source_site,
        details=details,
    )
    db.add(log)
    await db.flush()

    return log


# Returns paginated system logs with optional filtering
async def get_logs(
    db: AsyncSession,
    log_level: str | None = None,
    source_site: str | None = None,
    event_type: str | None = None,
    search: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> dict:
    query = select(SystemLog)
    count_query = select(func.count(SystemLog.id))

    if log_level:
        query = query.where(SystemLog.log_level == log_level)
        count_query = count_query.where(SystemLog.log_level == log_level)

    if source_site:
        query = query.where(SystemLog.source_site == source_site)
        count_query = count_query.where(SystemLog.source_site == source_site)

    if event_type:
        query = query.where(SystemLog.event_type == event_type)
        count_query = count_query.where(SystemLog.event_type == event_type)

    if search:
        term = f"%{search}%"
        query = query.where(SystemLog.message.ilike(term))
        count_query = count_query.where(SystemLog.message.ilike(term))

    query = query.order_by(SystemLog.created_at.desc())
    query = query.offset(offset).limit(limit)

    result = await db.execute(query)
    logs = result.scalars().all()

    total_result = await db.execute(count_query)
    total = total_result.scalar()

    return {
        "items": [
            {
                "id": log.id,
                "log_level": log.log_level,
                "source_site": log.source_site,
                "event_type": log.event_type,
                "message": log.message,
                "details": log.details,
                "created_at": log.created_at.isoformat() if log.created_at else None,
            }
            for log in logs
        ],
        "total": total,
    }


# Deletes logs older than the specified retention period
async def purge_old_logs(db: AsyncSession, retention_days: int = 30) -> int:
    cutoff = datetime.now(UTC).replace(tzinfo=None) - timedelta(days=retention_days)

    result = await db.execute(
        delete(SystemLog).where(SystemLog.created_at < cutoff)
    )
    await db.flush()

    return result.rowcount


# Returns aggregated log stats by level and event type
async def get_log_stats(db: AsyncSession) -> dict:
    level_result = await db.execute(
        select(SystemLog.log_level, func.count(SystemLog.id))
        .group_by(SystemLog.log_level)
    )

    type_result = await db.execute(
        select(SystemLog.event_type, func.count(SystemLog.id))
        .group_by(SystemLog.event_type)
    )

    return {
        "by_level": {row[0]: row[1] for row in level_result},
        "by_event_type": {row[0]: row[1] for row in type_result},
    }
