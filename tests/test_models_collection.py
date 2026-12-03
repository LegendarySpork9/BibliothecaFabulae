# Load libraries
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.collection import Collection, fic_collections
from backend.models.fic import Fic
from backend.models.saved_filter import SavedFilter
from backend.models.system_log import SystemLog


@pytest.mark.asyncio
async def test_create_collection(db_session: AsyncSession):
    col = Collection(name="Test Collection", collection_type="user")
    db_session.add(col)
    await db_session.flush()

    assert col.id is not None
    assert col.name == "Test Collection"
    assert col.collection_type == "user"


@pytest.mark.asyncio
async def test_source_collection_fields(db_session: AsyncSession):
    col = Collection(
        name="AO3 Series",
        collection_type="source",
        source_site="ao3",
        source_id="12345",
        source_url="https://archiveofourown.org/series/12345",
    )
    db_session.add(col)
    await db_session.flush()

    assert col.source_site == "ao3"
    assert col.source_id == "12345"
    assert col.source_url == "https://archiveofourown.org/series/12345"


@pytest.mark.asyncio
async def test_fic_collection_junction(db_session: AsyncSession):
    fic = Fic(title="Test Fic", source_site="ao3", source_id="1", source_url="http://example.com", import_method="manual_url")
    col = Collection(name="My Col", collection_type="user")
    db_session.add_all([fic, col])
    await db_session.flush()

    await db_session.execute(
        fic_collections.insert().values(fic_id=fic.id, collection_id=col.id, position=1)
    )
    await db_session.flush()

    from sqlalchemy import select, func

    count = await db_session.execute(
        select(func.count()).select_from(fic_collections).where(
            fic_collections.c.collection_id == col.id
        )
    )

    assert count.scalar() == 1


@pytest.mark.asyncio
async def test_create_saved_filter(db_session: AsyncSession):
    sf = SavedFilter(name="My Filter", filter_data='{"rating": "Teen"}')
    db_session.add(sf)
    await db_session.flush()

    assert sf.id is not None
    assert sf.name == "My Filter"
    assert sf.filter_data == '{"rating": "Teen"}'


@pytest.mark.asyncio
async def test_create_system_log(db_session: AsyncSession):
    log = SystemLog(
        log_level="info",
        event_type="sync",
        message="Test log entry",
        source_site="ao3",
    )
    db_session.add(log)
    await db_session.flush()

    assert log.id is not None
    assert log.log_level == "info"
    assert log.event_type == "sync"
    assert log.source_site == "ao3"
