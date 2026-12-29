# Load libraries
import json
import logging
import time

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.collection import Collection, fic_collections
from backend.models.fic import Fic

logger = logging.getLogger(__name__)

_series_scrape_cache: dict[int, float] = {}
SERIES_SCRAPE_TTL = 3600

VALID_FILTER_KEYS = {
    "text_search", "source_site", "author_ids", "fandom_ids",
    "relationship_ids", "character_ids", "tag_ids", "rating",
    "warnings", "categories", "is_complete", "completion_status",
    "is_source_available", "reading_status", "import_method", "bookmark_rec",
}

BOOL_FIELDS = {"is_complete", "is_source_available", "bookmark_rec"}
LIST_FIELDS = {"author_ids", "fandom_ids", "relationship_ids", "character_ids", "tag_ids"}


def _parse_filter_rule(filter_rule: str) -> dict:
    data = json.loads(filter_rule)
    kwargs: dict = {}

    for key, value in data.items():
        if key not in VALID_FILTER_KEYS:
            continue

        if key in BOOL_FIELDS:
            if isinstance(value, bool):
                kwargs[key] = value

            elif isinstance(value, str) and value in ("true", "false"):
                kwargs[key] = value == "true"

        elif key in LIST_FIELDS:
            if isinstance(value, list) and value:
                kwargs[key] = [int(v) for v in value]

        elif isinstance(value, str) and value:
            kwargs[key] = value

    return kwargs


# Returns all collections, optionally filtered by type
async def list_collections(
    db: AsyncSession,
    collection_type: str | None = None,
) -> list[dict]:
    query = select(Collection).order_by(Collection.sort_order, Collection.name)

    if collection_type:
        query = query.where(Collection.collection_type == collection_type)

    result = await db.execute(query)
    collections = result.scalars().all()

    manual_col_ids = [
        col.id for col in collections
        if not (col.collection_type == "smart" and col.filter_rule)
    ]
    count_map: dict[int, int] = {}

    if manual_col_ids:
        count_rows = await db.execute(
            select(fic_collections.c.collection_id, func.count())
            .where(fic_collections.c.collection_id.in_(manual_col_ids))
            .group_by(fic_collections.c.collection_id)
        )
        count_map = {row[0]: row[1] for row in count_rows}

    items = []

    for col in collections:
        if col.collection_type == "smart" and col.filter_rule:
            from backend.services.fic_service import count_matching_fics
            filter_kwargs = _parse_filter_rule(col.filter_rule)
            fic_count = await count_matching_fics(db, **filter_kwargs)

        else:
            fic_count = count_map.get(col.id, 0)

        items.append({
            "id": col.id,
            "name": col.name,
            "description": col.description,
            "sort_order": col.sort_order,
            "collection_type": col.collection_type,
            "source_site": col.source_site,
            "source_id": col.source_id,
            "source_url": col.source_url,
            "metadata": json.loads(col.metadata_json) if col.metadata_json else None,
            "filter_rule": col.filter_rule,
            "fic_count": fic_count,
            "cover_image_url": f"/api/collections/{col.id}/cover" if col.cover_image_path else None,
            "is_favourite": col.is_favourite,
            "created_at": col.created_at.isoformat() if col.created_at else None,
        })

    return items


