import os

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.dependencies import get_current_user
from backend.core.database import get_db
from backend.models.user import User

router = APIRouter(prefix="/api/audio", tags=["audio"])


class GenerateRequest(BaseModel):
    fic_id: int
    chapter_id: int
    voice_short_name: str
    audio_type: str = "basic"


class StorageConfigUpdate(BaseModel):
    max_budget_mb: int | None = None
    cache_ttl_days: int | None = None
    favourite_retention_permanent: bool | None = None


class VoiceConfigUpdate(BaseModel):
    narrator_voice: str | None = None
    male_voice: str | None = None
    female_voice: str | None = None
    unknown_voice: str | None = None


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


@router.get("/voices/preview/{voice_short_name}")
async def preview_voice(
    voice_short_name: str,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.audio_service import _get_storage_path
    from backend.tts.edge_tts_engine import generate_preview

    storage_path = await _get_storage_path(db)
    preview_dir = os.path.join(storage_path, "audio", "_previews")
    preview_path = os.path.join(preview_dir, f"{voice_short_name}.mp3")

    if not os.path.exists(preview_path):
        os.makedirs(preview_dir, exist_ok=True)
        await generate_preview(voice_short_name, preview_path)

    return FileResponse(preview_path, media_type="audio/mpeg")


@router.post("/generate", status_code=status.HTTP_202_ACCEPTED)
async def generate_audio(
    body: GenerateRequest,
    background_tasks: BackgroundTasks,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.audio_service import run_audio_generation, start_audio_generation

    result = await start_audio_generation(
        db,
        fic_id=body.fic_id,
        chapter_id=body.chapter_id,
        voice_short_name=body.voice_short_name,
        audio_type=body.audio_type,
    )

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


@router.delete("/cache/fic/{fic_id}")
async def delete_fic_cache(
    fic_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.audio_service import delete_fic_audio

    deleted = await delete_fic_audio(db, fic_id)
    return {"success": True, "deleted": deleted}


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


@router.get("/storage")
async def get_storage(
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.audio_service import get_audio_storage_usage

    return await get_audio_storage_usage(db)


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


@router.delete("/cache")
async def clear_all_cache(
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.audio_service import clear_all_audio_cache

    deleted = await clear_all_audio_cache(db)
    return {"success": True, "deleted": deleted}


@router.get("/cache/summary")
async def get_cache_summary(
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.audio_service import get_cached_fics_summary

    return await get_cached_fics_summary(db)


@router.get("/voice-config")
async def get_global_voice_config(
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.dialogue_service import get_voice_config

    return await get_voice_config(db)


@router.get("/voice-config/{fic_id}")
async def get_fic_voice_config(
    fic_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.dialogue_service import get_voice_config

    return await get_voice_config(db, fic_id)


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
