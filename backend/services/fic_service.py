# Load libraries
import logging
import os
import re
import shutil

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.downloader.fanficfare_wrapper import DownloadResult
from backend.downloader.rating_map import normalize_rating as _normalize_rating
from backend.downloader.html_generator import clean_chapter_html, save_chapters_as_html
from backend.models.author import Author, fic_authors
from backend.models.character import Character, FicCharacter
from backend.models.fandom import Fandom, fic_fandoms
from backend.models.fic import Chapter, Fic
from backend.models.relationship import Relationship, fic_relationships
from backend.models.settings import Settings
from backend.models.tag import Tag, fic_tags
from backend.services import fts_service

logger = logging.getLogger(__name__)


def _map_completion_status(raw_status: str) -> str:
    status_lower = raw_status.lower().strip()

    if status_lower in ("complete", "completed"):
        return "complete"

    if status_lower in ("in-progress", "in progress", "updated", "posting"):
        return "in_progress"

    if status_lower == "hiatus":
        return "hiatus"

    return "unknown"


# Retrieves the configured storage path from settings
async def _get_storage_path(db: AsyncSession) -> str:
    result = await db.execute(select(Settings).where(Settings.id == 1))
    settings_row = result.scalar_one_or_none()

    if not settings_row or not settings_row.storage_path:
        raise ValueError("Storage path not configured")

    return settings_row.storage_path


# Parses a date string from FanFicFare metadata
def _parse_date(value: str | None):
    if not value:
        return None

    from datetime import datetime

    for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%Y/%m/%d"):
        try:
            return datetime.strptime(value.strip(), fmt)

        except (ValueError, TypeError):
            continue

    return None


# Strips HTML tags to extract plain text for word counting
def _strip_html(html: str) -> str:
    return re.sub(r"<[^>]+>", " ", html)


# Stores a downloaded fic, creating database records and saving files
async def store_downloaded_fic(
    db: AsyncSession,
    download_result: DownloadResult,
    source_site: str,
    source_id: str,
    source_url: str,
    import_method: str,
) -> Fic:
    storage_path = await _get_storage_path(db)
    metadata = download_result.metadata

    existing = await db.execute(
        select(Fic).where(Fic.source_site == source_site, Fic.source_id == source_id)
    )

    if existing.scalar_one_or_none() is not None:
        raise ValueError(f"Fic already archived: {source_site}/{source_id}")

    total_words = sum(ch.get("word_count", 0) for ch in download_result.chapters)
    num_chapters = metadata.get("numChapters")

    if num_chapters is not None:
        try:
            num_chapters = int(str(num_chapters).replace(",", ""))

        except (ValueError, TypeError):
            num_chapters = len(download_result.chapters)

    else:
        num_chapters = len(download_result.chapters)

    num_words = 0

    try:
        num_words = int(str(metadata.get("numWords", 0)).replace(",", ""))
        
    except (ValueError, TypeError):
        pass

    if not num_words:
        num_words = total_words

    warnings_val = metadata.get("warnings")
    categories_val = metadata.get("ao3categories")

    date_published = _parse_date(metadata.get("datePublished"))
    date_updated = _parse_date(metadata.get("dateUpdated"))

    fic = Fic(
        source_site=source_site,
        source_id=source_id,
        source_url=source_url,
        title=metadata.get("title", "Untitled"),
        summary=metadata.get("description"),
        language=metadata.get("language"),
        rating=_normalize_rating(metadata.get("rating")),
        warnings=warnings_val if isinstance(warnings_val, str) else ", ".join(warnings_val) if warnings_val else None,
        categories=categories_val if isinstance(categories_val, str) else ", ".join(categories_val) if categories_val else None,
        word_count=num_words,
        chapter_count=num_chapters,
        is_complete=_map_completion_status(metadata.get("status", "")) == "complete",
        completion_status=_map_completion_status(metadata.get("status", "")),
        date_published=date_published,
        date_published_raw=metadata.get("datePublished"),
        date_updated=date_updated,
        date_updated_raw=metadata.get("dateUpdated"),
        import_method=import_method,
    )

    html_dir = os.path.join(storage_path, "fics_html", source_site, source_id)
    epub_dir = os.path.join(storage_path, "fics_epub", source_site)
    os.makedirs(html_dir, exist_ok=True)
    os.makedirs(epub_dir, exist_ok=True)

    chapter_paths = save_chapters_as_html(download_result.chapters, html_dir)
    fic.html_path = html_dir

    epub_dest = os.path.join(epub_dir, f"{source_id}.epub")

    if download_result.epub_path and os.path.exists(download_result.epub_path):
        shutil.copy2(download_result.epub_path, epub_dest)

    fic.epub_path = epub_dest

    db.add(fic)
    await db.flush()

    for i, ch_data in enumerate(download_result.chapters):
        chapter = Chapter(
            fic_id=fic.id,
            chapter_number=ch_data["chapter_number"],
            title=ch_data.get("title"),
            html_path=chapter_paths[i] if i < len(chapter_paths) else None,
            chapter_summary=ch_data.get("chapter_summary"),
            author_note=ch_data.get("author_note"),
            author_note_end=ch_data.get("author_note_end"),
            word_count=ch_data.get("word_count"),
        )
        db.add(chapter)
        await db.flush()

        plain_text = _strip_html(ch_data.get("html_content", ""))
        await fts_service.index_chapter(
            db, fic.id, chapter.id, ch_data.get("title", ""), plain_text
        )

    await _create_associations(db, fic, metadata)

    return fic


