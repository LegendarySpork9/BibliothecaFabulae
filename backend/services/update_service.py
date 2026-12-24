# Load libraries
import json
import logging
import os
import re
import tempfile
import zlib

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

_checking_fic_ids: set[int] = set()
_bulk_check_running = False


# Returns the current update check status
def get_update_check_status() -> dict:
    return {
        "bulk_running": _bulk_check_running,
        "checking_fic_ids": list(_checking_fic_ids),
    }


# Returns True if an update check can be started for the given fic
def can_check_fic(fic_id: int) -> bool:
    return not _bulk_check_running and fic_id not in _checking_fic_ids


# Returns True if a bulk update check can be started
def can_check_bulk() -> bool:
    return not _bulk_check_running and len(_checking_fic_ids) == 0

from backend.core.utils import utcnow
from backend.downloader.fanficfare_wrapper import update_fic
from backend.downloader.html_generator import save_chapters_as_html
from backend.models.chapter_version import ChapterVersion
from backend.models.fic import Chapter, Fic
from backend.models.settings import Settings
from backend.models.source import Source
from backend.models.tag import Tag
from backend.services import fts_service
from backend.services.notification_service import create_notification
from backend.services.source_service import get_source_auth_data

logger = logging.getLogger(__name__)


# Checks a single fic for updates and applies them if found
async def check_fic_updates(db: AsyncSession, fic_id: int, bulk_mode: bool = False, status_callback=None) -> dict:
    fic_result = await db.execute(select(Fic).where(Fic.id == fic_id))
    fic = fic_result.scalar_one_or_none()

    if fic is None:
        raise ValueError("Fic not found")

    logger.info("Update check started for fic %d: \"%s\"", fic_id, fic.title)

    if not fic.epub_path or not os.path.exists(fic.epub_path):
        return {"fic_id": fic_id, "has_updates": False, "error": "No EPUB file found"}

    source_result = await db.execute(
        select(Source).where(Source.site_key == fic.source_site)
    )
    source = source_result.scalar_one_or_none()

    auth_data = None
    auth_type = "none"
    delay_ms = 2000

    if source:
        auth_type = source.auth_type or "none"

        if source.auth_data_encrypted:
            auth_data = await get_source_auth_data(db, source.id)

        if source.rate_limit_config:
            rl = json.loads(source.rate_limit_config)
            delay_ms = rl.get("delay_ms", 2000)

    settings_result = await db.execute(select(Settings).where(Settings.id == 1))
    settings_row = settings_result.scalar_one_or_none()

    if not settings_row or not settings_row.storage_path:
        return {"fic_id": fic_id, "has_updates": False, "error": "Storage not configured"}

    with tempfile.TemporaryDirectory() as tmpdir:
        result = await update_fic(
            url=fic.source_url,
            existing_epub=fic.epub_path,
            output_dir=tmpdir,
            site_key=fic.source_site,
            auth_data=auth_data,
            auth_type=auth_type,
            delay_ms=delay_ms,
        )

        if not result.success:
            if "404" in (result.error or "") or "403" in (result.error or ""):
                fic.is_source_available = False
                await db.flush()
                logger.warning(
                    '"%s" is no longer available', fic.title,
                    extra={"event_type": "update_check", "source_site": fic.source_site,
                           "details": json.dumps({"fic_id": fic.id, "title": fic.title, "source_url": fic.source_url})},
                )

                if not bulk_mode:
                    await create_notification(
                        db, type="fic_unavailable",
                        title="Fic Unavailable",
                        message=f'"{fic.title}" is no longer available at the source.',
                        severity="warning",
                        related_fic_id=fic.id,
                    )

                return {"fic_id": fic_id, "has_updates": False, "source_unavailable": True}

            is_rate_limited = "429" in (result.error or "") or "rate limit" in (result.error or "").lower()

            if not bulk_mode:
                await create_notification(
                    db, type="sync_failed",
                    title="Update Check Failed",
                    message=f'Could not check "{fic.title}" for updates: {result.error}',
                    severity="warning" if is_rate_limited else "error",
                    related_fic_id=fic.id,
                )

            logger.error(
                'Update check failed for "%s": %s', fic.title, result.error,
                extra={"event_type": "update_check", "source_site": fic.source_site,
                       "details": json.dumps({"fic_id": fic.id, "title": fic.title, "error": result.error})},
            )
            return {"fic_id": fic_id, "has_updates": False, "error": result.error}

        if not result.has_updates:
            fic.date_last_synced = utcnow()
            await db.flush()

            return {"fic_id": fic_id, "has_updates": False}

        if status_callback:
            await status_callback("updating")

        await _apply_update(db, fic, result, settings_row.storage_path, bulk_mode=bulk_mode)

    return {"fic_id": fic_id, "has_updates": True}


