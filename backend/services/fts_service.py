# Load libraries
import logging

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


# Inserts or replaces a chapter's content in the FTS5 index
async def index_chapter(
    db: AsyncSession,
    fic_id: int,
    chapter_id: int,
    title: str,
    content: str,
) -> None:
    await db.execute(
        text(
            "DELETE FROM fic_content_fts "
            "WHERE fic_id = :fic_id AND chapter_id = :chapter_id"
        ),
        {"fic_id": str(fic_id), "chapter_id": str(chapter_id)},
    )
    await db.execute(
        text(
            "INSERT INTO fic_content_fts(fic_id, chapter_id, title, content) "
            "VALUES (:fic_id, :chapter_id, :title, :content)"
        ),
        {
            "fic_id": str(fic_id),
            "chapter_id": str(chapter_id),
            "title": title or "",
            "content": content,
        },
    )


# Removes all FTS5 entries for a fic
async def remove_fic_index(db: AsyncSession, fic_id: int) -> None:
    await db.execute(
        text("DELETE FROM fic_content_fts WHERE fic_id = :fic_id"),
        {"fic_id": str(fic_id)},
    )


# Performs full-text search and returns ranked results with snippets
async def search(
    db: AsyncSession,
    query: str,
    limit: int = 20,
    offset: int = 0,
) -> list[dict]:
    result = await db.execute(
        text(
            "SELECT fic_id, chapter_id, title, "
            "snippet(fic_content_fts, 3, '<mark>', '</mark>', '...', 64) as snippet, "
            "rank, "
            "(SELECT chapter_number FROM chapters WHERE chapters.id = fic_content_fts.chapter_id) as chapter_number "
            "FROM fic_content_fts "
            "WHERE fic_content_fts MATCH :query "
            "ORDER BY rank "
            "LIMIT :limit OFFSET :offset"
        ),
        {"query": query, "limit": limit, "offset": offset},
    )

    rows = result.fetchall()

    return [
        {
            "fic_id": int(row[0]),
            "chapter_id": int(row[1]),
            "chapter_title": row[2] or None,
            "snippet": row[3],
            "rank": row[4],
            "chapter_number": int(row[5]) if row[5] is not None else None,
        }
        for row in rows
    ]


# Returns the total count of matching FTS results
async def search_count(db: AsyncSession, query: str) -> int:
    result = await db.execute(
        text(
            "SELECT count(*) FROM fic_content_fts "
            "WHERE fic_content_fts MATCH :query"
        ),
        {"query": query},
    )

    return result.scalar() or 0