# Creates author, fandom, tag, relationship, and character associations
async def _create_associations(db: AsyncSession, fic: Fic, metadata: dict) -> None:
    for creator_name in metadata.get("creators", []):
        result = await db.execute(
            select(Author).where(
                Author.name == creator_name, Author.source_site == fic.source_site
            )
        )
        author = result.scalar_one_or_none()

        if author is None:
            author = Author(
                name=creator_name,
                source_site=fic.source_site,
                source_id=metadata.get("authorId"),
                profile_url=metadata.get("authorUrl"),
            )
            db.add(author)
            await db.flush()

        await db.execute(
            fic_authors.insert().values(fic_id=fic.id, author_id=author.id)
        )

    for fandom_name in metadata.get("fandoms", []):
        result = await db.execute(
            select(Fandom).where(Fandom.name == fandom_name, Fandom.source_site == fic.source_site)
        )
        fandom = result.scalar_one_or_none()

        if fandom is None:
            fandom = Fandom(name=fandom_name, source_site=fic.source_site)
            db.add(fandom)
            await db.flush()

        await db.execute(fic_fandoms.insert().values(fic_id=fic.id, fandom_id=fandom.id))

    for ship_name in metadata.get("ships", []):
        result = await db.execute(
            select(Relationship).where(
                Relationship.name == ship_name, Relationship.source_site == fic.source_site
            )
        )
        rel = result.scalar_one_or_none()

        if rel is None:
            rel = Relationship(name=ship_name, relationship_type="romantic", source_site=fic.source_site)
            db.add(rel)
            await db.flush()

        await db.execute(fic_relationships.insert().values(fic_id=fic.id, relationship_id=rel.id))

    for char_name in metadata.get("characters", []):
        result = await db.execute(
            select(Character).where(Character.name == char_name, Character.source_site == fic.source_site)
        )
        character = result.scalar_one_or_none()

        if character is None:
            character = Character(name=char_name, source_site=fic.source_site)
            db.add(character)
            await db.flush()

        fic_char = FicCharacter(fic_id=fic.id, character_id=character.id)
        db.add(fic_char)
        await db.flush()

    for tag_name in metadata.get("freeformtags", []):
        result = await db.execute(select(Tag).where(Tag.name == tag_name))
        tag = result.scalar_one_or_none()

        if tag is None:
            tag = Tag(name=tag_name, tag_type="source")
            db.add(tag)
            await db.flush()

        await db.execute(fic_tags.insert().values(fic_id=fic.id, tag_id=tag.id))

    series_name = metadata.get("series", "")

    if series_name:
        from backend.services.collection_service import (
            get_or_create_source_collection,
            add_fic_to_collection,
        )

        series_url = metadata.get("seriesUrl", "") or None
        series_index_raw = metadata.get("seriesIndex", "")
        series_index = None

        if series_index_raw:
            try:
                series_index = int(str(series_index_raw).strip())

            except (ValueError, TypeError):
                pass

        clean_series_name = series_name
        if series_index is None:
            bracket_match = re.search(r"\[(\d+)\]\s*$", series_name)

            if bracket_match:
                series_index = int(bracket_match.group(1))
                clean_series_name = series_name[:bracket_match.start()].strip()

        series_id = series_url.rstrip("/").split("/")[-1] if series_url else clean_series_name

        col = await get_or_create_source_collection(
            db,
            source_site=fic.source_site,
            source_id=series_id,
            name=clean_series_name,
            source_url=series_url,
        )

        await add_fic_to_collection(db, col.id, fic.id, position=series_index)


