# Load libraries
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.dependencies import get_current_user
from backend.core.database import get_db
from backend.models.user import User
from backend.services.tag_service import (
    add_tag_to_fic,
    create_tag,
    delete_tag,
    list_tags,
    remove_tag_from_fic,
)

router = APIRouter(prefix="/api/tags", tags=["tags"])


class CreateTagRequest(BaseModel):
    name: str


@router.get("")
async def get_tags(
    tag_type: str | None = Query(None),
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await list_tags(db, tag_type=tag_type)


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_new_tag(
    body: CreateTagRequest,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await create_tag(db, body.name)

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e),
        )


@router.delete("/{tag_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_tag(
    tag_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        await delete_tag(db, tag_id)

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.post("/fics/{fic_id}/tags/{tag_id}")
async def associate_tag_with_fic(
    fic_id: int,
    tag_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await add_tag_to_fic(db, fic_id, tag_id)

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )


@router.delete("/fics/{fic_id}/tags/{tag_id}")
async def disassociate_tag_from_fic(
    fic_id: int,
    tag_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await remove_tag_from_fic(db, fic_id, tag_id)
