import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from backend.services.saved_filter_service import (
    create_saved_filter,
    delete_saved_filter,
    list_saved_filters,
    update_saved_filter,
)


# --- create_saved_filter ---


@pytest.mark.asyncio
async def test_create_saved_filter(db_session: AsyncSession):
    result = await create_saved_filter(db_session, "My Filter", '{"rating": "Mature"}')

    assert result["name"] == "My Filter"
    assert result["filter_data"] == '{"rating": "Mature"}'
    assert result["id"] is not None


@pytest.mark.asyncio
async def test_create_saved_filter_empty_data(db_session: AsyncSession):
    result = await create_saved_filter(db_session, "Empty", "{}")

    assert result["name"] == "Empty"
    assert result["filter_data"] == "{}"


# --- list_saved_filters ---


@pytest.mark.asyncio
async def test_list_saved_filters_empty(db_session: AsyncSession):
    result = await list_saved_filters(db_session)
    assert result == []


@pytest.mark.asyncio
async def test_list_saved_filters_returns_all(db_session: AsyncSession):
    await create_saved_filter(db_session, "Alpha", "{}")
    await create_saved_filter(db_session, "Beta", "{}")

    result = await list_saved_filters(db_session)

    assert len(result) == 2
    names = [f["name"] for f in result]
    assert "Alpha" in names
    assert "Beta" in names


@pytest.mark.asyncio
async def test_list_saved_filters_ordered_by_name(db_session: AsyncSession):
    await create_saved_filter(db_session, "Zeta", "{}")
    await create_saved_filter(db_session, "Alpha", "{}")

    result = await list_saved_filters(db_session)

    assert result[0]["name"] == "Alpha"
    assert result[1]["name"] == "Zeta"


# --- update_saved_filter ---


@pytest.mark.asyncio
async def test_update_saved_filter_name(db_session: AsyncSession):
    created = await create_saved_filter(db_session, "Old Name", "{}")

    updated = await update_saved_filter(db_session, created["id"], name="New Name")

    assert updated["name"] == "New Name"
    assert updated["filter_data"] == "{}"


@pytest.mark.asyncio
async def test_update_saved_filter_data(db_session: AsyncSession):
    created = await create_saved_filter(db_session, "DataFilter", '{"old": true}')

    updated = await update_saved_filter(db_session, created["id"], filter_data='{"new": true}')

    assert updated["name"] == "DataFilter"
    assert updated["filter_data"] == '{"new": true}'


@pytest.mark.asyncio
async def test_update_saved_filter_both(db_session: AsyncSession):
    created = await create_saved_filter(db_session, "Both", '{"a": 1}')

    updated = await update_saved_filter(
        db_session, created["id"], name="Updated", filter_data='{"b": 2}'
    )

    assert updated["name"] == "Updated"
    assert updated["filter_data"] == '{"b": 2}'


@pytest.mark.asyncio
async def test_update_saved_filter_not_found(db_session: AsyncSession):
    with pytest.raises(ValueError, match="not found"):
        await update_saved_filter(db_session, 99999, name="Nope")


# --- delete_saved_filter ---


@pytest.mark.asyncio
async def test_delete_saved_filter(db_session: AsyncSession):
    created = await create_saved_filter(db_session, "Delete Me", "{}")

    result = await delete_saved_filter(db_session, created["id"])

    assert result["success"] is True

    remaining = await list_saved_filters(db_session)
    assert len(remaining) == 0


@pytest.mark.asyncio
async def test_delete_saved_filter_not_found(db_session: AsyncSession):
    with pytest.raises(ValueError, match="not found"):
        await delete_saved_filter(db_session, 99999)
