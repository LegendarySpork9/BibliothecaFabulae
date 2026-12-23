# Load libraries
import json
import logging

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.utils import utcnow
from backend.models.gpu_config import GPUJobQueue, GPUMachineConfig

logger = logging.getLogger(__name__)


# Retrieves or creates the singleton GPU configuration row
async def _get_config(db: AsyncSession) -> GPUMachineConfig:
    result = await db.execute(
        select(GPUMachineConfig).where(GPUMachineConfig.id == 1)
    )
    config = result.scalar_one_or_none()

    if config is None:
        config = GPUMachineConfig(id=1)
        db.add(config)
        await db.flush()

    return config


# Returns the GPU configuration as a dictionary
async def get_gpu_config(db: AsyncSession) -> dict:
    config = await _get_config(db)

    return {
        "mode": config.mode,
        "worker_url": config.worker_url,
        "api_key": config.api_key,
        "last_health_check": config.last_health_check.isoformat() if config.last_health_check else None,
        "last_health_status": config.last_health_status,
        "created_at": config.created_at.isoformat() if config.created_at else None,
        "updated_at": config.updated_at.isoformat() if config.updated_at else None,
    }


# Updates GPU mode, worker URL, or API key
async def update_gpu_config(
    db: AsyncSession,
    mode: str | None = None,
    worker_url: str | None = None,
    api_key: str | None = None,
) -> dict:
    logger.info("Updating GPU config: mode=%s", mode)
    config = await _get_config(db)

    if mode is not None:
        if mode not in ("disabled", "local_cpu", "remote_gpu"):
            raise ValueError(f"Invalid mode: {mode}")
        
        config.mode = mode

    if worker_url is not None:
        config.worker_url = worker_url

    if api_key is not None:
        config.api_key = api_key

    config.updated_at = utcnow()
    await db.flush()

    from backend.services.system_log_service import create_log
    await create_log(db, "info", "gpu", f"GPU config updated: mode={config.mode}")

    return await get_gpu_config(db)


# Checks whether character voice synthesis is enabled
async def is_character_voice_enabled(db: AsyncSession) -> bool:
    config = await _get_config(db)
    return config.mode in ("local_cpu", "remote_gpu")


# Performs a health check on the GPU worker and updates status
async def check_gpu_health(db: AsyncSession) -> dict:
    config = await _get_config(db)

    if config.mode == "disabled":
        return {"status": "disabled", "mode": "disabled"}

    if config.mode == "local_cpu":
        config.last_health_check = utcnow()
        config.last_health_status = "online"
        await db.commit()
        return {"status": "online", "mode": "local_cpu"}

    if not config.worker_url:
        config.last_health_check = utcnow()
        config.last_health_status = "error"
        await db.commit()
        return {"status": "error", "mode": "remote_gpu", "error": "No worker URL configured"}

    headers = {}

    if config.api_key:
        headers["X-API-Key"] = config.api_key

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"{config.worker_url.rstrip('/')}/health",
                headers=headers,
            )
            response.raise_for_status()
            data = response.json()

        config.last_health_check = utcnow()
        config.last_health_status = "online"
        await db.commit()

        return {"status": "online", "mode": "remote_gpu", **data}

    except httpx.ConnectError:
        config.last_health_check = utcnow()
        config.last_health_status = "offline"
        await db.commit()
        return {"status": "offline", "mode": "remote_gpu", "error": "Cannot connect to GPU worker"}

    except Exception as e:
        config.last_health_check = utcnow()
        config.last_health_status = "error"
        await db.commit()
        return {"status": "error", "mode": "remote_gpu", "error": str(e)[:200]}


# Returns whether the GPU worker is currently available for synthesis
async def is_gpu_available(db: AsyncSession) -> bool:
    config = await _get_config(db)

    if config.mode == "local_cpu":
        return True

    if config.mode == "remote_gpu":
        return config.last_health_status == "online"

    return False


