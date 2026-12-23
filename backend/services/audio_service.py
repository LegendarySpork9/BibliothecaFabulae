# Load libraries
import logging
import os
import shutil
import time

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database import async_session
from backend.core.utils import utcnow
from backend.models.audio import AudioCache, AudioJob, AudioStorageConfig
from backend.models.fic import Chapter, Fic
from backend.models.settings import Settings

logger = logging.getLogger(__name__)

_generating_chapter_ids: set[int] = set()


# Retrieves the configured storage path from application settings
async def _get_storage_path(db: AsyncSession) -> str:
    result = await db.execute(select(Settings).where(Settings.id == 1))
    settings_row = result.scalar_one_or_none()

    if settings_row is None or not settings_row.storage_path:
        raise ValueError("Storage path not configured")

    return settings_row.storage_path


# Retrieves or creates the singleton audio storage configuration
async def _get_audio_config(db: AsyncSession) -> AudioStorageConfig:
    result = await db.execute(
        select(AudioStorageConfig).where(AudioStorageConfig.id == 1)
    )
    config = result.scalar_one_or_none()

    if config is None:
        config = AudioStorageConfig(id=1)
        db.add(config)
        await db.flush()

    return config


# Starts audio generation for a chapter, returning cached or queued status
async def start_audio_generation(
    db: AsyncSession,
    fic_id: int,
    chapter_id: int,
    voice_short_name: str,
    audio_type: str = "basic",
) -> dict:
    if audio_type == "character":
        from backend.services.gpu_service import is_character_voice_enabled
        if not await is_character_voice_enabled(db):
            raise ValueError("Character voices are not configured. Enable in Settings → GPU.")

    cached = await get_cached_audio(db, fic_id, chapter_id, audio_type)

    if cached and cached.voice_short_name == voice_short_name:
        if audio_type == "gendered" and cached.voice_config_hash:
            from backend.services.dialogue_service import compute_voice_config_hash, get_voice_config
            current_config = await get_voice_config(db, fic_id)
            current_hash = compute_voice_config_hash(current_config)

            if cached.voice_config_hash != current_hash:
                await delete_chapter_audio(db, fic_id, chapter_id, audio_type)

            else:
                return {"status": "cached", "cache_id": cached.id}
            
        elif audio_type == "character" and cached.voice_config_hash:
            from backend.services.dialogue_service import compute_character_voice_config_hash
            current_hash = await compute_character_voice_config_hash(db, fic_id)

            if cached.voice_config_hash != current_hash:
                await delete_chapter_audio(db, fic_id, chapter_id, audio_type)

            else:
                return {"status": "cached", "cache_id": cached.id}
            
        else:
            return {"status": "cached", "cache_id": cached.id}

    existing = await get_audio_job_for_chapter(db, chapter_id, audio_type)

    if existing and existing["status"] in ("queued", "generating"):
        return {"job_id": existing["id"], "status": existing["status"]}

    if chapter_id in _generating_chapter_ids:
        active = await db.execute(
            select(AudioJob).where(
                AudioJob.chapter_id == chapter_id,
                AudioJob.audio_type == audio_type,
                AudioJob.status.in_(["queued", "generating"]),
            )
        )
        active_job = active.scalar_one_or_none()

        if active_job:
            return {"job_id": active_job.id, "status": active_job.status}

    if cached and cached.voice_short_name != voice_short_name:
        await delete_chapter_audio(db, fic_id, chapter_id, audio_type)

    job = AudioJob(
        fic_id=fic_id,
        chapter_id=chapter_id,
        audio_type=audio_type,
        voice_short_name=voice_short_name,
        status="queued",
    )
    db.add(job)
    await db.flush()

    return {"job_id": job.id, "status": "queued"}