# Applies a downloaded update to an existing fic
async def _apply_update(db, fic, update_result, storage_path, bulk_mode=False) -> None:
    existing_chapters = await db.execute(
        select(Chapter).where(Chapter.fic_id == fic.id).order_by(Chapter.chapter_number)
    )
    existing = {c.chapter_number: c for c in existing_chapters.scalars().all()}

    for ch_data in update_result.new_chapters:
        ch_num = ch_data["chapter_number"]
        old_chapter = existing.get(ch_num)

        if old_chapter and old_chapter.html_path and os.path.exists(old_chapter.html_path):
            with open(old_chapter.html_path, "r", encoding="utf-8") as f:
                old_content = f.read()

            if old_content.strip():
                compressed = zlib.compress(old_content.encode("utf-8"), level=9)
                version = ChapterVersion(
                    chapter_id=old_chapter.id,
                    content=compressed,
                    version_date=utcnow(),
                    word_count=old_chapter.word_count,
                )
                db.add(version)

    html_dir = os.path.join(
        storage_path, "fics_html", fic.source_site, fic.source_id
    )
    chapter_paths = save_chapters_as_html(update_result.new_chapters, html_dir)

    strip_tags = re.compile(r"<[^>]+>")
    added_count = 0

    for i, ch_data in enumerate(update_result.new_chapters):
        ch_num = ch_data["chapter_number"]
        old_chapter = existing.get(ch_num)

        if old_chapter:
            old_chapter.title = ch_data.get("title")
            old_chapter.html_path = chapter_paths[i] if i < len(chapter_paths) else old_chapter.html_path
            old_chapter.word_count = ch_data.get("word_count")

            plain_text = strip_tags.sub(" ", ch_data.get("html_content", ""))
            await fts_service.index_chapter(
                db, fic.id, old_chapter.id, ch_data.get("title", ""), plain_text
            )
            
        else:
            new_chapter = Chapter(
                fic_id=fic.id,
                chapter_number=ch_num,
                title=ch_data.get("title"),
                html_path=chapter_paths[i] if i < len(chapter_paths) else None,
                word_count=ch_data.get("word_count"),
            )
            db.add(new_chapter)
            await db.flush()
            added_count += 1

            plain_text = strip_tags.sub(" ", ch_data.get("html_content", ""))
            await fts_service.index_chapter(
                db, fic.id, new_chapter.id, ch_data.get("title", ""), plain_text
            )

    from backend.downloader.metadata_extractor import load_fff_json_metadata
    from backend.downloader.rating_map import normalize_rating as _normalize_rating
    from backend.services.fic_service import _parse_date, _create_associations

    fff_metadata = load_fff_json_metadata(update_result.epub_path)
    metadata = fff_metadata if fff_metadata else update_result.metadata

    fic.chapter_count = len(update_result.new_chapters)
    fic.word_count = int(metadata.get("numWords", str(metadata.get("numWords", "0"))).replace(",", "")) or fic.word_count

    from backend.services.fic_service import _map_completion_status
    
    fic.completion_status = _map_completion_status(metadata.get("status", ""))
    fic.is_complete = fic.completion_status == "complete"
    fic.date_last_synced = utcnow()
    fic.is_source_available = True

    if metadata.get("title"):
        fic.title = metadata["title"]

    if metadata.get("description"):
        fic.summary = metadata["description"]

    if metadata.get("language"):
        fic.language = metadata["language"]

    if metadata.get("rating"):
        fic.rating = _normalize_rating(metadata["rating"])

    warnings_val = metadata.get("warnings")

    if warnings_val:
        fic.warnings = warnings_val if isinstance(warnings_val, str) else ", ".join(warnings_val)

    categories_val = metadata.get("ao3categories")

    if categories_val:
        fic.categories = categories_val if isinstance(categories_val, str) else ", ".join(categories_val)

    if metadata.get("dateUpdated"):
        new_date_updated = _parse_date(metadata["dateUpdated"])

        if new_date_updated:
            fic.date_updated = new_date_updated
            fic.date_updated_raw = metadata["dateUpdated"]

    if metadata.get("datePublished"):
        new_date_published = _parse_date(metadata["datePublished"])

        if new_date_published:
            fic.date_published = new_date_published
            fic.date_published_raw = metadata["datePublished"]

    if update_result.epub_path and os.path.exists(update_result.epub_path):
        import shutil

        if fic.epub_path and os.path.normpath(update_result.epub_path) != os.path.normpath(fic.epub_path):
            os.makedirs(os.path.dirname(fic.epub_path), exist_ok=True)
            shutil.copy2(update_result.epub_path, fic.epub_path)

    if fff_metadata:
        from backend.models.author import fic_authors
        from backend.models.fandom import fic_fandoms
        from backend.models.relationship import fic_relationships
        from backend.models.character import FicCharacter
        from backend.models.tag import fic_tags

        await db.execute(fic_authors.delete().where(fic_authors.c.fic_id == fic.id))
        await db.execute(fic_fandoms.delete().where(fic_fandoms.c.fic_id == fic.id))
        await db.execute(fic_relationships.delete().where(fic_relationships.c.fic_id == fic.id))

        from sqlalchemy import delete as sa_delete

        await db.execute(sa_delete(FicCharacter).where(FicCharacter.fic_id == fic.id))
        await db.execute(
            fic_tags.delete().where(
                fic_tags.c.fic_id == fic.id,
                fic_tags.c.tag_id.in_(
                    select(Tag.id).where(Tag.tag_type == "source")
                ),
            )
        )
        await db.flush()

        await _create_associations(db, fic, fff_metadata)

    await db.flush()

    logger.info(
        '"%s" has new content', fic.title,
        extra={"event_type": "update_check", "source_site": fic.source_site,
               "details": json.dumps({"fic_id": fic.id, "title": fic.title, "new_chapters": added_count, "total_chapters": len(update_result.new_chapters)})},
    )

    if not bulk_mode:
        await create_notification(
            db, type="fic_updated",
            title="Fic Updated",
            message=f'"{fic.title}" has been updated with new content.',
            severity="info",
            related_fic_id=fic.id,
        )


