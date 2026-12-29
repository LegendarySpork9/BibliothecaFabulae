# Load libraries
import io
import logging
import os
import zipfile

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.collection import fic_collections
from backend.models.fic import Fic
from backend.models.tag import fic_tags

logger = logging.getLogger(__name__)


async def bulk_set_favourite(
    db: AsyncSession,
    fic_ids: list[int],
    value: bool,
) -> int:
    logger.info("Bulk %s %d fics", "favouriting" if value else "unfavouriting", len(fic_ids), extra={"event_type": "bulk"})

    result = await db.execute(
        update(Fic)
        .where(Fic.id.in_(fic_ids), Fic.is_favourite != value)
        .values(is_favourite=value)
    )
    count = result.rowcount
    await db.flush()

    if count:
        logger.info("Bulk %s %d fics", "favourited" if value else "unfavourited", count, extra={"event_type": "bulk"})

    return count


async def bulk_add_tag(
    db: AsyncSession,
    fic_ids: list[int],
    tag_id: int,
) -> int:
    existing_result = await db.execute(
        select(fic_tags.c.fic_id).where(
            fic_tags.c.fic_id.in_(fic_ids),
            fic_tags.c.tag_id == tag_id,
        )
    )
    existing_ids = {row[0] for row in existing_result}

    valid_result = await db.execute(select(Fic.id).where(Fic.id.in_(fic_ids)))
    valid_ids = {row[0] for row in valid_result}

    to_insert = valid_ids - existing_ids

    for fic_id in to_insert:
        await db.execute(fic_tags.insert().values(fic_id=fic_id, tag_id=tag_id))

    await db.flush()

    return len(to_insert)


async def bulk_remove_tag(
    db: AsyncSession,
    fic_ids: list[int],
    tag_id: int,
) -> int:
    result = await db.execute(
        fic_tags.delete().where(
            fic_tags.c.fic_id.in_(fic_ids),
            fic_tags.c.tag_id == tag_id,
        )
    )
    await db.flush()

    return result.rowcount


async def bulk_add_to_collection(
    db: AsyncSession,
    fic_ids: list[int],
    collection_id: int,
) -> int:
    from sqlalchemy import func as sa_func

    max_result = await db.execute(
        select(sa_func.max(fic_collections.c.position)).where(
            fic_collections.c.collection_id == collection_id
        )
    )
    next_pos = (max_result.scalar() or 0) + 1

    existing_result = await db.execute(
        select(fic_collections.c.fic_id).where(
            fic_collections.c.fic_id.in_(fic_ids),
            fic_collections.c.collection_id == collection_id,
        )
    )
    existing_ids = {row[0] for row in existing_result}

    valid_result = await db.execute(select(Fic.id).where(Fic.id.in_(fic_ids)))
    valid_ids = {row[0] for row in valid_result}

    to_insert = valid_ids - existing_ids
    count = 0

    for fic_id in fic_ids:
        if fic_id in to_insert:
            await db.execute(
                fic_collections.insert().values(
                    fic_id=fic_id, collection_id=collection_id, position=next_pos
                )
            )
            next_pos += 1
            count += 1

    await db.flush()

    return count


async def bulk_remove_from_collection(
    db: AsyncSession,
    fic_ids: list[int],
    collection_id: int,
) -> int:
    result = await db.execute(
        fic_collections.delete().where(
            fic_collections.c.fic_id.in_(fic_ids),
            fic_collections.c.collection_id == collection_id,
        )
    )
    await db.flush()

    return result.rowcount


async def bulk_delete_fics(db: AsyncSession, fic_ids: list[int]) -> int:
    from backend.services.fic_service import delete_fic

    logger.info("Bulk deleting %d fics", len(fic_ids), extra={"event_type": "bulk"})
    count = 0

    for fic_id in fic_ids:
        try:
            await delete_fic(db, fic_id)
            count += 1

        except ValueError:
            pass

    if count:
        logger.info("Bulk deleted %d fics", count, extra={"event_type": "bulk"})

    return count


async def bulk_download_epub(db: AsyncSession, fic_ids: list[int]) -> bytes:
    result = await db.execute(select(Fic).where(Fic.id.in_(fic_ids)))
    fics = result.scalars().all()

    buf = io.BytesIO()

    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for fic in fics:
            if fic.epub_path and os.path.exists(fic.epub_path):
                safe_title = "".join(
                    c for c in (fic.title or f"fic_{fic.id}") if c.isalnum() or c in " _-"
                ).strip()[:100]
                filename = f"{safe_title}.epub"
                zf.write(fic.epub_path, filename)

    return buf.getvalue()