# Runs the full audio generation pipeline for a chapter
async def run_audio_generation(
    job_id: int,
    fic_id: int,
    chapter_id: int,
    voice_short_name: str,
    audio_type: str = "basic",
) -> None:
    from backend.tts.edge_tts_engine import generate_chapter_audio

    _generating_chapter_ids.add(chapter_id)
    start_time = time.monotonic()

    try:
        async with async_session() as db:
            result = await db.execute(
                select(AudioJob).where(AudioJob.id == job_id)
            )
            job = result.scalar_one_or_none()

            if job is None:
                return

            job.status = "generating"
            await db.commit()

            ch_result = await db.execute(
                select(Chapter).where(Chapter.id == chapter_id)
            )
            chapter = ch_result.scalar_one_or_none()

            fic_start = await db.execute(select(Fic).where(Fic.id == fic_id))
            fic_for_log = fic_start.scalar_one_or_none()
            fic_title_start = fic_for_log.title if fic_for_log else f"Fic #{fic_id}"
            ch_num = chapter.chapter_number if chapter else "?"

            from backend.services.system_log_service import create_log
            await create_log(db, "info", "audio", f'Audio started: "{fic_title_start}" ch.{ch_num} ({audio_type})')
            await db.commit()

            if chapter is None or not chapter.html_path:
                job.status = "failed"
                job.status_message = "Chapter not found or has no content"
                job.completed_at = utcnow()
                await db.commit()
                return

            if not os.path.exists(chapter.html_path):
                job.status = "failed"
                job.status_message = "Chapter HTML file not found on disk"
                job.completed_at = utcnow()
                await db.commit()
                return

            with open(chapter.html_path, "r", encoding="utf-8") as f:
                html_content = f.read()

            storage_path = await _get_storage_path(db)
            dir_suffix = f"_{audio_type}" if audio_type != "basic" else ""
            output_dir = os.path.join(
                storage_path, "audio", str(fic_id), f"{chapter_id}{dir_suffix}"
            )

            async def on_progress(completed: int, total: int) -> None:
                job.completed_paragraphs = completed
                job.total_paragraphs = total
                await db.commit()

            voice_config_hash = None

            try:
                if audio_type == "character":
                    from backend.services.dialogue_service import (
                        compute_character_voice_config_hash,
                        get_chapter_attributions,
                        get_voice_config,
                        process_chapter_dialogue,
                    )
                    from backend.services.gpu_service import (
                        check_gpu_health,
                        get_gpu_config,
                        is_gpu_available,
                        queue_gpu_job,
                    )
                    from backend.services.voice_profile_service import get_character_voice_assignments
                    from backend.tts.xtts_engine import generate_character_chapter_audio

                    gpu_config = await get_gpu_config(db)

                    if gpu_config["mode"] == "disabled":
                        job.status = "failed"
                        job.status_message = "Character voices not configured"
                        job.completed_at = utcnow()
                        await db.commit()
                        return

                    nlp_result = await process_chapter_dialogue(db, chapter_id)

                    if nlp_result["status"] == "failed":
                        job.status = "failed"
                        job.status_message = f"Dialogue processing failed: {nlp_result.get('error', 'Unknown error')}"
                        job.completed_at = utcnow()
                        await db.commit()
                        return

                    attributions = await get_chapter_attributions(db, chapter_id)
                    assignments = await get_character_voice_assignments(db, fic_id=fic_id)

                    if gpu_config["mode"] == "remote_gpu":
                        health = await check_gpu_health(db)

                        if health.get("status") != "online":
                            profile_ids = [a["voice_profile_id"] for a in assignments if a["voice_profile_id"]]
                            await queue_gpu_job(db, job.id, fic_id, chapter_id, profile_ids)
                            job.status = "queued_gpu"
                            job.status_message = "GPU machine offline, queued for processing"
                            await db.commit()
                            return

                    character_voice_map: dict[int, dict] = {}

                    for assignment in assignments:
                        if assignment["voice_profile_id"]:
                            from backend.services.voice_profile_service import get_all_clip_paths, get_inference_params
                            clip_paths = await get_all_clip_paths(db, assignment["voice_profile_id"])

                            if clip_paths:
                                clip_bytes_list = []

                                for cp in clip_paths:
                                    with open(cp, "rb") as clip_f:
                                        clip_bytes_list.append(clip_f.read())

                                params = await get_inference_params(db, assignment["voice_profile_id"])
                                character_voice_map[assignment["character_id"]] = {
                                    "clips": clip_bytes_list,
                                    "inference_params": params,
                                }

                    fallback_config = await get_voice_config(db, fic_id)
                    voice_config_hash = await compute_character_voice_config_hash(db, fic_id)

                    paragraph_count, total_bytes = await generate_character_chapter_audio(
                        html_content, attributions, character_voice_map,
                        fallback_config, gpu_config, output_dir, on_progress
                    )

                elif audio_type == "gendered":
                    from backend.services.dialogue_service import (
                        compute_voice_config_hash,
                        get_chapter_attributions,
                        get_voice_config,
                        process_chapter_dialogue,
                    )
                    from backend.tts.edge_tts_engine import generate_gendered_chapter_audio

                    nlp_result = await process_chapter_dialogue(db, chapter_id)

                    if nlp_result["status"] == "failed":
                        job.status = "failed"
                        job.status_message = f"Dialogue processing failed: {nlp_result.get('error', 'Unknown error')}"
                        job.completed_at = utcnow()
                        await db.commit()
                        return

                    attributions = await get_chapter_attributions(db, chapter_id)
                    config = await get_voice_config(db, fic_id)
                    voice_config_hash = compute_voice_config_hash(config)

                    voice_map = {
                        "narrator": config["narrator_voice"],
                        "male": config["male_voice"],
                        "female": config["female_voice"],
                        "unknown": config.get("unknown_voice") or config["narrator_voice"],
                    }

                    paragraph_count, total_bytes = await generate_gendered_chapter_audio(
                        html_content, attributions, voice_map, output_dir, on_progress
                    )

                else:
                    paragraph_count, total_bytes = await generate_chapter_audio(
                        html_content, voice_short_name, output_dir, on_progress
                    )

            except Exception as e:
                job.status = "failed"
                job.status_message = str(e)[:500]
                job.completed_at = utcnow()
                await create_log(db, "error", "audio", f"Audio generation failed: type={audio_type}, chapter={chapter_id}: {str(e)[:200]}")
                await db.commit()
                logger.exception(
                    "Audio generation failed for job %d (chapter %d)",
                    job_id, chapter_id,
                )
                return

            if paragraph_count == 0:
                job.status = "failed"
                job.status_message = "No paragraphs found in chapter"
                job.completed_at = utcnow()
                await db.commit()
                return

            fic_result = await db.execute(
                select(Fic).where(Fic.id == fic_id)
            )
            fic = fic_result.scalar_one_or_none()
            is_fav = fic.is_favourite if fic else False

            existing_cache = await db.execute(
                select(AudioCache).where(
                    AudioCache.chapter_id == chapter_id,
                    AudioCache.audio_type == audio_type,
                )
            )
            old_cache = existing_cache.scalar_one_or_none()

            if old_cache:
                await db.delete(old_cache)
                await db.flush()

            cache = AudioCache(
                fic_id=fic_id,
                chapter_id=chapter_id,
                audio_type=audio_type,
                voice_short_name=voice_short_name,
                paragraph_count=paragraph_count,
                file_size_bytes=total_bytes,
                directory_path=output_dir,
                is_favourite_fic=is_fav,
                voice_config_hash=voice_config_hash,
            )
            db.add(cache)

            job.status = "complete"
            job.completed_paragraphs = paragraph_count
            job.total_paragraphs = paragraph_count
            job.completed_at = utcnow()
            await db.commit()

            await enforce_storage_budget(db)
            await db.commit()

            elapsed = time.monotonic() - start_time

            if elapsed > 10:
                from backend.services.notification_service import create_notification

                fic_title = fic.title if fic else f"Fic #{fic_id}"
                await create_notification(
                    db,
                    type="audio_ready",
                    title="Audio Ready",
                    message=f"Audio generation complete for {fic_title} — chapter {chapter.chapter_number}.",
                    severity="success",
                    related_fic_id=fic_id,
                )
                await db.commit()

            fic_title_log = fic.title if fic else f"Fic #{fic_id}"
            await create_log(
                db, "success", "audio",
                f'Audio complete: "{fic_title_log}" ch.{chapter.chapter_number} ({audio_type}), {paragraph_count} paragraphs in {elapsed:.0f}s',
            )
            await db.commit()

            logger.info(
                "Audio generation complete: job=%d chapter=%d paragraphs=%d size=%d elapsed=%.1fs",
                job_id, chapter_id, paragraph_count, total_bytes, elapsed,
            )

    except Exception:
        logger.exception("Unexpected error in audio generation job %d", job_id)

        try:
            async with async_session() as db:
                result = await db.execute(
                    select(AudioJob).where(AudioJob.id == job_id)
                )
                job = result.scalar_one_or_none()

                if job and job.status != "complete":
                    job.status = "failed"
                    job.status_message = "Unexpected error during generation"
                    job.completed_at = utcnow()
                    await db.commit()

        except Exception:
            logger.exception("Failed to mark job %d as failed", job_id)

    finally:
        _generating_chapter_ids.discard(chapter_id)


# Returns the full status of an audio generation job
async def get_audio_job_status(db: AsyncSession, job_id: int) -> dict | None:
    result = await db.execute(select(AudioJob).where(AudioJob.id == job_id))
    job = result.scalar_one_or_none()

    if job is None:
        return None

    return {
        "id": job.id,
        "fic_id": job.fic_id,
        "chapter_id": job.chapter_id,
        "audio_type": job.audio_type,
        "voice_short_name": job.voice_short_name,
        "status": job.status,
        "status_message": job.status_message,
        "total_paragraphs": job.total_paragraphs,
        "completed_paragraphs": job.completed_paragraphs,
        "started_at": job.started_at.isoformat() if job.started_at else None,
        "completed_at": job.completed_at.isoformat() if job.completed_at else None,
    }


# Finds the most recent audio job for a chapter and audio type
async def get_audio_job_for_chapter(
    db: AsyncSession,
    chapter_id: int,
    audio_type: str = "basic",
) -> dict | None:
    result = await db.execute(
        select(AudioJob)
        .where(
            AudioJob.chapter_id == chapter_id,
            AudioJob.audio_type == audio_type,
        )
        .order_by(AudioJob.started_at.desc())
        .limit(1)
    )
    job = result.scalar_one_or_none()

    if job is None:
        return None

    return {
        "id": job.id,
        "status": job.status,
        "total_paragraphs": job.total_paragraphs,
        "completed_paragraphs": job.completed_paragraphs,
    }


