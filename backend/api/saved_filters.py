# Load libraries
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.dependencies import get_current_user
from backend.core.database import get_db
from backend.models.user import User
from backend.services.saved_filter_service import (
    create_saved_filter,
    delete_saved_filter,
    list_saved_filters,
    update_saved_filter,
)

router = APIRouter(prefix="/api/saved-filters", tags=["saved-filters"])


class CreateSavedFilterRequest(BaseModel):
    name: str
    filter_data: str


class UpdateSavedFilterRequest(BaseModel):
    name: str | None = None
    filter_data: str | None = None


@router.get("")
async def get_saved_filters(
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await list_saved_filters(db)


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_new_saved_filter(
    body: CreateSavedFilterRequest,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await create_saved_filter(db, body.name, body.filter_data)


@router.patch("/{filter_id}")
async def update_existing_saved_filter(
    filter_id: int,
    body: UpdateSavedFilterRequest,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await update_saved_filter(
            db, filter_id, name=body.name, filter_data=body.filter_data
        )

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )


@router.delete("/{filter_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_saved_filter(
    filter_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        await delete_saved_filter(db, filter_id)

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )
