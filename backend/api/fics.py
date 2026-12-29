# Load libraries
import json
import logging
import os

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Literal

from backend.api.dependencies import get_current_user
from backend.core.database import get_db
from backend.models.user import User
from backend.services.fic_service import (
    clear_reading_position,
    delete_fic,
    get_chapter_content,
    get_epub_path,
    get_fic,
    get_fic_chapters,
    get_fics,
    get_filter_options,
    get_reading_position,
    save_reading_position,
    search_fic_content,
    toggle_favourite,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/fics", tags=["fics"])


# Import request body
class ImportRequest(BaseModel):
    url: str


# Import response
class ImportResponse(BaseModel):
    status: str
    message: str


# Fic summary for list views
class FicSummaryItem(BaseModel):
    id: int
    source_site: str
    source_id: str
    title: str
    rating: str | None
    word_count: int | None
    chapter_count: int | None
    is_complete: bool
    is_favourite: bool
    is_source_available: bool
    import_method: str
    date_archived: str | None
    authors: list[dict]


# Paginated fic list response
class FicListResponse(BaseModel):
    items: list[FicSummaryItem]
    total: int


# Generic success response
class SuccessResponse(BaseModel):
    success: bool


# Import a fic from a URL (runs download in background)
@router.post("/import", response_model=ImportResponse, status_code=status.HTTP_202_ACCEPTED)
async def import_fic(
    body: ImportRequest,
    background_tasks: BackgroundTasks,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.import_service import identify_source_site
    from backend.services.download_job_service import create_job

    identification = identify_source_site(body.url)

    if identification is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Could not identify source site for URL: {body.url}",
        )

    site_key, source_id = identification
    job = await create_job(db, body.url, source_site=site_key, source_id=source_id)
    job_id = job.id

    async def _run_import():
        from backend.core.database import async_session
        from backend.services.import_service import import_fic_from_url
        from backend.services.download_job_service import update_job_status
        from backend.services.notification_service import create_notification
        from backend.downloader.fanficfare_wrapper import get_story_metadata, _get_download_lock
        from backend.models.download_job import DownloadJob
        from sqlalchemy import select
        import logging

        logging.getLogger(__name__).info("Background import starting for %s", body.url)

        async with _get_download_lock():
            async with async_session() as session:
                try:
                    await update_job_status(session, job_id, "downloading", "Fetching metadata...")
                    await session.commit()

                except Exception:
                    await session.rollback()
                    logging.getLogger(__name__).warning("Failed to update job status to 'Fetching metadata' for %s", body.url, exc_info=True)

            async with async_session() as session:
                try:
                    meta = await get_story_metadata(url=body.url, site_key=site_key)
                    chapter_count = None

                    if isinstance(meta, dict) and "error" not in meta:
                        raw = meta.get("numChapters") or meta.get("numchapters")

                        if raw:
                            try:
                                chapter_count = int(str(raw).replace(",", "").split("/")[0].strip())

                            except (ValueError, TypeError):
                                pass

                    meta_title = None
                    
                    if isinstance(meta, dict) and "error" not in meta:
                        meta_title = meta.get("title")

                    if chapter_count or meta_title:
                        job_row = (await session.execute(
                            select(DownloadJob).where(DownloadJob.id == job_id)
                        )).scalar_one_or_none()

                        if job_row:
                            if chapter_count:
                                job_row.chapter_count = chapter_count

                            if meta_title:
                                job_row.fic_title = meta_title

                    await update_job_status(session, job_id, "downloading", "Downloading from source...")
                    await session.commit()

                except Exception:
                    await session.rollback()
                    logging.getLogger(__name__).warning("Failed to update job status to 'Downloading' for %s", body.url, exc_info=True)

            async with async_session() as session:
                try:
                    result = await import_fic_from_url(session, body.url)

                    if result.get("chapter_count"):
                        job_row = (await session.execute(
                            select(DownloadJob).where(DownloadJob.id == job_id)
                        )).scalar_one_or_none()
                        
                        if job_row and not job_row.chapter_count:
                            job_row.chapter_count = result["chapter_count"]

                    await update_job_status(
                        session, job_id, "complete", "Import complete",
                        fic_title=result.get("title"), fic_id=result.get("fic_id"),
                    )

                    await session.commit()

                except Exception as e:
                    await session.rollback()
                    logging.getLogger(__name__).exception("Background import failed for %s", body.url)

                    async with async_session() as err_session:
                        try:
                            await update_job_status(
                                err_session, job_id, "failed", str(e),
                            )
                            await create_notification(
                                err_session,
                                type="sync_failed",
                                title="Import Failed",
                                message=f"Failed to import {body.url}: {e}",
                                severity="error",
                            )
                            await err_session.commit()

                        except Exception:
                            await err_session.rollback()
                            logging.getLogger(__name__).error("Failed to record import failure for %s", body.url, exc_info=True)

    background_tasks.add_task(_run_import)

    return {"status": "importing", "message": f"Download started for {body.url}"}


# Get the full supported site directory
@router.get("/sites")
async def list_supported_sites(
    _user: User = Depends(get_current_user),
):
    from backend.services.site_directory import get_site_directory

    return get_site_directory()


# List download jobs with optional filtering
@router.get("/downloads")
async def list_downloads(
    status_filter: str | None = Query(None, alias="status"),
    source_site: str | None = Query(None),
    limit: int = Query(25, ge=1, le=200),
    offset: int = Query(0, ge=0),
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.download_job_service import get_jobs

    return await get_jobs(db, status=status_filter, source_site=source_site, limit=limit, offset=offset)


# Clear completed download jobs
@router.delete("/downloads/completed")
async def clear_completed_downloads(
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.download_job_service import clear_completed_jobs

    count = await clear_completed_jobs(db)

    return {"cleared": count}


# Clear all download jobs
@router.delete("/downloads")
async def clear_all_downloads(
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.download_job_service import clear_all_jobs

    count = await clear_all_jobs(db)

    return {"cleared": count}


# List fics with optional filtering and sorting
@router.get("", response_model=FicListResponse)
async def list_fics(
    source_site: str | None = Query(None),
    is_complete: bool | None = Query(None),
    completion_status: str | None = Query(None),
    is_favourite: bool | None = Query(None),
    is_source_available: bool | None = Query(None),
    import_method: str | None = Query(None),
    text_search: str | None = Query(None),
    author_ids: str | None = Query(None),
    fandom_ids: str | None = Query(None),
    relationship_ids: str | None = Query(None),
    character_ids: str | None = Query(None),
    tag_ids: str | None = Query(None),
    rating: str | None = Query(None),
    warnings: str | None = Query(None),
    categories: str | None = Query(None),
    reading_status: str | None = Query(None),
    collection_id: int | None = Query(None),
    bookmark_rec: bool | None = Query(None),
    sort: str = Query("-date_archived"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    def _parse_ids(val: str | None) -> list[int] | None:
        if not val:
            return None

        try:
            return [int(x.strip()) for x in val.split(",") if x.strip()]

        except ValueError:
            return None

    return await get_fics(
        db,
        source_site=source_site,
        is_complete=is_complete,
        completion_status=completion_status,
        is_favourite=is_favourite,
        is_source_available=is_source_available,
        import_method=import_method,
        text_search=text_search,
        author_ids=_parse_ids(author_ids),
        fandom_ids=_parse_ids(fandom_ids),
        relationship_ids=_parse_ids(relationship_ids),
        character_ids=_parse_ids(character_ids),
        tag_ids=_parse_ids(tag_ids),
        rating=rating,
        warnings=warnings,
        categories=categories,
        reading_status=reading_status,
        collection_id=collection_id,
        bookmark_rec=bookmark_rec,
        sort=sort,
        limit=limit,
        offset=offset,
    )


# Get filter options for the filter panel
@router.get("/filter-options")
async def list_filter_options(
    source_site: str | None = Query(None),
    is_complete: bool | None = Query(None),
    completion_status: str | None = Query(None),
    is_favourite: bool | None = Query(None),
    is_source_available: bool | None = Query(None),
    import_method: str | None = Query(None),
    text_search: str | None = Query(None),
    author_ids: str | None = Query(None),
    fandom_ids: str | None = Query(None),
    relationship_ids: str | None = Query(None),
    character_ids: str | None = Query(None),
    tag_ids: str | None = Query(None),
    rating: str | None = Query(None),
    reading_status: str | None = Query(None),
    collection_id: int | None = Query(None),
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    def _parse_ids(val: str | None) -> list[int] | None:
        if not val:
            return None

        try:
            return [int(x.strip()) for x in val.split(",") if x.strip()]

        except ValueError:
            return None

    return await get_filter_options(
        db,
        source_site=source_site,
        is_complete=is_complete,
        completion_status=completion_status,
        is_favourite=is_favourite,
        is_source_available=is_source_available,
        import_method=import_method,
        text_search=text_search,
        author_ids=_parse_ids(author_ids),
        fandom_ids=_parse_ids(fandom_ids),
        relationship_ids=_parse_ids(relationship_ids),
        character_ids=_parse_ids(character_ids),
        tag_ids=_parse_ids(tag_ids),
        rating=rating,
        reading_status=reading_status,
        collection_id=collection_id,
    )


# Get update check status
@router.get("/update-status")
async def get_update_status(
    _user: User = Depends(get_current_user),
):
    from backend.services.update_service import get_update_check_status

    return get_update_check_status()


# Get a single fic by ID
@router.get("/{fic_id}")
async def read_fic(
    fic_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await get_fic(db, fic_id)

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )


# List chapters for a fic
@router.get("/{fic_id}/chapters")
async def list_chapters(
    fic_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await get_fic_chapters(db, fic_id)


# Get chapter content
@router.get("/{fic_id}/chapters/{chapter_id}")
async def read_chapter(
    fic_id: int,
    chapter_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await get_chapter_content(db, chapter_id)

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )


# Delete a fic
@router.delete("/{fic_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_fic(
    fic_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        from backend.models.fic import Fic

        fic_row = (await db.execute(select(Fic.title, Fic.source_site).where(Fic.id == fic_id))).one_or_none()
        logger.info("Deleting fic", extra={"event_type": "import", "details": json.dumps({"fic_id": fic_id, "title": fic_row[0] if fic_row else None})})
        await delete_fic(db, fic_id)
        logger.info(
            "Fic deleted",
            extra={"event_type": "import", "source_site": fic_row[1] if fic_row else None,
                   "details": json.dumps({"fic_id": fic_id, "title": fic_row[0] if fic_row else None})},
        )

    except ValueError as e:
        logger.warning("Fic deletion failed", extra={"event_type": "import", "details": json.dumps({"fic_id": fic_id, "error": str(e)})})
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )


class ReadingPositionRequest(BaseModel):
    chapter_index: int
    paragraph_index: int
    char_offset: int


# Save reading position for a fic
@router.patch("/{fic_id}/reading-position")
async def update_reading_position(
    fic_id: int,
    body: ReadingPositionRequest,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await save_reading_position(
            db, fic_id, body.chapter_index, body.paragraph_index, body.char_offset
        )

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )


# Get reading position for a fic
@router.get("/{fic_id}/reading-position")
async def get_fic_reading_position(
    fic_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await get_reading_position(db, fic_id)

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )


# Clear reading position (mark as finished)
@router.delete("/{fic_id}/reading-position")
async def clear_fic_reading_position(
    fic_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await clear_reading_position(db, fic_id)

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )


# Toggle a fic's favourite status
@router.patch("/{fic_id}/favourite")
async def toggle_fic_favourite(
    fic_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await toggle_favourite(db, fic_id)

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )


# Download a fic's EPUB file
@router.get("/{fic_id}/epub")
async def download_epub(
    fic_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        path, title = await get_epub_path(db, fic_id)

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )

    import os
    import re

    safe_title = re.sub(r'[^\w\s\-]', '', title).strip()[:100] if title else ''
    filename = f"{safe_title}.epub" if safe_title else os.path.basename(path)

    return FileResponse(
        path,
        media_type="application/epub+zip",
        filename=filename,
    )


class PdfExportRequest(BaseModel):
    page_size: Literal["a5", "6x9", "a4", "letter"] = "a5"
    margin_top_mm: float = Field(default=20, ge=5, le=50)
    margin_bottom_mm: float = Field(default=20, ge=5, le=50)
    margin_inner_mm: float = Field(default=25, ge=5, le=50)
    margin_outer_mm: float = Field(default=15, ge=5, le=50)
    font_family: Literal["serif", "sans-serif"] = "serif"
    font_size_pt: float = Field(default=11, ge=8, le=16)


@router.post("/{fic_id}/pdf")
async def generate_pdf(
    fic_id: int,
    body: PdfExportRequest,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.pdf_service import (
        generate_pdf as gen_pdf,
        BookFormatOptions,
    )

    options = BookFormatOptions(
        page_size=body.page_size,
        margin_top_mm=body.margin_top_mm,
        margin_bottom_mm=body.margin_bottom_mm,
        margin_inner_mm=body.margin_inner_mm,
        margin_outer_mm=body.margin_outer_mm,
        font_family=body.font_family,
        font_size_pt=body.font_size_pt,
    )

    try:
        temp_path, filename = await gen_pdf(db, fic_id, options)
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )

    from starlette.background import BackgroundTask

    return FileResponse(
        temp_path,
        media_type="application/pdf",
        filename=filename,
        background=BackgroundTask(os.unlink, temp_path),
    )


# Full-text search across fic content
@router.get("/search/content")
async def search_content(
    q: str = Query(..., min_length=1),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await search_fic_content(db, q, limit=limit, offset=offset)


# Check a single fic for updates
@router.post("/{fic_id}/check-update")
async def check_update(
    fic_id: int,
    background_tasks: BackgroundTasks,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.update_service import (
        _checking_fic_ids,
        _bulk_check_running,
        check_fic_updates,
    )

    if _bulk_check_running or fic_id in _checking_fic_ids:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An update check is already running for this fic or a bulk check is in progress",
        )

    _checking_fic_ids.add(fic_id)

    async def _run():
        from backend.core.database import async_session
        import logging

        logging.getLogger(__name__).info("Background update check starting for fic %d", fic_id)

        try:
            async with async_session() as session:
                try:
                    result = await check_fic_updates(session, fic_id)
                    await session.commit()

                    logging.getLogger(__name__).info("Update check for fic %d: %s", fic_id, result)

                except Exception:
                    await session.rollback()
                    logging.getLogger(__name__).exception("Update check failed for fic %d", fic_id)

        finally:
            _checking_fic_ids.discard(fic_id)

    background_tasks.add_task(_run)

    return {"status": "checking", "message": f"Update check started for fic {fic_id}"}


# Check all fics for updates
@router.post("/check-updates")
async def check_all_updates(
    background_tasks: BackgroundTasks,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    import backend.services.update_service as update_svc

    if update_svc._bulk_check_running or len(update_svc._checking_fic_ids) > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An update check is already running",
        )

    update_svc._bulk_check_running = True

    async def _run():
        from backend.core.database import async_session
        import logging

        logging.getLogger(__name__).info("Background bulk update check starting")

        try:
            async with async_session() as session:
                try:
                    result = await update_svc.check_all_fic_updates(session)
                    await session.commit()

                    logging.getLogger(__name__).info("Bulk update check: %s", result)

                except Exception:
                    await session.rollback()
                    logging.getLogger(__name__).exception("Bulk update check failed")

        finally:
            update_svc._bulk_check_running = False

    background_tasks.add_task(_run)

    return {"status": "checking", "message": "Update check started for all fics"}


# List version history for a chapter
@router.get("/{fic_id}/chapters/{chapter_id}/versions")
async def list_chapter_versions(
    fic_id: int,
    chapter_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.update_service import get_chapter_versions

    return await get_chapter_versions(db, chapter_id)


# Get a specific chapter version's content
@router.get("/{fic_id}/chapters/{chapter_id}/versions/{version_id}")
async def read_chapter_version(
    fic_id: int,
    chapter_id: int,
    version_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.update_service import get_chapter_version_content

    try:
        content = await get_chapter_version_content(db, version_id)

        return {"version_id": version_id, "content": content}

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )


class CharacterGenderUpdate(BaseModel):
    gender: str | None = None


@router.patch("/characters/{character_id}")
async def update_character_gender(
    character_id: int,
    body: CharacterGenderUpdate,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.models.character import Character

    result = await db.execute(
        select(Character).where(Character.id == character_id)
    )
    character = result.scalar_one_or_none()

    if character is None:
        raise HTTPException(status_code=404, detail="Character not found")

    character.gender = body.gender
    await db.commit()

    return {"id": character.id, "name": character.name, "gender": character.gender}