# Retrieves the audio cache entry for a chapter if it exists
async def get_cached_audio(
    db: AsyncSession,
    fic_id: int,
    chapter_id: int,
    audio_type: str = "basic",
) -> AudioCache | None:
    result = await db.execute(
        select(AudioCache).where(
            AudioCache.fic_id == fic_id,
            AudioCache.chapter_id == chapter_id,
            AudioCache.audio_type == audio_type,
        )
    )

    return result.scalar_one_or_none()


# Returns the file path for a specific paragraph's audio MP3
async def get_audio_file_path(
    db: AsyncSession,
    fic_id: int,
    chapter_id: int,
    paragraph_index: int,
    audio_type: str = "basic",
) -> str | None:
    cache = await get_cached_audio(db, fic_id, chapter_id, audio_type)

    if cache is None:
        return None

    if paragraph_index < 0 or paragraph_index >= cache.paragraph_count:
        return None

    file_path = os.path.join(cache.directory_path, f"p{paragraph_index:04d}.mp3")

    if not os.path.exists(file_path):
        return None

    cache.last_listened = utcnow()
    await db.flush()

    return file_path


# Deletes cached audio files and database entry for a chapter
async def delete_chapter_audio(
    db: AsyncSession,
    fic_id: int,
    chapter_id: int,
    audio_type: str = "basic",
) -> None:
    cache = await get_cached_audio(db, fic_id, chapter_id, audio_type)

    if cache is None:
        return

    if os.path.isdir(cache.directory_path):
        shutil.rmtree(cache.directory_path, ignore_errors=True)

    await db.delete(cache)
    await db.flush()


