# Load libraries
from fastapi import APIRouter, Depends, status
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.dependencies import get_current_user
from backend.core.database import get_db
from backend.models.user import User
from backend.services.bulk_service import (
    bulk_add_tag,
    bulk_add_to_collection,
    bulk_delete_fics,
    bulk_download_epub,
    bulk_remove_from_collection,
    bulk_remove_tag,
    bulk_set_favourite,
)

router = APIRouter(prefix="/api/bulk", tags=["bulk"])


class BulkFavouriteRequest(BaseModel):
    fic_ids: list[int]
    value: bool


class BulkTagRequest(BaseModel):
    fic_ids: list[int]
    tag_id: int


class BulkCollectionRequest(BaseModel):
    fic_ids: list[int]
    collection_id: int


class BulkDeleteRequest(BaseModel):
    fic_ids: list[int]


class BulkEpubRequest(BaseModel):
    fic_ids: list[int]


@router.post("/favourite")
async def set_favourites(
    body: BulkFavouriteRequest,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    count = await bulk_set_favourite(db, body.fic_ids, body.value)

    return {"updated": count}


@router.post("/tag/add")
async def add_tags(
    body: BulkTagRequest,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    count = await bulk_add_tag(db, body.fic_ids, body.tag_id)

    return {"updated": count}


@router.post("/tag/remove")
async def remove_tags(
    body: BulkTagRequest,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    count = await bulk_remove_tag(db, body.fic_ids, body.tag_id)

    return {"updated": count}


@router.post("/collection/add")
async def add_to_collections(
    body: BulkCollectionRequest,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    count = await bulk_add_to_collection(db, body.fic_ids, body.collection_id)

    return {"updated": count}


@router.post("/collection/remove")
async def remove_from_collections(
    body: BulkCollectionRequest,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    count = await bulk_remove_from_collection(db, body.fic_ids, body.collection_id)

    return {"updated": count}


@router.post("/delete")
async def delete_fics(
    body: BulkDeleteRequest,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    count = await bulk_delete_fics(db, body.fic_ids)

    return {"deleted": count}


@router.post("/epub-download")
async def download_epubs(
    body: BulkEpubRequest,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    zip_bytes = await bulk_download_epub(db, body.fic_ids)

    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": "attachment; filename=fics.zip"},
    )