# Returns a fic by ID with all associated data
async def get_fic(db: AsyncSession, fic_id: int) -> dict:
    result = await db.execute(select(Fic).where(Fic.id == fic_id))
    fic = result.scalar_one_or_none()

    if fic is None:
        raise ValueError("Fic not found")

    chapter_result = await db.execute(
        select(Chapter).where(Chapter.fic_id == fic.id).order_by(Chapter.chapter_number)
    )
    chapters = chapter_result.scalars().all()

    author_result = await db.execute(
        select(Author).join(fic_authors).where(fic_authors.c.fic_id == fic.id)
    )
    authors = author_result.scalars().all()

    fandom_result = await db.execute(
        select(Fandom).join(fic_fandoms).where(fic_fandoms.c.fic_id == fic.id)
    )
    fandoms = fandom_result.scalars().all()

    rel_result = await db.execute(
        select(Relationship).join(fic_relationships).where(fic_relationships.c.fic_id == fic.id)
    )
    relationships = rel_result.scalars().all()

    char_result = await db.execute(
        select(Character).join(FicCharacter).where(FicCharacter.fic_id == fic.id)
    )
    characters = char_result.scalars().all()

    tag_result = await db.execute(
        select(Tag).join(fic_tags).where(fic_tags.c.fic_id == fic.id)
    )
    tags = tag_result.scalars().all()

    from backend.models.collection import Collection, fic_collections as fc_table

    col_result = await db.execute(
        select(Collection, fc_table.c.position)
        .join(fc_table, fc_table.c.collection_id == Collection.id)
        .where(fc_table.c.fic_id == fic.id)
    )
    collection_rows = col_result.all()

    return {
        "id": fic.id,
        "source_site": fic.source_site,
        "source_id": fic.source_id,
        "source_url": fic.source_url,
        "title": fic.title,
        "summary": fic.summary,
        "language": fic.language,
        "rating": fic.rating,
        "warnings": fic.warnings,
        "categories": fic.categories,
        "word_count": fic.word_count,
        "chapter_count": fic.chapter_count,
        "is_complete": fic.is_complete,
        "completion_status": fic.completion_status,
        "is_favourite": fic.is_favourite,
        "is_source_available": fic.is_source_available,
        "reading_status": fic.reading_status,
        "reading_chapter_index": fic.reading_chapter_index,
        "import_method": fic.import_method,
        "has_html": bool(fic.html_path),
        "has_epub": bool(fic.epub_path),
        "date_published": fic.date_published_raw or (fic.date_published.isoformat() if fic.date_published else None),
        "date_updated": fic.date_updated_raw or (fic.date_updated.isoformat() if fic.date_updated else None),
        "date_archived": fic.date_archived.isoformat() if fic.date_archived else None,
        "date_last_synced": fic.date_last_synced.isoformat() if fic.date_last_synced else None,
        "authors": [{"id": a.id, "name": a.name} for a in authors],
        "fandoms": [{"id": f.id, "name": f.name} for f in fandoms],
        "relationships": [{"id": r.id, "name": r.name} for r in relationships],
        "characters": [{"id": c.id, "name": c.name, "gender": c.gender} for c in characters],
        "tags": [{"id": t.id, "name": t.name, "tag_type": t.tag_type} for t in tags],
        "collections": [
            {
                "id": col.id,
                "name": col.name,
                "collection_type": col.collection_type,
                "source_site": col.source_site,
                "source_url": col.source_url,
                "position": position,
            }
            for col, position in collection_rows
        ],
        "chapters": [
            {
                "id": c.id,
                "chapter_number": c.chapter_number,
                "title": c.title,
                "word_count": c.word_count,
            }
            for c in chapters
        ],
    }


