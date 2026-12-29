# Load libraries
import os

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.dependencies import get_current_user
from backend.core.database import get_db
from backend.models.user import User

router = APIRouter(prefix="/api/demucs", tags=["demucs"])


# Request body for searching audio clips
class SearchRequest(BaseModel):
    query: str
    search_paths: list[str] = []


# Request body for running vocal isolation
class IsolateRequest(BaseModel):
    file_path: str


# Request body for approving an isolated clip as a voice profile
class ApproveRequest(BaseModel):
    job_id: str
    name: str
    existing_profile_id: int | None = None


# Searches for audio clips in configured storage paths
@router.post("/search")
async def search_clips(
    body: SearchRequest,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.demucs_service import search_audio_clips

    search_paths = body.search_paths

    if not search_paths:
        from backend.models.settings import Settings
        from sqlalchemy import select

        result = await db.execute(select(Settings).where(Settings.id == 1))
        settings = result.scalar_one_or_none()

        if settings and settings.storage_path:
            search_paths = [settings.storage_path]

    return await search_audio_clips(body.query, search_paths)


# Streams an audio file for preview before isolation
@router.get("/preview")
async def preview_clip(
    path: str,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.models.settings import Settings
    from sqlalchemy import select

    result = await db.execute(select(Settings).where(Settings.id == 1))
    settings = result.scalar_one_or_none()
    storage_path = settings.storage_path if settings else "storage"

    real_path = os.path.realpath(path)
    allowed_roots = [os.path.realpath(storage_path)]

    if not any(real_path.startswith(root + os.sep) or real_path == root for root in allowed_roots):
        raise HTTPException(status_code=403, detail="Access denied: path outside storage directory")

    if not os.path.isfile(real_path):
        raise HTTPException(status_code=404, detail="File not found")

    ext = os.path.splitext(real_path)[1].lower()
    media_types = {".wav": "audio/wav", ".mp3": "audio/mpeg", ".ogg": "audio/ogg", ".flac": "audio/flac"}
    return FileResponse(real_path, media_type=media_types.get(ext, "audio/octet-stream"))


# Runs Demucs vocal isolation on an audio file
@router.post("/isolate")
async def isolate_vocals(
    body: IsolateRequest,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.demucs_service import isolate_vocals as run_isolation

    from backend.models.settings import Settings
    from sqlalchemy import select

    result = await db.execute(select(Settings).where(Settings.id == 1))
    settings = result.scalar_one_or_none()
    storage_path = settings.storage_path if settings else "storage"

    real_input = os.path.realpath(body.file_path)
    real_storage = os.path.realpath(storage_path)

    if not (real_input.startswith(real_storage + os.sep) or real_input == real_storage):
        raise HTTPException(status_code=403, detail="Access denied: path outside storage directory")

    output_dir = os.path.join(storage_path, "demucs_output")

    return await run_isolation(body.file_path, output_dir)


# Returns the result of a Demucs isolation job
@router.get("/result/{job_id}")
async def get_result(
    job_id: str,
    _user: User = Depends(get_current_user),
):
    from backend.services.demucs_service import get_isolation_result

    result = get_isolation_result(job_id)

    if result is None:
        raise HTTPException(status_code=404, detail="Job not found")

    if result["status"] == "complete" and result["output_path"]:
        return FileResponse(result["output_path"], media_type="audio/wav")

    return result


class ExtractSegmentRequest(BaseModel):
    file_path: str
    start_seconds: float
    end_seconds: float
    name: str
    existing_profile_id: int | None = None
    isolate: bool = False


@router.post("/extract-segment")
async def extract_segment(
    body: ExtractSegmentRequest,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    import tempfile

    from backend.models.settings import Settings
    from sqlalchemy import select

    result = await db.execute(select(Settings).where(Settings.id == 1))
    settings = result.scalar_one_or_none()
    storage_path = settings.storage_path if settings else "storage"

    real_input = os.path.realpath(body.file_path)
    real_storage = os.path.realpath(storage_path)

    if not (real_input.startswith(real_storage + os.sep) or real_input == real_storage):
        raise HTTPException(status_code=403, detail="Access denied: path outside storage directory")

    if not os.path.isfile(real_input):
        raise HTTPException(status_code=404, detail="File not found")

    if body.start_seconds < 0 or body.end_seconds <= body.start_seconds:
        raise HTTPException(status_code=400, detail="Invalid time range")

    from backend.services.demucs_service import extract_clip_segment

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp_path = tmp.name

    tmp_vocals = None

    try:
        await extract_clip_segment(real_input, body.start_seconds, body.end_seconds, tmp_path)

        source_file = tmp_path

        if body.isolate:
            from backend.services.demucs_service import isolate_vocals_sync

            demucs_dir = os.path.join(storage_path, "demucs_output")
            vocals_path = await isolate_vocals_sync(tmp_path, demucs_dir)
            source_file = vocals_path
            tmp_vocals = vocals_path

        with open(source_file, "rb") as f:
            file_bytes = f.read()

    finally:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)

    suffix = " (vocals)" if body.isolate else ""
    source_name = f"{os.path.basename(body.file_path)} ({body.start_seconds:.1f}s-{body.end_seconds:.1f}s){suffix}"

    if body.existing_profile_id:
        from backend.services.voice_profile_service import add_clip_to_profile

        try:
            profile = await add_clip_to_profile(db, body.existing_profile_id, file_bytes, source_name)

        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

    else:
        from backend.services.voice_profile_service import upload_reference_clip
        profile = await upload_reference_clip(db, body.name, file_bytes, source_name)

    await db.commit()
    return profile


# Approves an isolated clip as a new or existing voice profile
@router.post("/approve")
async def approve_clip(
    body: ApproveRequest,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.demucs_service import get_isolation_result

    result = get_isolation_result(body.job_id)

    if result is None or result["status"] != "complete" or not result["output_path"]:
        raise HTTPException(status_code=400, detail="Isolation not complete or failed")

    with open(result["output_path"], "rb") as f:
        file_bytes = f.read()

    source_name = os.path.basename(result.get("input_path", "isolated")) + " (vocals)"

    if body.existing_profile_id:
        from backend.services.voice_profile_service import add_clip_to_profile

        try:
            profile = await add_clip_to_profile(db, body.existing_profile_id, file_bytes, source_name)

        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        
    else:
        from backend.services.voice_profile_service import upload_reference_clip
        profile = await upload_reference_clip(db, body.name, file_bytes, source_name)

    await db.commit()
    return profile
