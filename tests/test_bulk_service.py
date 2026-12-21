import tempfile

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.collection import Collection, fic_collections
from backend.models.fic import Chapter, Fic
from backend.models.settings import Settings
from backend.models.tag import Tag, fic_tags
from backend.services.bulk_service import (
    bulk_add_tag,
    bulk_add_to_collection,
    bulk_delete_fics,
    bulk_remove_from_collection,
    bulk_remove_tag,
    bulk_set_favourite,
)


async def _create_fic(db: AsyncSession, source_id: str) -> Fic:
    fic = Fic(
        source_site="ao3",
        source_id=source_id,
        source_url=f"https://example.com/{source_id}",
        title=f"Story {source_id}",
        import_method="manual_url",
    )
    db.add(fic)
    await db.flush()
    return fic


async def _setup_settings(db: AsyncSession, storage_path: str) -> None:
    db.add(Settings(id=1, storage_path=storage_path, setup_complete=True))
    await db.flush()


# --- bulk_set_favourite ---


@pytest.mark.asyncio
async def test_bulk_set_favourite_marks_multiple(db_session: AsyncSession):
    fic1 = await _create_fic(db_session, "fav_1")
    fic2 = await _create_fic(db_session, "fav_2")

    count = await bulk_set_favourite(db_session, [fic1.id, fic2.id], True)

    assert count == 2
    assert fic1.is_favourite is True
    assert fic2.is_favourite is True


@pytest.mark.asyncio
async def test_bulk_set_favourite_unfavourite(db_session: AsyncSession):
    fic1 = await _create_fic(db_session, "fav_3")
    fic1.is_favourite = True
    await db_session.flush()

    count = await bulk_set_favourite(db_session, [fic1.id], False)

    assert count == 1
    assert fic1.is_favourite is False


@pytest.mark.asyncio
async def test_bulk_set_favourite_no_change(db_session: AsyncSession):
    fic1 = await _create_fic(db_session, "fav_4")
    fic1.is_favourite = True
    await db_session.flush()

    count = await bulk_set_favourite(db_session, [fic1.id], True)

    assert count == 0


@pytest.mark.asyncio
async def test_bulk_set_favourite_empty_ids(db_session: AsyncSession):
    count = await bulk_set_favourite(db_session, [], True)
    assert count == 0


@pytest.mark.asyncio
async def test_bulk_set_favourite_nonexistent_fic(db_session: AsyncSession):
    count = await bulk_set_favourite(db_session, [99999], True)
    assert count == 0


# --- bulk_add_tag ---


@pytest.mark.asyncio
async def test_bulk_add_tag_to_multiple(db_session: AsyncSession):
    fic1 = await _create_fic(db_session, "tag_1")
    fic2 = await _create_fic(db_session, "tag_2")
    tag = Tag(name="TestTag", tag_type="user")
    db_session.add(tag)
    await db_session.flush()

    count = await bulk_add_tag(db_session, [fic1.id, fic2.id], tag.id)

    assert count == 2


@pytest.mark.asyncio
async def test_bulk_add_tag_skips_duplicate(db_session: AsyncSession):
    fic1 = await _create_fic(db_session, "tag_3")
    tag = Tag(name="DupTag", tag_type="user")
    db_session.add(tag)
    await db_session.flush()

    await bulk_add_tag(db_session, [fic1.id], tag.id)
    count = await bulk_add_tag(db_session, [fic1.id], tag.id)

    assert count == 0


@pytest.mark.asyncio
async def test_bulk_add_tag_empty_ids(db_session: AsyncSession):
    tag = Tag(name="EmptyTag", tag_type="user")
    db_session.add(tag)
    await db_session.flush()

    count = await bulk_add_tag(db_session, [], tag.id)
    assert count == 0


@pytest.mark.asyncio
async def test_bulk_add_tag_nonexistent_fic(db_session: AsyncSession):
    tag = Tag(name="GhostTag", tag_type="user")
    db_session.add(tag)
    await db_session.flush()

    count = await bulk_add_tag(db_session, [99999], tag.id)
    assert count == 0


# --- bulk_remove_tag ---