def _build_fic_conditions(
    source_site: str | None = None,
    is_complete: bool | None = None,
    completion_status: str | None = None,
    is_favourite: bool | None = None,
    is_source_available: bool | None = None,
    import_method: str | None = None,
    text_search: str | None = None,
    author_ids: list[int] | None = None,
    fandom_ids: list[int] | None = None,
    relationship_ids: list[int] | None = None,
    character_ids: list[int] | None = None,
    tag_ids: list[int] | None = None,
    rating: str | None = None,
    warnings: str | None = None,
    categories: str | None = None,
    reading_status: str | None = None,
    collection_id: int | None = None,
    bookmark_rec: bool | None = None,
) -> list:
    from sqlalchemy import exists, and_
    from backend.models.fandom import fic_fandoms
    from backend.models.relationship import fic_relationships
    from backend.models.character import FicCharacter
    from backend.models.collection import fic_collections

    conditions = []

    if source_site:
        conditions.append(Fic.source_site == source_site)

    if is_complete is not None:
        conditions.append(Fic.is_complete == is_complete)

    if completion_status is not None:
        conditions.append(Fic.completion_status == completion_status)

    if is_favourite is not None:
        conditions.append(Fic.is_favourite == is_favourite)

    if is_source_available is not None:
        conditions.append(Fic.is_source_available == is_source_available)

    if import_method:
        conditions.append(Fic.import_method == import_method)

    if text_search:
        term = f"%{text_search}%"
        author_match = exists(
            select(1).select_from(fic_authors.join(Author)).where(
                and_(fic_authors.c.fic_id == Fic.id, Author.name.ilike(term))
            )
        )
        conditions.append(Fic.title.ilike(term) | Fic.summary.ilike(term) | author_match)

    if author_ids:
        conditions.append(exists(
            select(1).where(
                and_(fic_authors.c.fic_id == Fic.id, fic_authors.c.author_id.in_(author_ids))
            )
        ))

    if fandom_ids:
        conditions.append(exists(
            select(1).where(
                and_(fic_fandoms.c.fic_id == Fic.id, fic_fandoms.c.fandom_id.in_(fandom_ids))
            )
        ))

    if relationship_ids:
        conditions.append(exists(
            select(1).where(
                and_(fic_relationships.c.fic_id == Fic.id, fic_relationships.c.relationship_id.in_(relationship_ids))
            )
        ))

    if character_ids:
        conditions.append(exists(
            select(1).where(
                and_(FicCharacter.fic_id == Fic.id, FicCharacter.character_id.in_(character_ids))
            )
        ))

    if tag_ids:
        conditions.append(exists(
            select(1).where(
                and_(fic_tags.c.fic_id == Fic.id, fic_tags.c.tag_id.in_(tag_ids))
            )
        ))

    if rating:
        conditions.append(Fic.rating == rating)

    if warnings:
        conditions.append(Fic.warnings.ilike(f"%{warnings}%"))

    if categories:
        conditions.append(Fic.categories.ilike(f"%{categories}%"))

    if reading_status:
        conditions.append(Fic.reading_status == reading_status)

    if collection_id is not None:
        conditions.append(exists(
            select(1).where(
                and_(fic_collections.c.fic_id == Fic.id, fic_collections.c.collection_id == collection_id)
            )
        ))

    if bookmark_rec is not None:
        conditions.append(Fic.bookmark_rec == bookmark_rec)

    return conditions