# Returns a single collection with its fic count
async def get_collection(db: AsyncSession, collection_id: int) -> dict:
    result = await db.execute(
        select(Collection).where(Collection.id == collection_id)
    )
    col = result.scalar_one_or_none()

    if col is None:
        raise ValueError("Collection not found")

    metadata = json.loads(col.metadata_json) if col.metadata_json else None

    if col.collection_type == "smart" and col.filter_rule:
        from backend.services.fic_service import count_matching_fics
        filter_kwargs = _parse_filter_rule(col.filter_rule)
        fic_count = await count_matching_fics(db, **filter_kwargs)
        total_words = 0

    else:
        stats_result = await db.execute(
            select(
                func.count(fic_collections.c.fic_id),
                func.sum(Fic.word_count),
                func.max(fic_collections.c.added_at),
            )
            .join(Fic, Fic.id == fic_collections.c.fic_id)
            .where(fic_collections.c.collection_id == col.id)
        )
        stats_row = stats_result.one()
        fic_count = stats_row[0] or 0
        total_words = stats_row[1] or 0
        last_added = stats_row[2]

        if col.collection_type == "user":
            metadata = metadata or {}
            metadata["word_count"] = total_words
            metadata["work_count"] = fic_count

            if col.created_at:
                metadata["date_begun"] = col.created_at.isoformat()[:10]

            if last_added:
                la = last_added if isinstance(last_added, str) else last_added.isoformat()
                metadata["date_updated"] = la[:10]

    return {
        "id": col.id,
        "name": col.name,
        "description": col.description,
        "sort_order": col.sort_order,
        "collection_type": col.collection_type,
        "source_site": col.source_site,
        "source_id": col.source_id,
        "source_url": col.source_url,
        "metadata": metadata if metadata else None,
        "filter_rule": col.filter_rule,
        "fic_count": fic_count,
        "is_favourite": col.is_favourite,
        "created_at": col.created_at.isoformat() if col.created_at else None,
    }


# Creates a new user or smart collection
async def create_collection(
    db: AsyncSession,
    name: str,
    description: str | None = None,
    collection_type: str = "user",
    filter_rule: str | None = None,
) -> dict:
    logger.info("Creating %s collection: \"%s\"", collection_type, name, extra={"event_type": "collection"})
    col = Collection(
        name=name,
        description=description,
        collection_type=collection_type,
        filter_rule=filter_rule,
    )
    db.add(col)
    await db.flush()

    fic_count = 0
    
    if collection_type == "smart" and filter_rule:
        from backend.services.fic_service import count_matching_fics
        filter_kwargs = _parse_filter_rule(filter_rule)
        fic_count = await count_matching_fics(db, **filter_kwargs)

    logger.info('Collection created: "%s" (%s)', name, collection_type, extra={"event_type": "collection"})

    return {
        "id": col.id,
        "name": col.name,
        "description": col.description,
        "sort_order": col.sort_order,
        "collection_type": col.collection_type,
        "source_site": None,
        "source_id": None,
        "source_url": None,
        "metadata": None,
        "filter_rule": col.filter_rule,
        "fic_count": fic_count,
        "is_favourite": col.is_favourite,
        "created_at": col.created_at.isoformat() if col.created_at else None,
    }


# Updates a collection's name, description, and/or filter rule
async def update_collection(
    db: AsyncSession,
    collection_id: int,
    name: str | None = None,
    description: str | None = None,
    filter_rule: str | None = None,
) -> dict:
    result = await db.execute(
        select(Collection).where(Collection.id == collection_id)
    )
    col = result.scalar_one_or_none()

    if col is None:
        raise ValueError("Collection not found")

    if name is not None:
        col.name = name

    if description is not None:
        col.description = description

    if filter_rule is not None and col.collection_type == "smart":
        col.filter_rule = filter_rule
        logger.info("Updated filter rule for smart collection \"%s\"", col.name, extra={"event_type": "collection", "details": json.dumps({"collection_id": collection_id})})

    await db.flush()

    return await get_collection(db, collection_id)


# Deletes a collection
async def delete_collection(db: AsyncSession, collection_id: int) -> dict:
    result = await db.execute(
        select(Collection).where(Collection.id == collection_id)
    )
    col = result.scalar_one_or_none()

    if col is None:
        raise ValueError("Collection not found")

    col_name = col.name
    logger.info('Deleting collection: "%s"', col_name, extra={"event_type": "collection"})
    await db.delete(col)
    await db.flush()

    logger.info('Collection deleted: "%s"', col_name, extra={"event_type": "collection"})

    return {"success": True}


