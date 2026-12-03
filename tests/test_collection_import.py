# Load libraries
import os
import tempfile

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.downloader.fanficfare_wrapper import DownloadResult
from backend.models.collection import Collection, fic_collections
from backend.models.settings import Settings as SettingsModel
from backend.services.collection_service import (
    add_fic_to_collection,
    get_or_create_source_collection,
)
from backend.services.fic_service import store_downloaded_fic


@pytest.mark.asyncio
async def test_get_or_create_source_collection_creates(db_session: AsyncSession):
    col = await get_or_create_source_collection(
        db_session, "ao3", "series_100", "My AO3 Series",
        description="A great series",
        source_url="https://archiveofourown.org/series/100",
    )
    await db_session.flush()

    assert col.id is not None
    assert col.name == "My AO3 Series"
    assert col.collection_type == "source"
    assert col.source_site == "ao3"
    assert col.source_id == "series_100"


@pytest.mark.asyncio
async def test_get_or_create_source_collection_idempotent(db_session: AsyncSession):
    col1 = await get_or_create_source_collection(
        db_session, "ao3", "series_200", "Series V1",
    )
    col2 = await get_or_create_source_collection(
        db_session, "ao3", "series_200", "Series V2",
    )

    assert col1.id == col2.id
    assert col2.name == "Series V2"


@pytest.mark.asyncio
async def test_get_or_create_updates_url(db_session: AsyncSession):
    col1 = await get_or_create_source_collection(
        db_session, "ao3", "series_300", "My Series",
    )

    assert col1.source_url is None

    col2 = await get_or_create_source_collection(
        db_session, "ao3", "series_300", "My Series",
        source_url="https://archiveofourown.org/series/300",
    )

    assert col2.source_url == "https://archiveofourown.org/series/300"


@pytest.mark.asyncio
async def test_import_links_fic_to_source_collection(db_session: AsyncSession):
    app_settings = SettingsModel(id=1, storage_path=tempfile.mkdtemp(), setup_complete=True)
    db_session.add(app_settings)
    await db_session.flush()

    col = await get_or_create_source_collection(
        db_session, "ao3", "series_400", "Test Series",
    )

    epub_path = os.path.join(app_settings.storage_path, "test.epub")
    with open(epub_path, "w") as f:
        f.write("fake")

    result = DownloadResult(
        epub_path=epub_path,
        metadata={"title": "Story One", "creators": ["Author"], "subjects": []},
        chapters=[
            {"chapter_number": 1, "title": "Ch1", "html_content": "<p>Test</p>", "word_count": 50},
        ],
    )
    fic = await store_downloaded_fic(
        db_session, result, "ao3", "work_500",
        "https://archiveofourown.org/works/500", "manual_url",
    )

    await add_fic_to_collection(db_session, col.id, fic.id, position=1)
    await db_session.flush()

    link = await db_session.execute(
        select(fic_collections).where(
            fic_collections.c.fic_id == fic.id,
            fic_collections.c.collection_id == col.id,
        )
    )
    row = link.first()

    assert row is not None
    assert row.position == 1


@pytest.mark.asyncio
async def test_different_sites_separate_collections(db_session: AsyncSession):
    col_ao3 = await get_or_create_source_collection(
        db_session, "ao3", "series_1", "Same Name",
    )
    col_ffnet = await get_or_create_source_collection(
        db_session, "ffnet", "series_1", "Same Name",
    )

    assert col_ao3.id != col_ffnet.id
    assert col_ao3.source_site == "ao3"
    assert col_ffnet.source_site == "ffnet"