# Returns the count of fics matching the given filter criteria
async def count_matching_fics(
    db: AsyncSession,
    **filter_kwargs,
) -> int:
    conditions = _build_fic_conditions(**filter_kwargs)
    query = select(func.count(Fic.id))

    for condition in conditions:
        query = query.where(condition)

    result = await db.execute(query)
    return result.scalar() or 0


# Returns a paginated list of fics with optional filtering and sorting
async def get_fics(
    db: AsyncSession,
    source_site: str | None = None,
    is_complete: bool | None = None,
    completion_status: str | None = None,
    is_favourite: bool | None = None,
    is_source_available: bool | None = None,
    import_method: str | None = None,
    text_search: str | None = None,
    author_ids: list[int] | None = None,
    fandom_ids: list[int] | None = None,
    relationship_ids: list[int] | None = None,
    character_ids: list[int] | None = None,
    tag_ids: list[int] | None = None,
    rating: str | None = None,
    warnings: str | None = None,
    categories: str | None = None,
    reading_status: str | None = None,
    collection_id: int | None = None,
    bookmark_rec: bool | None = None,
    sort: str = "-date_archived",
    limit: int = 50,
    offset: int = 0,
) -> dict:
    conditions = _build_fic_conditions(
        source_site=source_site,
        is_complete=is_complete,
        completion_status=completion_status,
        is_favourite=is_favourite,
        is_source_available=is_source_available,
        import_method=import_method,
        text_search=text_search,
        author_ids=author_ids,
        fandom_ids=fandom_ids,
        relationship_ids=relationship_ids,
        character_ids=character_ids,
        tag_ids=tag_ids,
        rating=rating,
        warnings=warnings,
        categories=categories,
        reading_status=reading_status,
        collection_id=collection_id,
        bookmark_rec=bookmark_rec,
    )

    query = select(Fic)
    count_query = select(func.count(Fic.id))

    for condition in conditions:
        query = query.where(condition)
        count_query = count_query.where(condition)

    first_author_name = (
        select(func.min(Author.name))
        .join(fic_authors, fic_authors.c.author_id == Author.id)
        .where(fic_authors.c.fic_id == Fic.id)
        .correlate(Fic)
        .scalar_subquery()
    )

    sort_map = {
        "date_archived": Fic.date_archived.asc(),
        "-date_archived": Fic.date_archived.desc(),
        "date_updated": Fic.date_updated.asc(),
        "-date_updated": Fic.date_updated.desc(),
        "title": Fic.title.asc(),
        "-title": Fic.title.desc(),
        "word_count": Fic.word_count.asc(),
        "-word_count": Fic.word_count.desc(),
        "author": first_author_name.asc(),
        "-author": first_author_name.desc(),
    }
    query = query.order_by(sort_map.get(sort, Fic.date_archived.desc()))
    query = query.offset(offset).limit(limit)

    result = await db.execute(query)
    fics = result.scalars().all()

    total_result = await db.execute(count_query)
    total = total_result.scalar()

    fic_ids = [fic.id for fic in fics]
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

    for fic in fics:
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
        })

    return {"items": items, "total": total}


# Returns a list of chapters for a fic
async def get_fic_chapters(db: AsyncSession, fic_id: int) -> list[dict]:
    result = await db.execute(
        select(Chapter).where(Chapter.fic_id == fic_id).order_by(Chapter.chapter_number)
    )
    chapters = result.scalars().all()

    return [
        {
            "id": c.id,
            "chapter_number": c.chapter_number,
            "title": c.title,
            "word_count": c.word_count,
        }
        for c in chapters
    ]


# Reads and returns chapter HTML content from the file system
async def get_chapter_content(db: AsyncSession, chapter_id: int) -> dict:
    result = await db.execute(select(Chapter).where(Chapter.id == chapter_id))
    chapter = result.scalar_one_or_none()

    if chapter is None:
        raise ValueError("Chapter not found")

    content = ""

    if chapter.html_path and os.path.exists(chapter.html_path):
        with open(chapter.html_path, "r", encoding="utf-8") as f:
            content = f.read()

    return {
        "id": chapter.id,
        "chapter_number": chapter.chapter_number,
        "title": chapter.title,
        "word_count": chapter.word_count,
        "chapter_summary": chapter.chapter_summary,
        "author_note": chapter.author_note,
        "author_note_end": chapter.author_note_end,
        "content": content,
    }