@pytest.mark.asyncio
async def test_bulk_remove_tag(db_session: AsyncSession):
    fic1 = await _create_fic(db_session, "rtag_1")
    tag = Tag(name="RemTag", tag_type="user")
    db_session.add(tag)
    await db_session.flush()

    await bulk_add_tag(db_session, [fic1.id], tag.id)
    count = await bulk_remove_tag(db_session, [fic1.id], tag.id)

    assert count == 1


@pytest.mark.asyncio
async def test_bulk_remove_tag_not_present(db_session: AsyncSession):
    fic1 = await _create_fic(db_session, "rtag_2")
    tag = Tag(name="NotPresent", tag_type="user")
    db_session.add(tag)
    await db_session.flush()

    count = await bulk_remove_tag(db_session, [fic1.id], tag.id)
    assert count == 0


@pytest.mark.asyncio
async def test_bulk_remove_tag_empty_ids(db_session: AsyncSession):
    count = await bulk_remove_tag(db_session, [], 1)
    assert count == 0


# --- bulk_add_to_collection ---


@pytest.mark.asyncio
async def test_bulk_add_to_collection(db_session: AsyncSession):
    fic1 = await _create_fic(db_session, "col_1")
    fic2 = await _create_fic(db_session, "col_2")
    col = Collection(name="TestCol")
    db_session.add(col)
    await db_session.flush()

    count = await bulk_add_to_collection(db_session, [fic1.id, fic2.id], col.id)

    assert count == 2


@pytest.mark.asyncio
async def test_bulk_add_to_collection_skips_duplicate(db_session: AsyncSession):
    fic1 = await _create_fic(db_session, "col_3")
    col = Collection(name="DupCol")
    db_session.add(col)
    await db_session.flush()

    await bulk_add_to_collection(db_session, [fic1.id], col.id)
    count = await bulk_add_to_collection(db_session, [fic1.id], col.id)

    assert count == 0


@pytest.mark.asyncio
async def test_bulk_add_to_collection_nonexistent_fic(db_session: AsyncSession):
    col = Collection(name="GhostCol")
    db_session.add(col)
    await db_session.flush()

    count = await bulk_add_to_collection(db_session, [99999], col.id)
    assert count == 0


@pytest.mark.asyncio
async def test_bulk_add_to_collection_empty_ids(db_session: AsyncSession):
    col = Collection(name="EmptyCol")
    db_session.add(col)
    await db_session.flush()

    count = await bulk_add_to_collection(db_session, [], col.id)
    assert count == 0


# --- bulk_remove_from_collection ---


@pytest.mark.asyncio
async def test_bulk_remove_from_collection(db_session: AsyncSession):
    fic1 = await _create_fic(db_session, "rcol_1")
    col = Collection(name="RemCol")
    db_session.add(col)
    await db_session.flush()

    await bulk_add_to_collection(db_session, [fic1.id], col.id)
    count = await bulk_remove_from_collection(db_session, [fic1.id], col.id)

    assert count == 1


@pytest.mark.asyncio
async def test_bulk_remove_from_collection_not_present(db_session: AsyncSession):
    fic1 = await _create_fic(db_session, "rcol_2")
    col = Collection(name="RemCol2")
    db_session.add(col)
    await db_session.flush()

    count = await bulk_remove_from_collection(db_session, [fic1.id], col.id)
    assert count == 0


# --- bulk_delete_fics ---


@pytest.mark.asyncio
async def test_bulk_delete_fics(db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        await _setup_settings(db_session, tmp)
        fic1 = await _create_fic(db_session, "del_1")
        fic2 = await _create_fic(db_session, "del_2")
        await db_session.flush()

        count = await bulk_delete_fics(db_session, [fic1.id, fic2.id])

        assert count == 2


@pytest.mark.asyncio
async def test_bulk_delete_fics_nonexistent(db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        await _setup_settings(db_session, tmp)

        count = await bulk_delete_fics(db_session, [99999])
        assert count == 0


@pytest.mark.asyncio
async def test_bulk_delete_fics_empty_ids(db_session: AsyncSession):
    count = await bulk_delete_fics(db_session, [])
    assert count == 0