# Deletes all cached audio for a fic, optionally filtered by type
async def delete_fic_audio(db: AsyncSession, fic_id: int, audio_type: str | None = None) -> int:
    logger.info("Deleting audio cache for fic %d%s", fic_id, f" (type: {audio_type})" if audio_type else "")
    query = select(AudioCache).where(AudioCache.fic_id == fic_id)

    if audio_type:
        query = query.where(AudioCache.audio_type == audio_type)
        
    result = await db.execute(query)
    caches = result.scalars().all()
    deleted = 0

    for cache in caches:
        if os.path.isdir(cache.directory_path):
            shutil.rmtree(cache.directory_path, ignore_errors=True)

        await db.delete(cache)
        deleted += 1

    if deleted:
        fic_audio_dir = None

        if caches:
            fic_audio_dir = os.path.dirname(caches[0].directory_path)

        if fic_audio_dir and os.path.isdir(fic_audio_dir):
            try:
                os.rmdir(fic_audio_dir)

            except OSError:
                pass

        await db.flush()

        from backend.services.system_log_service import create_log
        type_label = f" ({audio_type})" if audio_type else ""
        await create_log(db, "info", "audio", f"Audio cache deleted: fic={fic_id}{type_label}, {deleted} entries removed")

    return deleted


# Returns the audio storage configuration as a dictionary
async def get_audio_storage_config(db: AsyncSession) -> dict:
    config = await _get_audio_config(db)

    return {
        "max_budget_mb": config.max_budget_mb,
        "cache_ttl_days": config.cache_ttl_days,
        "favourite_retention_permanent": config.favourite_retention_permanent,
    }


# Updates audio storage budget, TTL, and favourite retention settings
async def update_audio_storage_config(
    db: AsyncSession,
    max_budget_mb: int | None = None,
    cache_ttl_days: int | None = None,
    favourite_retention_permanent: bool | None = None,
) -> dict:
    config = await _get_audio_config(db)

    if max_budget_mb is not None:
        config.max_budget_mb = max_budget_mb

    if cache_ttl_days is not None:
        config.cache_ttl_days = cache_ttl_days

    if favourite_retention_permanent is not None:
        config.favourite_retention_permanent = favourite_retention_permanent

    await db.flush()

    return {
        "max_budget_mb": config.max_budget_mb,
        "cache_ttl_days": config.cache_ttl_days,
        "favourite_retention_permanent": config.favourite_retention_permanent,
    }


# Calculates current audio storage usage and budget utilisation
async def get_audio_storage_usage(db: AsyncSession) -> dict:
    total_result = await db.execute(
        select(func.coalesce(func.sum(AudioCache.file_size_bytes), 0))
    )
    total_bytes = total_result.scalar()

    count_result = await db.execute(
        select(func.count(func.distinct(AudioCache.chapter_id)))
    )
    cached_chapters = count_result.scalar()

    config = await _get_audio_config(db)
    budget_bytes = config.max_budget_mb * 1024 * 1024
    utilization_pct = (total_bytes / budget_bytes * 100) if budget_bytes > 0 else 0

    return {
        "total_bytes": total_bytes,
        "budget_mb": config.max_budget_mb,
        "utilization_pct": round(utilization_pct, 1),
        "cached_chapters": cached_chapters,
        "config": {
            "max_budget_mb": config.max_budget_mb,
            "cache_ttl_days": config.cache_ttl_days,
            "favourite_retention_permanent": config.favourite_retention_permanent,
        },
    }