# Saves the user's reading position for a fic
async def save_reading_position(
    db: AsyncSession,
    fic_id: int,
    chapter_index: int,
    paragraph_index: int,
    char_offset: int,
) -> dict:
    result = await db.execute(select(Fic).where(Fic.id == fic_id))
    fic = result.scalar_one_or_none()

    if fic is None:
        raise ValueError("Fic not found")

    fic.reading_chapter_index = chapter_index
    fic.reading_paragraph_index = paragraph_index
    fic.reading_char_offset = char_offset

    if fic.reading_status == "none":
        fic.reading_status = "reading"

    await db.flush()

    return {
        "chapter_index": fic.reading_chapter_index,
        "paragraph_index": fic.reading_paragraph_index,
        "char_offset": fic.reading_char_offset,
        "reading_status": fic.reading_status,
    }


# Clears the reading position and status for a fic
async def clear_reading_position(db: AsyncSession, fic_id: int) -> dict:
    result = await db.execute(select(Fic).where(Fic.id == fic_id))
    fic = result.scalar_one_or_none()

    if fic is None:
        raise ValueError("Fic not found")

    fic.reading_chapter_index = None
    fic.reading_paragraph_index = None
    fic.reading_char_offset = None
    fic.reading_status = "none"
    await db.flush()

    return {"reading_status": "none"}


# Returns the saved reading position for a fic
async def get_reading_position(db: AsyncSession, fic_id: int) -> dict:
    result = await db.execute(select(Fic).where(Fic.id == fic_id))
    fic = result.scalar_one_or_none()

    if fic is None:
        raise ValueError("Fic not found")

    return {
        "chapter_index": fic.reading_chapter_index,
        "paragraph_index": fic.reading_paragraph_index,
        "char_offset": fic.reading_char_offset,
        "reading_status": fic.reading_status,
    }


# Toggles a fic's favourite status and returns the new value
async def toggle_favourite(db: AsyncSession, fic_id: int) -> dict:
    result = await db.execute(select(Fic).where(Fic.id == fic_id))
    fic = result.scalar_one_or_none()

    if fic is None:
        raise ValueError("Fic not found")

    fic.is_favourite = not fic.is_favourite
    await db.flush()

    return {"is_favourite": fic.is_favourite}


# Returns the validated EPUB path for a fic
async def get_epub_path(db: AsyncSession, fic_id: int) -> tuple[str, str]:
    result = await db.execute(select(Fic).where(Fic.id == fic_id))
    fic = result.scalar_one_or_none()

    if fic is None:
        raise ValueError("Fic not found")

    if not fic.epub_path or not os.path.exists(fic.epub_path):
        raise ValueError("EPUB file not available")

    return fic.epub_path, fic.title or ""


# Deletes a fic and all associated files
async def delete_fic(db: AsyncSession, fic_id: int) -> dict:
    result = await db.execute(select(Fic).where(Fic.id == fic_id))
    fic = result.scalar_one_or_none()

    if fic is None:
        raise ValueError("Fic not found")

    if fic.html_path and os.path.isdir(fic.html_path):
        shutil.rmtree(fic.html_path, ignore_errors=True)

    if fic.epub_path and os.path.exists(fic.epub_path):
        os.remove(fic.epub_path)

    await fts_service.remove_fic_index(db, fic_id)

    await db.delete(fic)
    await db.flush()

    return {"success": True}


