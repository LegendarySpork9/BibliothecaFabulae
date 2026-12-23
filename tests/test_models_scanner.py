import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.scanner import ScannerDiscovery, ScannerSyncState


@pytest.mark.asyncio
async def test_scanner_discovery_defaults(db_session: AsyncSession):
    discovery = ScannerDiscovery(
        scanner_tag="ao3:Character A/Character B",
        source_site="ao3",
        source_id="12345",
        source_url="https://archiveofourown.org/works/12345",
    )
    db_session.add(discovery)
    await db_session.flush()

    result = await db_session.execute(
        select(ScannerDiscovery).where(ScannerDiscovery.id == discovery.id)
    )
    row = result.scalar_one()

    assert row.scanner_tag == "ao3:Character A/Character B"
    assert row.source_site == "ao3"
    assert row.source_id == "12345"
    assert row.is_archived is False
    assert row.is_dismissed is False
    assert row.enrichment_status == "pending"
    assert row.title is None
    assert row.archived_fic_id is None


@pytest.mark.asyncio
async def test_scanner_discovery_enriched(db_session: AsyncSession):
    discovery = ScannerDiscovery(
        scanner_tag="ao3:Ship Tag",
        source_site="ao3",
        source_id="99999",
        source_url="https://archiveofourown.org/works/99999",
        title="Test Fic",
        authors_json='["Author One", "Author Two"]',
        summary="A test summary",
        word_count=50000,
        chapter_count="10/?",
        is_complete=False,
        rating="Mature",
        is_restricted=True,
        enrichment_status="enriched",
    )
    db_session.add(discovery)
    await db_session.flush()

    result = await db_session.execute(
        select(ScannerDiscovery).where(ScannerDiscovery.id == discovery.id)
    )
    row = result.scalar_one()

    assert row.title == "Test Fic"
    assert row.word_count == 50000
    assert row.is_restricted is True
    assert row.enrichment_status == "enriched"


@pytest.mark.asyncio
async def test_scanner_discovery_unique_constraint(db_session: AsyncSession):
    d1 = ScannerDiscovery(
        scanner_tag="ao3:Tag",
        source_site="ao3",
        source_id="111",
        source_url="https://archiveofourown.org/works/111",
    )
    db_session.add(d1)
    await db_session.flush()

    d2 = ScannerDiscovery(
        scanner_tag="ao3:Tag",
        source_site="ao3",
        source_id="111",
        source_url="https://archiveofourown.org/works/111",
    )
    db_session.add(d2)

    with pytest.raises(IntegrityError):
        await db_session.flush()


@pytest.mark.asyncio
async def test_scanner_sync_state_defaults(db_session: AsyncSession):
    state = ScannerSyncState(scanner_tag="ao3:Some Tag")
    db_session.add(state)
    await db_session.flush()

    result = await db_session.execute(
        select(ScannerSyncState).where(ScannerSyncState.id == state.id)
    )
    row = result.scalar_one()

    assert row.scanner_tag == "ao3:Some Tag"
    assert row.last_seen_work_count == 0
    assert row.last_checked is None


@pytest.mark.asyncio
async def test_scanner_sync_state_unique_tag(db_session: AsyncSession):
    s1 = ScannerSyncState(scanner_tag="ao3:Tag")
    db_session.add(s1)
    await db_session.flush()

    s2 = ScannerSyncState(scanner_tag="ao3:Tag")
    db_session.add(s2)

    with pytest.raises(IntegrityError):
        await db_session.flush()