# Removes cached audio older than the configured TTL
async def purge_expired_audio(db: AsyncSession) -> int:
    config = await _get_audio_config(db)
    
    from datetime import timedelta

    cutoff = utcnow() - timedelta(days=config.cache_ttl_days)
    purged = 0

    query = select(AudioCache).where(AudioCache.created_at < cutoff)

    if config.favourite_retention_permanent:
        query = query.where(AudioCache.is_favourite_fic == False)  # noqa: E712

    result = await db.execute(query)
    expired = result.scalars().all()

    for cache in expired:
        if os.path.isdir(cache.directory_path):
            shutil.rmtree(cache.directory_path, ignore_errors=True)

        await db.delete(cache)
        purged += 1

    if purged:
        await db.flush()

    return purged


# Evicts oldest non-favourite audio when storage exceeds the budget
async def enforce_storage_budget(db: AsyncSession) -> int:
    config = await _get_audio_config(db)
    budget_bytes = config.max_budget_mb * 1024 * 1024

    total_result = await db.execute(
        select(func.coalesce(func.sum(AudioCache.file_size_bytes), 0))
    )
    total_bytes = total_result.scalar()

    if total_bytes <= budget_bytes:
        return 0

    evicted = 0

    evict_query = (
        select(AudioCache)
        .where(AudioCache.is_favourite_fic == False)  # noqa: E712
        .order_by(
            AudioCache.last_listened.asc().nullsfirst(),
            AudioCache.created_at.asc(),
        )
    )
    result = await db.execute(evict_query)
    candidates = result.scalars().all()

    for cache in candidates:
        if total_bytes <= budget_bytes:
            break

        total_bytes -= cache.file_size_bytes

        if os.path.isdir(cache.directory_path):
            shutil.rmtree(cache.directory_path, ignore_errors=True)

        await db.delete(cache)
        evicted += 1

    if evicted:
        await db.flush()

    return evicted


# Deletes all cached audio files and database entries
async def clear_all_audio_cache(db: AsyncSession) -> int:
    result = await db.execute(select(AudioCache))
    all_cache = result.scalars().all()
    deleted = 0

    for cache in all_cache:
        if os.path.isdir(cache.directory_path):
            shutil.rmtree(cache.directory_path, ignore_errors=True)

        await db.delete(cache)
        deleted += 1

    if deleted:
        await db.flush()

    return deleted


# Returns a summary of cached audio grouped by fic
async def get_cached_fics_summary(db: AsyncSession) -> list[dict]:
    result = await db.execute(
        select(
            AudioCache.fic_id,
            func.count(func.distinct(AudioCache.chapter_id)).label("chapter_count"),
            func.count(AudioCache.id).label("entry_count"),
            func.sum(AudioCache.file_size_bytes).label("total_bytes"),
        ).group_by(AudioCache.fic_id)
    )
    rows = result.all()

    summaries = []

    for row in rows:
        fic_result = await db.execute(select(Fic).where(Fic.id == row.fic_id))
        fic = fic_result.scalar_one_or_none()

        types_result = await db.execute(
            select(AudioCache.audio_type, func.count(AudioCache.id))
            .where(AudioCache.fic_id == row.fic_id)
            .group_by(AudioCache.audio_type)
        )
        audio_types = {t[0]: t[1] for t in types_result.all()}

        summaries.append({
            "fic_id": row.fic_id,
            "fic_title": fic.title if fic else f"Fic #{row.fic_id}",
            "chapter_count": row.chapter_count,
            "entry_count": row.entry_count,
            "audio_types": audio_types,
            "total_bytes": row.total_bytes or 0,
        })

    return summaries


# Removes voice preview audio files older than one hour
async def purge_old_previews(db: AsyncSession) -> int:
    from datetime import timedelta

    storage_path = await _get_storage_path(db)
    preview_dir = os.path.join(storage_path, "audio", "_previews")

    if not os.path.isdir(preview_dir):
        return 0

    cutoff = time.time() - timedelta(hours=1).total_seconds()
    purged = 0

    for filename in os.listdir(preview_dir):
        filepath = os.path.join(preview_dir, filename)

        try:
            if os.path.isfile(filepath) and os.path.getmtime(filepath) < cutoff:
                os.remove(filepath)
                purged += 1
                
        except OSError:
            pass

    return purged