# Finds or creates a source-imported collection
async def get_or_create_source_collection(
    db: AsyncSession,
    source_site: str,
    source_id: str,
    name: str,
    description: str | None = None,
    source_url: str | None = None,
) -> Collection:
    result = await db.execute(
        select(Collection).where(
            Collection.source_site == source_site,
            Collection.source_id == source_id,
        )
    )
    col = result.scalar_one_or_none()

    if col is not None:
        if name and col.name != name:
            col.name = name

        if description and col.description != description:
            col.description = description

        if source_url and col.source_url != source_url:
            col.source_url = source_url

        await db.flush()

    else:
        col = Collection(
            name=name,
            description=description,
            collection_type="source",
            source_site=source_site,
            source_id=source_id,
            source_url=source_url,
        )
        db.add(col)
        await db.flush()

    effective_url = source_url or col.source_url
    last_scraped = _series_scrape_cache.get(col.id, 0)
    should_scrape = effective_url and (time.time() - last_scraped > SERIES_SCRAPE_TTL)

    if should_scrape and effective_url:
        import asyncio

        _series_scrape_cache[col.id] = time.time()
        asyncio.ensure_future(_scrape_series_metadata_background(col.id, col.source_site or source_site, effective_url))

    return col


async def _scrape_series_metadata_background(collection_id: int, source_site: str, source_url: str) -> None:
    import asyncio
    import logging

    await asyncio.sleep(60)

    try:
        from backend.core.database import async_session
        from backend.downloader.series_metadata_scraper import fetch_series_metadata

        metadata = await fetch_series_metadata(source_site, source_url)

        if metadata:
            for attempt in range(3):
                try:
                    async with async_session() as db:
                        result = await db.execute(
                            select(Collection).where(Collection.id == collection_id)
                        )
                        col = result.scalar_one_or_none()

                        if col:
                            if metadata.get("description") and not col.description:
                                col.description = metadata.pop("description")

                            cover_url = metadata.pop("cover_image_url", None)

                            if cover_url and not col.cover_image_path:
                                try:
                                    import os
                                    import httpx
                                    from backend.models.settings import Settings

                                    settings_result = await db.execute(select(Settings).where(Settings.id == 1))
                                    settings_row = settings_result.scalar_one_or_none()

                                    if settings_row and settings_row.storage_path:
                                        covers_dir = os.path.join(settings_row.storage_path, "collection_covers")
                                        os.makedirs(covers_dir, exist_ok=True)

                                        async with httpx.AsyncClient(timeout=30) as client:
                                            img_resp = await client.get(cover_url)

                                            if img_resp.status_code == 200:
                                                ext = ".jpg"
                                                ct = img_resp.headers.get("content-type", "")

                                                if "png" in ct:
                                                    ext = ".png"

                                                elif "webp" in ct:
                                                    ext = ".webp"

                                                filepath = os.path.join(covers_dir, f"{collection_id}{ext}")

                                                with open(filepath, "wb") as f:
                                                    f.write(img_resp.content)

                                                col.cover_image_path = filepath

                                except Exception:
                                    logging.getLogger(__name__).warning("Failed to download cover image", exc_info=True, extra={"event_type": "collection", "details": json.dumps({"collection_id": collection_id})})

                            if metadata:
                                col.metadata_json = json.dumps(metadata)

                            await db.commit()
                    break

                except Exception:
                    if attempt < 2:
                        await asyncio.sleep(5 * (attempt + 1))

                    else:
                        raise

    except Exception:
        logging.getLogger(__name__).exception("Background series metadata scrape failed", extra={"event_type": "collection"})


# Adds a fic to a collection with optional position
async def add_fic_to_collection(
    db: AsyncSession,
    collection_id: int,
    fic_id: int,
    position: int | None = None,
) -> dict:
    col_result = await db.execute(
        select(Collection).where(Collection.id == collection_id)
    )
    col = col_result.scalar_one_or_none()

    if col is None:
        raise ValueError("Collection not found")

    if col.collection_type == "smart":
        logger.warning("Rejected manual add to smart collection \"%s\"", col.name, extra={"event_type": "collection"})
        raise ValueError("Cannot manually add fics to a smart collection")

    fic_result = await db.execute(select(Fic).where(Fic.id == fic_id))

    if fic_result.scalar_one_or_none() is None:
        raise ValueError("Fic not found")

    existing = await db.execute(
        select(fic_collections).where(
            fic_collections.c.fic_id == fic_id,
            fic_collections.c.collection_id == collection_id,
        )
    )

    if existing.first() is not None:
        return {"success": True}

    if position is None:
        max_result = await db.execute(
            select(func.max(fic_collections.c.position)).where(
                fic_collections.c.collection_id == collection_id
            )
        )
        max_pos = max_result.scalar()
        position = (max_pos or 0) + 1

    await db.execute(
        fic_collections.insert().values(
            fic_id=fic_id,
            collection_id=collection_id,
            position=position,
        )
    )
    await db.flush()

    return {"success": True, "position": position}


