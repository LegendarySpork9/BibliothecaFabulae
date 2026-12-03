# Load libraries
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.fic import Fic
from backend.models.tag import Tag, fic_tags


# Returns all tags, optionally filtered by type
async def list_tags(
    db: AsyncSession,
    tag_type: str | None = None,
) -> list[dict]:
    query = select(Tag).order_by(Tag.name)

    if tag_type:
        query = query.where(Tag.tag_type == tag_type)

    result = await db.execute(query)
    tags = result.scalars().all()

    return [
        {
            "id": t.id,
            "name": t.name,
            "tag_type": t.tag_type,
        }
        for t in tags
    ]


# Creates a new user-defined tag
async def create_tag(db: AsyncSession, name: str) -> dict:
    existing = await db.execute(
        select(Tag).where(Tag.name == name, Tag.tag_type == "user_defined")
    )

    if existing.scalar_one_or_none():
        raise ValueError(f"Tag '{name}' already exists")

    tag = Tag(name=name, tag_type="user_defined")
    db.add(tag)
    await db.flush()

    return {"id": tag.id, "name": tag.name, "tag_type": tag.tag_type}


# Deletes a user-defined tag
async def delete_tag(db: AsyncSession, tag_id: int) -> dict:
    result = await db.execute(select(Tag).where(Tag.id == tag_id))
    tag = result.scalar_one_or_none()

    if tag is None:
        raise ValueError("Tag not found")

    if tag.tag_type != "user_defined":
        raise ValueError("Cannot delete source tags")

    await db.delete(tag)
    await db.flush()

    return {"success": True}


# Associates a tag with a fic
async def add_tag_to_fic(db: AsyncSession, fic_id: int, tag_id: int) -> dict:
    fic_result = await db.execute(select(Fic).where(Fic.id == fic_id))

    if fic_result.scalar_one_or_none() is None:
        raise ValueError("Fic not found")

    tag_result = await db.execute(select(Tag).where(Tag.id == tag_id))

    if tag_result.scalar_one_or_none() is None:
        raise ValueError("Tag not found")

    existing = await db.execute(
        select(fic_tags).where(
            fic_tags.c.fic_id == fic_id,
            fic_tags.c.tag_id == tag_id,
        )
    )

    if existing.first() is not None:
        return {"success": True}

    await db.execute(fic_tags.insert().values(fic_id=fic_id, tag_id=tag_id))
    await db.flush()

    return {"success": True}


# Removes a tag association from a fic
async def remove_tag_from_fic(db: AsyncSession, fic_id: int, tag_id: int) -> dict:
    result = await db.execute(
        fic_tags.delete().where(
            fic_tags.c.fic_id == fic_id,
            fic_tags.c.tag_id == tag_id,
        )
    )
    await db.flush()

    return {"success": True, "removed": result.rowcount > 0}
