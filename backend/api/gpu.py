# Load libraries
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.dependencies import get_current_user
from backend.core.database import get_db
from backend.models.user import User

router = APIRouter(prefix="/api/gpu", tags=["gpu"])


# Request body for updating GPU configuration
class GPUConfigUpdate(BaseModel):
    mode: str | None = None
    worker_url: str | None = None
    api_key: str | None = None


# Returns the current GPU machine configuration
@router.get("/config")
async def get_config(
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.gpu_service import get_gpu_config

    return await get_gpu_config(db)


# Updates the GPU mode, worker URL, or API key
@router.patch("/config")
async def update_config(
    body: GPUConfigUpdate,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.gpu_service import update_gpu_config

    try:
        result = await update_gpu_config(
            db,
            mode=body.mode,
            worker_url=body.worker_url,
            api_key=body.api_key,
        )
        await db.commit()
        return result

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# Triggers a health check against the GPU worker
@router.post("/health-check")
async def health_check(
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.gpu_service import check_gpu_health

    return await check_gpu_health(db)


# Returns the list of GPU job queue entries
@router.get("/queue")
async def get_queue(
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.gpu_service import get_gpu_queue_list

    return await get_gpu_queue_list(db)


# Manually triggers processing of the GPU job queue
@router.post("/queue/process")
async def process_queue(
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.gpu_service import get_pending_gpu_jobs, is_gpu_available

    available = await is_gpu_available(db)

    if not available:
        raise HTTPException(
            status_code=503,
            detail="GPU is not available for processing",
        )

    pending = await get_pending_gpu_jobs(db)

    return {
        "message": f"Queue processing triggered, {len(pending)} jobs pending",
        "pending_count": len(pending),
    }
