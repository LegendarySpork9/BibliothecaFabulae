# Load libraries
import os

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.dependencies import get_current_user
from backend.core.database import get_db
from backend.models.user import User

router = APIRouter(prefix="/api/audio", tags=["audio"])


# Request body for starting audio generation
class GenerateRequest(BaseModel):
    fic_id: int
    chapter_id: int
    voice_short_name: str
    audio_type: str = "basic"


# Request body for updating audio storage configuration
class StorageConfigUpdate(BaseModel):
    max_budget_mb: int | None = None
    cache_ttl_days: int | None = None
    favourite_retention_permanent: bool | None = None


# Request body for updating gendered voice assignments
class VoiceConfigUpdate(BaseModel):
    narrator_voice: str | None = None
    male_voice: str | None = None
    female_voice: str | None = None
    unknown_voice: str | None = None


# Returns available Edge TTS voices, optionally filtered
@router.get("/voices")
async def get_voices(
    locale: str | None = None,
    gender: str | None = None,
    search: str | None = None,
    _user: User = Depends(get_current_user),
):
    from backend.tts.edge_tts_engine import search_voices

    voices = await search_voices(query=search, locale=locale, gender=gender)
    return voices


# Generates and streams a preview MP3 for an Edge TTS voice
@router.get("/voices/preview/{voice_short_name}")
async def preview_voice(
    voice_short_name: str,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.audio_service import _get_storage_path
    from backend.tts.edge_tts_engine import generate_preview

    safe_name = os.path.basename(voice_short_name)

    if not safe_name or safe_name != voice_short_name or "\\" in voice_short_name:
        raise HTTPException(status_code=400, detail="Invalid voice name")

    storage_path = await _get_storage_path(db)
    preview_dir = os.path.join(storage_path, "audio", "_previews")
    preview_path = os.path.join(preview_dir, f"{safe_name}.mp3")

    if not os.path.realpath(preview_path).startswith(os.path.realpath(preview_dir)):
        raise HTTPException(status_code=400, detail="Invalid voice name")

    if not os.path.exists(preview_path):
        os.makedirs(preview_dir, exist_ok=True)
        await generate_preview(safe_name, preview_path)

    return FileResponse(preview_path, media_type="audio/mpeg")


# Starts background audio generation for a chapter
@router.post("/generate", status_code=status.HTTP_202_ACCEPTED)
async def generate_audio(
    body: GenerateRequest,
    background_tasks: BackgroundTasks,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.audio_service import run_audio_generation, start_audio_generation

    try:
        result = await start_audio_generation(
            db,
            fic_id=body.fic_id,
            chapter_id=body.chapter_id,
            voice_short_name=body.voice_short_name,
            audio_type=body.audio_type,
        )

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    if result.get("status") == "cached":
        return result

    if result["status"] == "queued":
        background_tasks.add_task(
            run_audio_generation,
            job_id=result["job_id"],
            fic_id=body.fic_id,
            chapter_id=body.chapter_id,
            voice_short_name=body.voice_short_name,
            audio_type=body.audio_type,
        )

    return result


# Returns the current status of an audio generation job
@router.get("/jobs/{job_id}")
async def get_job_status(
    job_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.audio_service import get_audio_job_status

    job = await get_audio_job_status(db, job_id)

    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")

    return job


# Checks if cached audio exists for a chapter and audio type
@router.get("/cache/{fic_id}/{chapter_id}")
async def check_chapter_cache(
    fic_id: int,
    chapter_id: int,
    audio_type: str = Query("basic"),
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.audio_service import get_cached_audio

    cache = await get_cached_audio(db, fic_id, chapter_id, audio_type)

    if cache is None:
        return {"cached": False}

    return {
        "cached": True,
        "paragraph_count": cache.paragraph_count,
        "voice_short_name": cache.voice_short_name,
        "audio_type": cache.audio_type,
    }


# Serves a single paragraph's MP3 audio file
@router.get("/file/{fic_id}/{chapter_id}/{paragraph_index}")
async def serve_audio_file(
    fic_id: int,
    chapter_id: int,
    paragraph_index: int,
    audio_type: str = Query("basic"),
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.audio_service import get_audio_file_path

    file_path = await get_audio_file_path(
        db, fic_id, chapter_id, paragraph_index, audio_type
    )

    if file_path is None:
        raise HTTPException(status_code=404, detail="Audio file not found")

    return FileResponse(file_path, media_type="audio/mpeg")


# Deletes all cached audio for a fic, optionally by audio type
@router.delete("/cache/fic/{fic_id}")
async def delete_fic_cache(
    fic_id: int,
    audio_type: str | None = Query(None),
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.audio_service import delete_fic_audio

    deleted = await delete_fic_audio(db, fic_id, audio_type=audio_type)
    return {"success": True, "deleted": deleted}


# Deletes cached audio for a specific chapter
@router.delete("/cache/{fic_id}/{chapter_id}")
async def delete_chapter_cache(
    fic_id: int,
    chapter_id: int,
    audio_type: str = Query("basic"),
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.audio_service import delete_chapter_audio

    await delete_chapter_audio(db, fic_id, chapter_id, audio_type)
    return {"success": True}


# Returns audio storage usage statistics and budget
@router.get("/storage")
async def get_storage(
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.audio_service import get_audio_storage_usage

    return await get_audio_storage_usage(db)


# Updates audio storage budget, TTL, or favourite retention settings
@router.patch("/storage")
async def update_storage(
    body: StorageConfigUpdate,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.audio_service import update_audio_storage_config

    return await update_audio_storage_config(
        db,
        max_budget_mb=body.max_budget_mb,
        cache_ttl_days=body.cache_ttl_days,
        favourite_retention_permanent=body.favourite_retention_permanent,
    )


# Clears all cached audio across all fics
@router.delete("/cache")
async def clear_all_cache(
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.audio_service import clear_all_audio_cache

    deleted = await clear_all_audio_cache(db)
    return {"success": True, "deleted": deleted}


# Returns a summary of cached audio grouped by fic
@router.get("/cache/summary")
async def get_cache_summary(
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.audio_service import get_cached_fics_summary

    return await get_cached_fics_summary(db)


# Returns the global gendered voice configuration
@router.get("/voice-config")
async def get_global_voice_config(
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.dialogue_service import get_voice_config

    return await get_voice_config(db)


# Returns the voice configuration for a specific fic
@router.get("/voice-config/{fic_id}")
async def get_fic_voice_config(
    fic_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.dialogue_service import get_voice_config

    return await get_voice_config(db, fic_id)


# Updates the global gendered voice assignments
@router.patch("/voice-config")
async def update_global_voice_config(
    body: VoiceConfigUpdate,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.dialogue_service import update_voice_config

    result = await update_voice_config(
        db,
        narrator_voice=body.narrator_voice,
        male_voice=body.male_voice,
        female_voice=body.female_voice,
        unknown_voice=body.unknown_voice,
    )
    await db.commit()
    return result


# Updates the voice assignments for a specific fic
@router.patch("/voice-config/{fic_id}")
async def update_fic_voice_config(
    fic_id: int,
    body: VoiceConfigUpdate,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.dialogue_service import update_voice_config

    result = await update_voice_config(
        db,
        fic_id=fic_id,
        narrator_voice=body.narrator_voice,
        male_voice=body.male_voice,
        female_voice=body.female_voice,
        unknown_voice=body.unknown_voice,
    )
    await db.commit()
    return result


# Returns character voice profile readiness status for a chapter
@router.get("/character-readiness/{fic_id}/{chapter_id}")
async def get_character_readiness(
    fic_id: int,
    chapter_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.gpu_service import _get_config
    from backend.services.voice_profile_service import get_character_voice_assignments

    config = await _get_config(db)
    mode = config.mode
    enabled = mode in ("local_cpu", "remote_gpu")

    if not enabled:
        return {
            "gpu_available": False,
            "gpu_status": "not_configured",
            "mode": mode,
            "characters_in_chapter": [],
            "profiles_needed": 0,
            "profiles_assigned": 0,
            "can_generate": False,
            "reason": "not_configured",
        }

    available = (mode == "local_cpu") or (mode == "remote_gpu" and config.last_health_status == "online")
    assignments = await get_character_voice_assignments(db, fic_id=fic_id)

    characters = []
    profiles_assigned = 0
    profiles_needed = len(assignments)

    for a in assignments:
        has_profile = a["voice_profile_id"] is not None

        if has_profile:
            profiles_assigned += 1

        fallback = None

        if not has_profile:
            gender = (a.get("gender") or "").lower()

            if gender == "male":
                fallback = "male_dialogue"

            elif gender == "female":
                fallback = "female_dialogue"
                
            else:
                fallback = "unknown_dialogue"

        characters.append({
            "character_id": a["character_id"],
            "name": a["character_name"],
            "has_voice_profile": has_profile,
            "voice_profile_name": a.get("voice_profile_name"),
            "fallback": fallback,
        })

    return {
        "gpu_available": available,
        "gpu_status": gpu_config["last_health_status"] or ("online" if gpu_config["mode"] == "local_cpu" else "unknown"),
        "mode": gpu_config["mode"],
        "characters_in_chapter": characters,
        "profiles_needed": profiles_needed,
        "profiles_assigned": profiles_assigned,
        "can_generate": available,
    }