# Creates a GPU job queue entry for deferred audio generation
async def queue_gpu_job(
    db: AsyncSession,
    audio_job_id: int,
    fic_id: int,
    chapter_id: int,
    voice_profiles_needed: list[int],
) -> int:
    entry = GPUJobQueue(
        audio_job_id=audio_job_id,
        fic_id=fic_id,
        chapter_id=chapter_id,
        status="queued",
        voice_profiles_needed=json.dumps(voice_profiles_needed),
    )
    db.add(entry)
    await db.flush()

    return entry.id


# Returns the status of a single GPU queue entry
async def get_gpu_queue_status(db: AsyncSession, queue_id: int) -> dict | None:
    result = await db.execute(
        select(GPUJobQueue).where(GPUJobQueue.id == queue_id)
    )
    entry = result.scalar_one_or_none()

    if entry is None:
        return None

    return _queue_entry_to_dict(entry)


# Returns all queued GPU jobs ordered by creation time
async def get_pending_gpu_jobs(db: AsyncSession) -> list[dict]:
    result = await db.execute(
        select(GPUJobQueue)
        .where(GPUJobQueue.status == "queued")
        .order_by(GPUJobQueue.created_at.asc())
    )

    return [_queue_entry_to_dict(e) for e in result.scalars().all()]


# Returns all GPU queue entries ordered by most recent first
async def get_gpu_queue_list(db: AsyncSession) -> list[dict]:
    result = await db.execute(
        select(GPUJobQueue).order_by(GPUJobQueue.created_at.desc())
    )

    return [_queue_entry_to_dict(e) for e in result.scalars().all()]


# Processes pending GPU queue entries when the worker is available
async def process_gpu_queue(db: AsyncSession) -> int:
    config = await _get_config(db)

    if config.mode == "disabled":
        return 0

    if config.mode == "remote_gpu":
        health = await check_gpu_health(db)
        
        if health.get("status") != "online":
            return 0

    result = await db.execute(
        select(GPUJobQueue)
        .where(GPUJobQueue.status == "queued")
        .order_by(GPUJobQueue.created_at.asc())
    )
    pending = result.scalars().all()

    if not pending:
        return 0

    processed = 0

    for entry in pending:
        entry.status = "processing"
        await db.flush()

        try:
            from backend.services.audio_service import run_audio_generation

            from backend.models.audio import AudioJob
            job_result = await db.execute(
                select(AudioJob).where(AudioJob.id == entry.audio_job_id)
            )
            audio_job = job_result.scalar_one_or_none()

            if audio_job is None or audio_job.status == "complete":
                entry.status = "complete"
                entry.completed_at = utcnow()
                await db.flush()
                processed += 1
                continue

            audio_job.status = "queued"
            audio_job.status_message = "GPU available, resuming generation"
            await db.commit()

            await run_audio_generation(
                job_id=audio_job.id,
                fic_id=entry.fic_id,
                chapter_id=entry.chapter_id,
                voice_short_name=audio_job.voice_short_name,
                audio_type="character",
            )

            entry.status = "complete"
            entry.completed_at = utcnow()
            processed += 1

        except Exception as e:
            logger.exception("GPU queue job %d failed", entry.id)
            entry.status = "failed"
            entry.status_message = str(e)[:500]
            entry.completed_at = utcnow()

        await db.flush()

    return processed


# Converts a GPU queue entry to a serialisable dictionary
def _queue_entry_to_dict(entry: GPUJobQueue) -> dict:
    return {
        "id": entry.id,
        "audio_job_id": entry.audio_job_id,
        "fic_id": entry.fic_id,
        "chapter_id": entry.chapter_id,
        "status": entry.status,
        "status_message": entry.status_message,
        "paragraphs_total": entry.paragraphs_total,
        "paragraphs_completed": entry.paragraphs_completed,
        "voice_profiles_needed": json.loads(entry.voice_profiles_needed) if entry.voice_profiles_needed else [],
        "created_at": entry.created_at.isoformat() if entry.created_at else None,
        "completed_at": entry.completed_at.isoformat() if entry.completed_at else None,
    }
