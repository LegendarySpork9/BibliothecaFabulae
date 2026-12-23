# Load libraries
import json
import os
import shutil

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, status
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.dependencies import get_current_user
from backend.core.database import get_db
from backend.models.user import User
from backend.services.collection_service import (
    add_fic_to_collection,
    create_collection,
    delete_collection,
    get_collection,
    get_collection_fics,
    list_collections,
    remove_fic_from_collection,
    update_collection,
)

router = APIRouter(prefix="/api/collections", tags=["collections"])


class CreateCollectionRequest(BaseModel):
    name: str
    description: str | None = None
    collection_type: str = "user"
    filter_rule: str | None = None


class UpdateCollectionRequest(BaseModel):
    name: str | None = None
    description: str | None = None
    filter_rule: str | None = None


@router.get("")
async def get_collections(
    collection_type: str | None = Query(None),
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await list_collections(db, collection_type=collection_type)


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_new_collection(
    body: CreateCollectionRequest,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if body.collection_type not in ("user", "smart"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="collection_type must be 'user' or 'smart'",
        )

    if body.collection_type == "smart":
        if not body.filter_rule:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="filter_rule is required for smart collections",
            )

        try:
            json.loads(body.filter_rule)

        except (json.JSONDecodeError, TypeError):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="filter_rule must be valid JSON",
            )

    return await create_collection(
        db, body.name, body.description,
        collection_type=body.collection_type,
        filter_rule=body.filter_rule,
    )


@router.get("/{collection_id}")
async def get_single_collection(
    collection_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await get_collection(db, collection_id)

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )


@router.patch("/{collection_id}")
async def update_existing_collection(
    collection_id: int,
    body: UpdateCollectionRequest,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if body.filter_rule is not None:
        try:
            json.loads(body.filter_rule)
            
        except (json.JSONDecodeError, TypeError):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="filter_rule must be valid JSON",
            )

    try:
        return await update_collection(
            db, collection_id, name=body.name, description=body.description,
            filter_rule=body.filter_rule,
        )

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )


@router.delete("/{collection_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_collection(
    collection_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        await delete_collection(db, collection_id)

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )


@router.patch("/{collection_id}/favourite")
async def toggle_favourite(
    collection_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.models.collection import Collection

    result = await db.execute(
        select(Collection).where(Collection.id == collection_id)
    )
    col = result.scalar_one_or_none()

    if not col:
        raise HTTPException(status_code=404, detail="Collection not found")

    col.is_favourite = not col.is_favourite
    await db.flush()

    return {"is_favourite": col.is_favourite}


@router.post("/{collection_id}/fics/{fic_id}")
async def add_fic(
    collection_id: int,
    fic_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await add_fic_to_collection(db, collection_id, fic_id)

    except ValueError as e:
        msg = str(e)
        code = status.HTTP_400_BAD_REQUEST if "smart collection" in msg else status.HTTP_404_NOT_FOUND
        raise HTTPException(status_code=code, detail=msg)


@router.delete("/{collection_id}/fics/{fic_id}")
async def remove_fic(
    collection_id: int,
    fic_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await remove_fic_from_collection(db, collection_id, fic_id)

    except ValueError as e:
        msg = str(e)
        code = status.HTTP_400_BAD_REQUEST if "smart collection" in msg else status.HTTP_404_NOT_FOUND
        raise HTTPException(status_code=code, detail=msg)


@router.get("/{collection_id}/fics")
async def list_collection_fics(
    collection_id: int,
    sort: str = Query("position"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await get_collection_fics(
            db, collection_id, sort=sort, limit=limit, offset=offset
        )

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )


@router.get("/{collection_id}/cover")
async def get_cover_image(
    collection_id: int,
    db: AsyncSession = Depends(get_db),
):
    from backend.models.collection import Collection

    result = await db.execute(
        select(Collection).where(Collection.id == collection_id)
    )
    col = result.scalar_one_or_none()

    if not col or not col.cover_image_path or not os.path.exists(col.cover_image_path):
        raise HTTPException(status_code=404, detail="No cover image")

    return FileResponse(col.cover_image_path)


@router.post("/{collection_id}/cover")
async def upload_cover_image(
    collection_id: int,
    file: UploadFile = File(...),
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.models.collection import Collection
    from backend.models.settings import Settings

    result = await db.execute(
        select(Collection).where(Collection.id == collection_id)
    )
    col = result.scalar_one_or_none()

    if not col:
        raise HTTPException(status_code=404, detail="Collection not found")

    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image")

    settings_result = await db.execute(select(Settings).where(Settings.id == 1))
    settings_row = settings_result.scalar_one_or_none()

    if not settings_row or not settings_row.storage_path:
        raise HTTPException(status_code=500, detail="Storage not configured")

    covers_dir = os.path.join(settings_row.storage_path, "collection_covers")
    os.makedirs(covers_dir, exist_ok=True)

    ext = os.path.splitext(file.filename or "cover.jpg")[1] or ".jpg"
    filename = f"{collection_id}{ext}"
    filepath = os.path.join(covers_dir, filename)

    with open(filepath, "wb") as f:
        shutil.copyfileobj(file.file, f)

    if col.cover_image_path and col.cover_image_path != filepath and os.path.exists(col.cover_image_path):
        os.remove(col.cover_image_path)

    col.cover_image_path = filepath
    await db.flush()

    return {"cover_image_url": f"/api/collections/{collection_id}/cover"}


@router.delete("/{collection_id}/cover")
async def delete_cover_image(
    collection_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.models.collection import Collection

    result = await db.execute(
        select(Collection).where(Collection.id == collection_id)
    )
    col = result.scalar_one_or_none()

    if not col:
        raise HTTPException(status_code=404, detail="Collection not found")

    if col.cover_image_path and os.path.exists(col.cover_image_path):
        os.remove(col.cover_image_path)

    col.cover_image_path = None
    await db.flush()

    return {"success": True}
