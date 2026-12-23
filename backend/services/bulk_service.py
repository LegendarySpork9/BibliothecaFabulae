# Load libraries
import io
import logging
import os
import zipfile

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.collection import fic_collections
from backend.models.fic import Fic
from backend.models.tag import fic_tags

logger = logging.getLogger(__name__)


# Sets favourite status on multiple fics
async def bulk_set_favourite(
    db: AsyncSession,
    fic_ids: list[int],
    value: bool,
) -> int:
    logger.info("Bulk %s %d fics", "favouriting" if value else "unfavouriting", len(fic_ids))
    count = 0

    for fic_id in fic_ids:
        result = await db.execute(select(Fic).where(Fic.id == fic_id))
        fic = result.scalar_one_or_none()

        if fic and fic.is_favourite != value:
            fic.is_favourite = value
            count += 1

    await db.flush()

    if count:
        try:
            from backend.services.system_log_service import create_log
            await create_log(db, "info", "bulk", f"Bulk {'favourited' if value else 'unfavourited'} {count} fics")

        except Exception:
            pass

    return count


# Adds a tag to multiple fics
async def bulk_add_tag(
    db: AsyncSession,
    fic_ids: list[int],
    tag_id: int,
) -> int:
    count = 0

    for fic_id in fic_ids:
        existing = await db.execute(
            select(fic_tags).where(
                fic_tags.c.fic_id == fic_id,
                fic_tags.c.tag_id == tag_id,
            )
        )

        if existing.first() is None:
            fic_check = await db.execute(select(Fic.id).where(Fic.id == fic_id))

            if fic_check.scalar_one_or_none():
                await db.execute(fic_tags.insert().values(fic_id=fic_id, tag_id=tag_id))
                count += 1

    await db.flush()

    return count


# Removes a tag from multiple fics
async def bulk_remove_tag(
    db: AsyncSession,
    fic_ids: list[int],
    tag_id: int,
) -> int:
    count = 0

    for fic_id in fic_ids:
        result = await db.execute(
            fic_tags.delete().where(
                fic_tags.c.fic_id == fic_id,
                fic_tags.c.tag_id == tag_id,
            )
        )

        if result.rowcount > 0:
            count += 1

    await db.flush()

    return count


# Adds multiple fics to a collection
async def bulk_add_to_collection(
    db: AsyncSession,
    fic_ids: list[int],
    collection_id: int,
) -> int:
    from sqlalchemy import func as sa_func

    count = 0

    max_result = await db.execute(
        select(sa_func.max(fic_collections.c.position)).where(
            fic_collections.c.collection_id == collection_id
        )
    )
    next_pos = (max_result.scalar() or 0) + 1

    for fic_id in fic_ids:
        existing = await db.execute(
            select(fic_collections).where(
                fic_collections.c.fic_id == fic_id,
                fic_collections.c.collection_id == collection_id,
            )
        )

        if existing.first() is None:
            fic_check = await db.execute(select(Fic.id).where(Fic.id == fic_id))

            if fic_check.scalar_one_or_none():
                await db.execute(
                    fic_collections.insert().values(
                        fic_id=fic_id, collection_id=collection_id, position=next_pos
                    )
                )
                next_pos += 1
                count += 1

    await db.flush()

    return count


# Removes multiple fics from a collection
async def bulk_remove_from_collection(
    db: AsyncSession,
    fic_ids: list[int],
    collection_id: int,
) -> int:
    count = 0

    for fic_id in fic_ids:
        result = await db.execute(
            fic_collections.delete().where(
                fic_collections.c.fic_id == fic_id,
                fic_collections.c.collection_id == collection_id,
            )
        )

        if result.rowcount > 0:
            count += 1

    await db.flush()

    return count


# Deletes multiple fics
async def bulk_delete_fics(db: AsyncSession, fic_ids: list[int]) -> int:
    from backend.services.fic_service import delete_fic

    logger.info("Bulk deleting %d fics", len(fic_ids))
    count = 0

    for fic_id in fic_ids:
        try:
            await delete_fic(db, fic_id)
            count += 1

        except ValueError:
            pass

    if count:
        try:
            from backend.services.system_log_service import create_log
            await create_log(db, "info", "bulk", f"Bulk deleted {count} fics")
            
        except Exception:
            pass

    return count


# Creates a zip file of EPUBs for the given fic IDs
async def bulk_download_epub(db: AsyncSession, fic_ids: list[int]) -> bytes:
    buf = io.BytesIO()

    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for fic_id in fic_ids:
            result = await db.execute(select(Fic).where(Fic.id == fic_id))
            fic = result.scalar_one_or_none()

            if fic and fic.epub_path and os.path.exists(fic.epub_path):
                safe_title = "".join(
                    c for c in (fic.title or f"fic_{fic_id}") if c.isalnum() or c in " _-"
                ).strip()[:100]
                filename = f"{safe_title}.epub"
                zf.write(fic.epub_path, filename)

    return buf.getvalue()