# Removes a fic from a collection
async def remove_fic_from_collection(
    db: AsyncSession,
    collection_id: int,
    fic_id: int,
) -> dict:
    col_result = await db.execute(
        select(Collection).where(Collection.id == collection_id)
    )
    col = col_result.scalar_one_or_none()

    if col and col.collection_type == "smart":
        logger.warning("Rejected manual remove from smart collection \"%s\"", col.name, extra={"event_type": "collection"})
        raise ValueError("Cannot manually remove fics from a smart collection")

    await db.execute(
        fic_collections.delete().where(
            fic_collections.c.fic_id == fic_id,
            fic_collections.c.collection_id == collection_id,
        )
    )
    await db.flush()

    return {"success": True}


# Returns paginated fics in a collection
async def get_collection_fics(
    db: AsyncSession,
    collection_id: int,
    sort: str = "position",
    limit: int = 50,
    offset: int = 0,
) -> dict:
    from backend.models.author import Author, fic_authors

    col_result = await db.execute(
        select(Collection).where(Collection.id == collection_id)
    )
    col = col_result.scalar_one_or_none()

    if col is None:
        raise ValueError("Collection not found")

    if col.collection_type == "smart" and col.filter_rule:
        from backend.services.fic_service import get_fics
        filter_kwargs = _parse_filter_rule(col.filter_rule)
        smart_sort = sort if sort != "position" else "-date_archived"
        logger.debug("Resolving smart collection \"%s\" (id=%d) with %d filter criteria", col.name, col.id, len(filter_kwargs))
        return await get_fics(db, **filter_kwargs, sort=smart_sort, limit=limit, offset=offset)

    base_filter = fic_collections.c.collection_id == collection_id

    count_result = await db.execute(
        select(func.count()).select_from(fic_collections).where(base_filter)
    )
    total = count_result.scalar()

    query = (
        select(Fic, fic_collections.c.position)
        .join(fic_collections, fic_collections.c.fic_id == Fic.id)
        .where(base_filter)
    )

    if sort == "position":
        query = query.order_by(fic_collections.c.position.asc(), Fic.title.asc())

    elif sort == "-date_archived":
        query = query.order_by(Fic.date_archived.desc())

    elif sort == "title":
        query = query.order_by(Fic.title.asc())

    else:
        query = query.order_by(fic_collections.c.position.asc(), Fic.title.asc())

    query = query.offset(offset).limit(limit)
    result = await db.execute(query)
    rows = result.all()

    fic_ids = [fic.id for fic, _pos in rows]
    author_map: dict[int, list] = {fid: [] for fid in fic_ids}

    if fic_ids:
        author_rows = await db.execute(
            select(Author, fic_authors.c.fic_id)
            .join(fic_authors)
            .where(fic_authors.c.fic_id.in_(fic_ids))
        )

        for author, fid in author_rows:
            author_map[fid].append({"id": author.id, "name": author.name})

    items = []

    for fic, position in rows:
        items.append({
            "id": fic.id,
            "source_site": fic.source_site,
            "source_id": fic.source_id,
            "title": fic.title,
            "rating": fic.rating,
            "word_count": fic.word_count,
            "chapter_count": fic.chapter_count,
            "is_complete": fic.is_complete,
            "completion_status": fic.completion_status,
            "is_favourite": fic.is_favourite,
            "is_source_available": fic.is_source_available,
            "import_method": fic.import_method,
            "date_archived": fic.date_archived.isoformat() if fic.date_archived else None,
            "authors": author_map.get(fic.id, []),
            "position": position,
        })

    return {"items": items, "total": total}