# Performs a full-text search across all chapter content
async def search_fic_content(
    db: AsyncSession,
    query: str,
    limit: int = 20,
    offset: int = 0,
) -> dict:
    results = await fts_service.search(db, query, limit=limit, offset=offset)
    total = await fts_service.search_count(db, query)

    if not results:
        return {"items": [], "total": total}

    chapter_ids = [hit["chapter_id"] for hit in results]

    meta_rows = await db.execute(
        select(Fic.id, Fic.title, Fic.source_site, Chapter.id, Chapter.chapter_number, Chapter.title)
        .join(Chapter, Chapter.fic_id == Fic.id)
        .where(Chapter.id.in_(chapter_ids))
    )
    meta_map = {row[3]: row for row in meta_rows}

    enriched = []

    for hit in results:
        row = meta_map.get(hit["chapter_id"])

        if row:
            enriched.append({
                "fic_id": row[0],
                "fic_title": row[1],
                "source_site": row[2],
                "chapter_id": hit["chapter_id"],
                "chapter_number": row[4],
                "chapter_title": row[5],
                "snippet": hit["snippet"],
            })

    return {"items": enriched, "total": total}


# Returns filter option lists with counts for populating the filter panel
async def get_filter_options(
    db: AsyncSession,
    source_site: str | None = None,
    is_complete: bool | None = None,
    completion_status: str | None = None,
    is_favourite: bool | None = None,
    is_source_available: bool | None = None,
    import_method: str | None = None,
    text_search: str | None = None,
    author_ids: list[int] | None = None,
    fandom_ids: list[int] | None = None,
    relationship_ids: list[int] | None = None,
    character_ids: list[int] | None = None,
    tag_ids: list[int] | None = None,
    rating: str | None = None,
    warnings: str | None = None,
    categories: str | None = None,
    reading_status: str | None = None,
    collection_id: int | None = None,
) -> dict:
    from sqlalchemy import exists, and_
    from backend.models.fandom import Fandom, fic_fandoms
    from backend.models.relationship import Relationship as RelModel, fic_relationships
    from backend.models.character import Character, FicCharacter
    from backend.models.collection import fic_collections

    def _build_conditions(exclude: str | None = None):
        conditions = []

        if source_site and exclude != "source_site":
            conditions.append(Fic.source_site == source_site)

        if is_complete is not None and exclude != "is_complete":
            conditions.append(Fic.is_complete == is_complete)

        if completion_status is not None and exclude != "completion_status":
            conditions.append(Fic.completion_status == completion_status)

        if is_favourite is not None:
            conditions.append(Fic.is_favourite == is_favourite)

        if is_source_available is not None and exclude != "is_source_available":
            conditions.append(Fic.is_source_available == is_source_available)

        if import_method and exclude != "import_method":
            conditions.append(Fic.import_method == import_method)

        if text_search:
            term = f"%{text_search}%"
            author_match = exists(
                select(1).select_from(fic_authors.join(Author)).where(
                    and_(fic_authors.c.fic_id == Fic.id, Author.name.ilike(term))
                )
            )
            conditions.append(Fic.title.ilike(term) | Fic.summary.ilike(term) | author_match)

        if author_ids and exclude != "author_ids":
            conditions.append(exists(
                select(1).where(and_(fic_authors.c.fic_id == Fic.id, fic_authors.c.author_id.in_(author_ids)))
            ))

        if fandom_ids and exclude != "fandom_ids":
            conditions.append(exists(
                select(1).where(and_(fic_fandoms.c.fic_id == Fic.id, fic_fandoms.c.fandom_id.in_(fandom_ids)))
            ))

        if relationship_ids and exclude != "relationship_ids":
            conditions.append(exists(
                select(1).where(and_(fic_relationships.c.fic_id == Fic.id, fic_relationships.c.relationship_id.in_(relationship_ids)))
            ))

        if character_ids and exclude != "character_ids":
            conditions.append(exists(
                select(1).where(and_(FicCharacter.fic_id == Fic.id, FicCharacter.character_id.in_(character_ids)))
            ))

        if tag_ids and exclude != "tag_ids":
            conditions.append(exists(
                select(1).where(and_(fic_tags.c.fic_id == Fic.id, fic_tags.c.tag_id.in_(tag_ids)))
            ))

        if rating and exclude != "rating":
            conditions.append(Fic.rating == rating)

        if warnings:
            conditions.append(Fic.warnings.ilike(f"%{warnings}%"))

        if categories:
            conditions.append(Fic.categories.ilike(f"%{categories}%"))

        if reading_status and exclude != "reading_status":
            conditions.append(Fic.reading_status == reading_status)
            
        if collection_id is not None:
            conditions.append(exists(
                select(1).where(and_(fic_collections.c.fic_id == Fic.id, fic_collections.c.collection_id == collection_id))
            ))

        return conditions

    def _filtered_fic_ids(exclude: str | None = None):
        q = select(Fic.id)
        for c in _build_conditions(exclude):
            q = q.where(c)
        return q

    author_rows = await db.execute(
        select(Author.id, Author.name, func.count(fic_authors.c.fic_id))
        .join(fic_authors, fic_authors.c.author_id == Author.id)
        .where(fic_authors.c.fic_id.in_(_filtered_fic_ids("author_ids")))
        .group_by(Author.id, Author.name)
        .order_by(Author.name)
    )

    fandom_rows = await db.execute(
        select(Fandom.id, Fandom.name, func.count(fic_fandoms.c.fic_id))
        .join(fic_fandoms, fic_fandoms.c.fandom_id == Fandom.id)
        .where(fic_fandoms.c.fic_id.in_(_filtered_fic_ids("fandom_ids")))
        .group_by(Fandom.id, Fandom.name)
        .order_by(Fandom.name)
    )

    rel_rows = await db.execute(
        select(RelModel.id, RelModel.name, func.count(fic_relationships.c.fic_id))
        .join(fic_relationships, fic_relationships.c.relationship_id == RelModel.id)
        .where(fic_relationships.c.fic_id.in_(_filtered_fic_ids("relationship_ids")))
        .group_by(RelModel.id, RelModel.name)
        .order_by(RelModel.name)
    )

    char_rows = await db.execute(
        select(Character.id, Character.name, func.count(FicCharacter.fic_id))
        .join(FicCharacter, FicCharacter.character_id == Character.id)
        .where(FicCharacter.fic_id.in_(_filtered_fic_ids("character_ids")))
        .group_by(Character.id, Character.name)
        .order_by(Character.name)
    )

    tag_rows = await db.execute(
        select(Tag.id, Tag.name, Tag.tag_type, func.count(fic_tags.c.fic_id))
        .join(fic_tags, fic_tags.c.tag_id == Tag.id)
        .where(fic_tags.c.fic_id.in_(_filtered_fic_ids("tag_ids")))
        .group_by(Tag.id, Tag.name, Tag.tag_type)
        .order_by(Tag.name)
    )

    filtered_ids = _filtered_fic_ids("rating")
    rating_rows = await db.execute(
        select(Fic.rating, func.count(Fic.id))
        .where(Fic.rating.isnot(None), Fic.id.in_(filtered_ids))
        .group_by(Fic.rating)
        .order_by(Fic.rating)
    )

    source_rows = await db.execute(
        select(Fic.source_site, func.count(Fic.id))
        .where(Fic.id.in_(_filtered_fic_ids("source_site")))
        .group_by(Fic.source_site)
        .order_by(Fic.source_site)
    )

    completion_rows = await db.execute(
        select(Fic.completion_status, func.count(Fic.id))
        .where(Fic.id.in_(_filtered_fic_ids("completion_status")))
        .group_by(Fic.completion_status)
        .order_by(Fic.completion_status)
    )

    return {
        "authors": [{"id": r[0], "name": r[1], "count": r[2]} for r in author_rows],
        "fandoms": [{"id": r[0], "name": r[1], "count": r[2]} for r in fandom_rows],
        "relationships": [{"id": r[0], "name": r[1], "count": r[2]} for r in rel_rows],
        "characters": [{"id": r[0], "name": r[1], "count": r[2]} for r in char_rows],
        "tags": [{"id": r[0], "name": r[1], "tag_type": r[2], "count": r[3]} for r in tag_rows],
        "ratings": [{"value": r[0], "count": r[1]} for r in rating_rows],
        "sources": [{"value": r[0], "count": r[1]} for r in source_rows],
        "completion_statuses": [{"value": r[0], "count": r[1]} for r in completion_rows],
    }