# Checks all fics for updates
async def check_all_fic_updates(
    db: AsyncSession, source_site: str | None = None,
    skip_fic_ids: set[int] | None = None,
    progress_callback=None,
    suppress_notification: bool = False,
) -> dict:
    logger.info("Batch update check started%s", f" for site {source_site}" if source_site else "")

    query = select(Fic).where(Fic.is_source_available == True)  # noqa: E712

    if source_site:
        query = query.where(Fic.source_site == source_site)

    result = await db.execute(query)
    fics = result.scalars().all()

    fics_to_check = [f for f in fics if not (skip_fic_ids and f.id in skip_fic_ids)]
    total_to_check = len(fics_to_check)

    total_checked = 0
    total_updated = 0
    total_unavailable = 0
    total_failed = 0
    total_skipped = len(fics) - total_to_check
    updated_titles = []
    unavailable_titles = []
    failed_titles = []

    for i, fic in enumerate(fics_to_check):
        if progress_callback:
            await progress_callback(i, total_to_check, fic.title, "checking")

        try:
            async def _fic_status(status):
                if progress_callback:
                    await progress_callback(i, total_to_check, fic.title, status)

            update_result = await check_fic_updates(db, fic.id, bulk_mode=True, status_callback=_fic_status)
            total_checked += 1

            if update_result.get("has_updates"):
                if progress_callback:
                    await progress_callback(i, total_to_check, fic.title, "updated")

                total_updated += 1
                updated_titles.append(fic.title)

            if update_result.get("source_unavailable"):
                total_unavailable += 1
                unavailable_titles.append(fic.title)

            if update_result.get("error"):
                total_failed += 1
                failed_titles.append(fic.title)

        except Exception:
            logger.exception("Error checking updates for fic %d", fic.id)
            await db.rollback()
            total_failed += 1
            failed_titles.append(fic.title)

    summary_parts = [f"Checked {total_checked} fics."]

    if total_updated:
        summary_parts.append(f"{total_updated} updated.")

    if total_unavailable:
        summary_parts.append(f"{total_unavailable} unavailable.")

    if total_failed:
        summary_parts.append(f"{total_failed} failed.")

    detail_parts = [" ".join(summary_parts)]

    if updated_titles:
        detail_parts.append(f"Updated: {', '.join(updated_titles[:10])}")

        if len(updated_titles) > 10:
            detail_parts[-1] += f" and {len(updated_titles) - 10} more"

    if unavailable_titles:
        detail_parts.append(f"Unavailable: {', '.join(unavailable_titles[:10])}")

        if len(unavailable_titles) > 10:
            detail_parts[-1] += f" and {len(unavailable_titles) - 10} more"

    if failed_titles:
        detail_parts.append(f"Failed: {', '.join(failed_titles[:10])}")
        
        if len(failed_titles) > 10:
            detail_parts[-1] += f" and {len(failed_titles) - 10} more"

    log_level = logging.ERROR if total_failed > 0 else logging.WARNING if total_unavailable > 0 else logging.INFO
    notif_type = "sync_failed" if total_failed > total_checked // 2 else "sync_complete"
    severity = "error" if total_failed > 0 else "warning" if total_unavailable > 0 else "success"

    logger.log(
        log_level, " ".join(summary_parts),
        extra={"event_type": "update_check",
               "details": json.dumps({"checked": total_checked, "updated": updated_titles,
                                       "unavailable": unavailable_titles, "failed": failed_titles})},
    )

    if not suppress_notification:
        await create_notification(
            db, type=notif_type,
            title="Update Check Complete",
            message=" ".join(summary_parts),
            severity=severity,
            detail="\n".join(detail_parts) if len(detail_parts) > 1 else None,
        )

    return {
        "total_checked": total_checked,
        "total_updated": total_updated,
        "total_unavailable": total_unavailable,
        "total_failed": total_failed,
    }


# Returns the version history for a chapter
async def get_chapter_versions(db: AsyncSession, chapter_id: int) -> list[dict]:
    result = await db.execute(
        select(ChapterVersion)
        .where(ChapterVersion.chapter_id == chapter_id)
        .order_by(ChapterVersion.version_date.desc())
    )
    versions = result.scalars().all()

    return [
        {
            "id": v.id,
            "chapter_id": v.chapter_id,
            "version_date": v.version_date.isoformat() if v.version_date else None,
            "word_count": v.word_count,
        }
        for v in versions
    ]


# Decompresses and returns a specific version's content
async def get_chapter_version_content(db: AsyncSession, version_id: int) -> str:
    result = await db.execute(
        select(ChapterVersion).where(ChapterVersion.id == version_id)
    )
    version = result.scalar_one_or_none()

    if version is None:
        raise ValueError("Version not found")

    return zlib.decompress(version.content).decode("utf-8")
