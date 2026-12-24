# Load libraries
import os

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.dependencies import get_current_user
from backend.core.database import get_db
from backend.models.user import User

router = APIRouter(prefix="/api/voice-profiles", tags=["voice-profiles"])


# Request body for updating a voice profile's name or inference params
class VoiceProfileUpdate(BaseModel):
    name: str | None = None
    temperature: float | None = None
    repetition_penalty: float | None = None
    top_k: int | None = None
    top_p: float | None = None
    speed: float | None = None
    gpt_cond_len: int | None = None
    cleanup_voice: bool | None = None
    seed: int | None = -1


# Request body for previewing a voice profile with sample text
class PreviewRequest(BaseModel):
    voice_profile_id: int
    text: str = "Hello, this is a preview of this character voice."


# Request body for assigning a voice profile to a character
class VoiceAssignmentRequest(BaseModel):
    voice_profile_id: int


# Uploads a reference audio clip to create a new voice profile
@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_profile(
    name: str = Form(...),
    file: UploadFile = File(...),
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.voice_profile_service import upload_reference_clip

    max_size = 50 * 1024 * 1024
    file_bytes = await file.read()

    if len(file_bytes) > max_size:
        raise HTTPException(status_code=413, detail=f"File too large (max {max_size // (1024 * 1024)} MB)")

    try:
        result = await upload_reference_clip(db, name, file_bytes, file.filename or "upload.wav")
        await db.commit()
        return result

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# Returns all voice profiles with their clips and inference params
@router.get("")
async def list_profiles(
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.voice_profile_service import list_voice_profiles

    return await list_voice_profiles(db)


# Returns a single voice profile by ID
@router.get("/{profile_id}")
async def get_profile(
    profile_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.voice_profile_service import get_voice_profile

    profile = await get_voice_profile(db, profile_id)

    if profile is None:
        raise HTTPException(status_code=404, detail="Voice profile not found")

    return profile


# Updates a voice profile's name or inference parameters
@router.patch("/{profile_id}")
async def update_profile(
    profile_id: int,
    body: VoiceProfileUpdate,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.voice_profile_service import update_voice_profile

    result = await update_voice_profile(
        db, profile_id,
        name=body.name,
        temperature=body.temperature,
        repetition_penalty=body.repetition_penalty,
        top_k=body.top_k,
        top_p=body.top_p,
        speed=body.speed,
        gpt_cond_len=body.gpt_cond_len,
        cleanup_voice=body.cleanup_voice,
        seed=body.seed,
    )

    if result is None:
        raise HTTPException(status_code=404, detail="Voice profile not found")

    await db.commit()
    return result


# Deletes a voice profile and its reference clips from disk
@router.delete("/{profile_id}")
async def delete_profile(
    profile_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.voice_profile_service import delete_voice_profile

    deleted = await delete_voice_profile(db, profile_id)

    if not deleted:
        raise HTTPException(status_code=404, detail="Voice profile not found")

    await db.commit()
    return {"deleted": True}


# Streams the primary reference clip for a voice profile
@router.get("/{profile_id}/clip")
async def get_clip(
    profile_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.voice_profile_service import get_voice_profile

    profile = await get_voice_profile(db, profile_id)

    if profile is None:
        raise HTTPException(status_code=404, detail="Voice profile not found")

    clip_path = profile["reference_clip_path"]

    if not clip_path or not os.path.isfile(clip_path):
        raise HTTPException(status_code=404, detail="Reference clip file not found")

    return FileResponse(clip_path, media_type="audio/wav")


# Validates an uploaded audio file for use as a reference clip
@router.post("/validate-clip")
async def validate_clip(
    file: UploadFile = File(...),
    _user: User = Depends(get_current_user),
):
    from backend.services.voice_profile_service import validate_reference_clip

    file_bytes = await file.read()
    return validate_reference_clip(file_bytes)


# Adds an additional reference clip to an existing voice profile
@router.post("/{profile_id}/clips", status_code=status.HTTP_201_CREATED)
async def add_clip(
    profile_id: int,
    file: UploadFile = File(...),
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.voice_profile_service import add_clip_to_profile

    file_bytes = await file.read()

    try:
        result = await add_clip_to_profile(db, profile_id, file_bytes, file.filename or "clip.wav")
        await db.commit()
        return result
    
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# Removes a reference clip from a voice profile
@router.delete("/{profile_id}/clips/{clip_id}")
async def remove_clip(
    profile_id: int,
    clip_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.voice_profile_service import remove_clip_from_profile

    try:
        result = await remove_clip_from_profile(db, profile_id, clip_id)
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    if result is None:
        raise HTTPException(status_code=404, detail="Clip not found")

    await db.commit()
    return result


# Streams the audio for a specific clip within a voice profile
@router.get("/{profile_id}/clips/{clip_id}/audio")
async def get_clip_audio(
    profile_id: int,
    clip_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from sqlalchemy import select as sa_select
    from backend.models.voice_profile import VoiceProfileClip

    result = await db.execute(
        sa_select(VoiceProfileClip).where(
            VoiceProfileClip.id == clip_id,
            VoiceProfileClip.voice_profile_id == profile_id,
        )
    )
    clip = result.scalar_one_or_none()

    if clip is None or not os.path.isfile(clip.clip_path):
        raise HTTPException(status_code=404, detail="Clip not found")

    return FileResponse(clip.clip_path, media_type="audio/wav")


# Synthesises a preview of a voice profile using XTTS (not yet implemented)
@router.post("/preview")
async def preview_voice(
    body: PreviewRequest,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    raise HTTPException(
        status_code=501,
        detail="Voice preview requires XTTS engine — not yet implemented",
    )
