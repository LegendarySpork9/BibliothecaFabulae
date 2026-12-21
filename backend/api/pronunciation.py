# Load libraries
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.dependencies import get_current_user
from backend.core.database import get_db
from backend.models.user import User
from backend.models.voice_profile import PronunciationOverride

router = APIRouter(prefix="/api/pronunciation", tags=["pronunciation"])


# Request body for creating a pronunciation override
class PronunciationCreate(BaseModel):
    word: str
    replacement: str
    case_sensitive: bool = False


# Request body for updating a pronunciation override
class PronunciationUpdate(BaseModel):
    replacement: str | None = None
    case_sensitive: bool | None = None


# Returns all pronunciation overrides ordered by word
@router.get("")
async def list_overrides(
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(PronunciationOverride).order_by(PronunciationOverride.word)
    )

    return [
        {
            "id": o.id,
            "word": o.word,
            "replacement": o.replacement,
            "case_sensitive": o.case_sensitive,
            "created_at": o.created_at.isoformat() if o.created_at else None,
        }
        for o in result.scalars().all()
    ]


# Creates a new pronunciation override for XTTS synthesis
@router.post("", status_code=status.HTTP_201_CREATED)
async def create_override(
    body: PronunciationCreate,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    existing = await db.execute(
        select(PronunciationOverride).where(PronunciationOverride.word == body.word.strip())
    )

    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail=f"Override for '{body.word}' already exists")

    override = PronunciationOverride(
        word=body.word.strip(),
        replacement=body.replacement.strip(),
        case_sensitive=body.case_sensitive,
    )
    db.add(override)
    await db.commit()
    _invalidate_cache()

    return {
        "id": override.id,
        "word": override.word,
        "replacement": override.replacement,
        "case_sensitive": override.case_sensitive,
        "created_at": override.created_at.isoformat() if override.created_at else None,
    }


# Updates the replacement text or case sensitivity of an override
@router.patch("/{override_id}")
async def update_override(
    override_id: int,
    body: PronunciationUpdate,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(PronunciationOverride).where(PronunciationOverride.id == override_id)
    )
    override = result.scalar_one_or_none()

    if override is None:
        raise HTTPException(status_code=404, detail="Override not found")

    if body.replacement is not None:
        override.replacement = body.replacement.strip()

    if body.case_sensitive is not None:
        override.case_sensitive = body.case_sensitive

    await db.commit()
    _invalidate_cache()

    return {
        "id": override.id,
        "word": override.word,
        "replacement": override.replacement,
        "case_sensitive": override.case_sensitive,
        "created_at": override.created_at.isoformat() if override.created_at else None,
    }


# Deletes a pronunciation override by ID
@router.delete("/{override_id}")
async def delete_override(
    override_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(PronunciationOverride).where(PronunciationOverride.id == override_id)
    )
    override = result.scalar_one_or_none()
    
    if override is None:
        raise HTTPException(status_code=404, detail="Override not found")

    await db.delete(override)
    await db.commit()
    _invalidate_cache()
    return {"deleted": True}


# Clears the in-memory pronunciation override cache
def _invalidate_cache():
    from backend.tts.xtts_engine import _pronunciation_cache
    import backend.tts.xtts_engine as xtts
    xtts._pronunciation_cache = None
