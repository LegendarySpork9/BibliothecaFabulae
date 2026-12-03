# Load libraries
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.saved_filter import SavedFilter


# Returns all saved filters
async def list_saved_filters(db: AsyncSession) -> list[dict]:
    result = await db.execute(select(SavedFilter).order_by(SavedFilter.name))
    filters = result.scalars().all()

    return [
        {
            "id": f.id,
            "name": f.name,
            "filter_data": f.filter_data,
            "created_at": f.created_at.isoformat() if f.created_at else None,
        }
        for f in filters
    ]


# Creates a new saved filter
async def create_saved_filter(
    db: AsyncSession,
    name: str,
    filter_data: str,
) -> dict:
    sf = SavedFilter(name=name, filter_data=filter_data)
    db.add(sf)
    await db.flush()

    return {
        "id": sf.id,
        "name": sf.name,
        "filter_data": sf.filter_data,
        "created_at": sf.created_at.isoformat() if sf.created_at else None,
    }


# Updates a saved filter's name and/or data
async def update_saved_filter(
    db: AsyncSession,
    filter_id: int,
    name: str | None = None,
    filter_data: str | None = None,
) -> dict:
    result = await db.execute(select(SavedFilter).where(SavedFilter.id == filter_id))
    sf = result.scalar_one_or_none()

    if sf is None:
        raise ValueError("Saved filter not found")

    if name is not None:
        sf.name = name

    if filter_data is not None:
        sf.filter_data = filter_data

    await db.flush()

    return {
        "id": sf.id,
        "name": sf.name,
        "filter_data": sf.filter_data,
        "created_at": sf.created_at.isoformat() if sf.created_at else None,
    }


# Deletes a saved filter
async def delete_saved_filter(db: AsyncSession, filter_id: int) -> dict:
    result = await db.execute(select(SavedFilter).where(SavedFilter.id == filter_id))
    sf = result.scalar_one_or_none()

    if sf is None:
        raise ValueError("Saved filter not found")

    await db.delete(sf)
    await db.flush()

    return {"success": True}
