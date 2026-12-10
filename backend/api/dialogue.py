from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.dependencies import get_current_user
from backend.core.database import get_db
from backend.models.user import User

router = APIRouter(prefix="/api/dialogue", tags=["dialogue"])


class AttributionUpdate(BaseModel):
    segment_type: str
    speaker_name: str | None = None
    character_id: int | None = None


class BulkAttributionUpdate(BaseModel):
    updates: list[dict]


@router.post("/process/{chapter_id}")
async def process_chapter(
    chapter_id: int,
    force: bool = False,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.dialogue_service import process_chapter_dialogue

    result = await process_chapter_dialogue(db, chapter_id, force=force)
    await db.commit()
    return result


@router.post("/process/fic/{fic_id}")
async def process_fic(
    fic_id: int,
    force: bool = False,
    background_tasks: BackgroundTasks = None,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.dialogue_service import process_fic_dialogue

    result = await process_fic_dialogue(db, fic_id, force=force)
    await db.commit()
    return result


@router.get("/attributions/{chapter_id}")
async def get_attributions(
    chapter_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.dialogue_service import get_chapter_attributions

    return await get_chapter_attributions(db, chapter_id)


@router.patch("/attributions/{chapter_id}/{paragraph_index}")
async def update_attribution(
    chapter_id: int,
    paragraph_index: int,
    body: AttributionUpdate,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.dialogue_service import update_paragraph_attribution

    result = await update_paragraph_attribution(
        db,
        chapter_id=chapter_id,
        paragraph_index=paragraph_index,
        segment_type=body.segment_type,
        speaker_name=body.speaker_name,
        character_id=body.character_id,
    )
    await db.commit()
    return result


@router.patch("/attributions/{chapter_id}")
async def bulk_update(
    chapter_id: int,
    body: BulkAttributionUpdate,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.dialogue_service import bulk_update_attributions

    result = await bulk_update_attributions(db, chapter_id, body.updates)
    await db.commit()
    return result


@router.get("/status/{chapter_id}")
async def get_nlp_status(
    chapter_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.dialogue_service import get_chapter_nlp_status

    result = await get_chapter_nlp_status(db, chapter_id)

    if result is None:
        return {"chapter_id": chapter_id, "status": "pending"}

    return result
