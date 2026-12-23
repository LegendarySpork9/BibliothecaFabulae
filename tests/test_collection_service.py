import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.author import Author, fic_authors
from backend.models.collection import Collection, fic_collections
from backend.models.fic import Fic
from backend.services.collection_service import (
    add_fic_to_collection,
    create_collection,
    delete_collection,
    get_collection,
    get_collection_fics,
    get_or_create_source_collection,
    list_collections,
    remove_fic_from_collection,
    update_collection,
)


async def _make_fic(
    db: AsyncSession,
    source_id: str = "100",
    title: str = "Test Story",
    word_count: int = 5000,
) -> Fic:
    fic = Fic(
        source_site="ao3",
        source_id=source_id,
        source_url=f"https://archiveofourown.org/works/{source_id}",
        title=title,
        word_count=word_count,
        chapter_count=1,
        is_complete=True,
        import_method="manual_url",
    )
    db.add(fic)
    await db.flush()
    return fic


async def _make_fic_with_author(
    db: AsyncSession,
    source_id: str = "100",
    title: str = "Test Story",
    author_name: str = "AuthorA",
) -> Fic:
    fic = await _make_fic(db, source_id=source_id, title=title)
    author = Author(name=author_name, source_site="ao3")
    db.add(author)
    await db.flush()
    await db.execute(
        fic_authors.insert().values(fic_id=fic.id, author_id=author.id)
    )
    await db.flush()
    return fic


async def _make_collection(
    db: AsyncSession,
    name: str = "My Collection",
    description: str | None = None,
    collection_type: str = "user",
) -> Collection:
    col = Collection(
        name=name,
        description=description,
        collection_type=collection_type,
    )
    db.add(col)
    await db.flush()
    return col


@pytest.mark.asyncio
async def test_get_collection_returns_dict(db_session: AsyncSession):
    col = await _make_collection(db_session, name="Detail Col", description="A desc")
    result = await get_collection(db_session, col.id)

    assert result["id"] == col.id
    assert result["name"] == "Detail Col"
    assert result["description"] == "A desc"
    assert result["fic_count"] == 0
    assert result["collection_type"] == "user"


@pytest.mark.asyncio
async def test_get_collection_not_found(db_session: AsyncSession):
    with pytest.raises(ValueError, match="Collection not found"):
        await get_collection(db_session, 9999)


@pytest.mark.asyncio
async def test_get_collection_with_fics_stats(db_session: AsyncSession):
    col = await _make_collection(db_session, name="Stats Col", collection_type="user")
    fic1 = await _make_fic(db_session, source_id="201", title="Fic A", word_count=3000)
    fic2 = await _make_fic(db_session, source_id="202", title="Fic B", word_count=7000)
    await db_session.execute(
        fic_collections.insert().values(fic_id=fic1.id, collection_id=col.id, position=1)
    )
    await db_session.execute(
        fic_collections.insert().values(fic_id=fic2.id, collection_id=col.id, position=2)
    )
    await db_session.flush()

    result = await get_collection(db_session, col.id)

    assert result["fic_count"] == 2
    assert result["metadata"]["word_count"] == 10000
    assert result["metadata"]["work_count"] == 2


@pytest.mark.asyncio
async def test_get_collection_user_type_metadata(db_session: AsyncSession):
    col = await _make_collection(db_session, name="User Meta", collection_type="user")

    result = await get_collection(db_session, col.id)

    assert result["metadata"] is None or result["metadata"].get("word_count") == 0


@pytest.mark.asyncio
async def test_get_collection_source_type_no_user_metadata(db_session: AsyncSession):
    col = Collection(
        name="Source Col",
        collection_type="source",
        source_site="ao3",
        source_id="s1",
    )
    db_session.add(col)
    await db_session.flush()

    fic = await _make_fic(db_session, source_id="301", word_count=1000)
    await db_session.execute(
        fic_collections.insert().values(fic_id=fic.id, collection_id=col.id, position=1)
    )
    await db_session.flush()

    result = await get_collection(db_session, col.id)

    assert result["fic_count"] == 1
    if result["metadata"] is not None:
        assert "word_count" not in result["metadata"]


@pytest.mark.asyncio
async def test_list_collections_all(db_session: AsyncSession):
    await _make_collection(db_session, name="Col X")
    await _make_collection(db_session, name="Col Y")

    result = await list_collections(db_session)

    names = [c["name"] for c in result]
    assert "Col X" in names
    assert "Col Y" in names


@pytest.mark.asyncio
async def test_list_collections_by_type(db_session: AsyncSession):
    await _make_collection(db_session, name="User Col", collection_type="user")
    col_src = Collection(
        name="Source Col", collection_type="source", source_site="ao3", source_id="s2"
    )
    db_session.add(col_src)
    await db_session.flush()

    user_only = await list_collections(db_session, collection_type="user")
    source_only = await list_collections(db_session, collection_type="source")

    user_names = [c["name"] for c in user_only]
    source_names = [c["name"] for c in source_only]
    assert "User Col" in user_names
    assert "Source Col" not in user_names
    assert "Source Col" in source_names
    assert "User Col" not in source_names


@pytest.mark.asyncio
async def test_list_collections_includes_fic_count(db_session: AsyncSession):
    col = await _make_collection(db_session, name="Count Col")
    fic = await _make_fic(db_session, source_id="401")
    await db_session.execute(
        fic_collections.insert().values(fic_id=fic.id, collection_id=col.id, position=1)
    )
    await db_session.flush()

    result = await list_collections(db_session)

    matched = [c for c in result if c["name"] == "Count Col"]
    assert len(matched) == 1
    assert matched[0]["fic_count"] == 1


@pytest.mark.asyncio
async def test_list_collections_favourite_field(db_session: AsyncSession):
    col = await _make_collection(db_session, name="Fav Col")
    col.is_favourite = True
    await db_session.flush()

    result = await list_collections(db_session)

    matched = [c for c in result if c["name"] == "Fav Col"]
    assert matched[0]["is_favourite"] is True


@pytest.mark.asyncio
async def test_create_collection_returns_dict(db_session: AsyncSession):
    result = await create_collection(db_session, "New Col", "A description")

    assert result["name"] == "New Col"
    assert result["description"] == "A description"
    assert result["collection_type"] == "user"
    assert result["fic_count"] == 0
    assert result["id"] is not None


@pytest.mark.asyncio
async def test_create_collection_no_description(db_session: AsyncSession):
    result = await create_collection(db_session, "No Desc")

    assert result["name"] == "No Desc"
    assert result["description"] is None


@pytest.mark.asyncio
async def test_update_collection_name_only(db_session: AsyncSession):
    col = await _make_collection(db_session, name="Old Name", description="Keep me")

    result = await update_collection(db_session, col.id, name="New Name")

    assert result["name"] == "New Name"
    assert result["description"] == "Keep me"


@pytest.mark.asyncio
async def test_update_collection_description_only(db_session: AsyncSession):
    col = await _make_collection(db_session, name="Keep Name", description="Old Desc")

    result = await update_collection(db_session, col.id, description="New Desc")

    assert result["name"] == "Keep Name"
    assert result["description"] == "New Desc"


@pytest.mark.asyncio
async def test_update_collection_both(db_session: AsyncSession):
    col = await _make_collection(db_session, name="A", description="B")

    result = await update_collection(db_session, col.id, name="C", description="D")

    assert result["name"] == "C"
    assert result["description"] == "D"


@pytest.mark.asyncio
async def test_update_collection_not_found(db_session: AsyncSession):
    with pytest.raises(ValueError, match="Collection not found"):
        await update_collection(db_session, 9999, name="Nope")


@pytest.mark.asyncio
async def test_delete_collection_success(db_session: AsyncSession):
    col = await _make_collection(db_session, name="Delete Me")

    result = await delete_collection(db_session, col.id)

    assert result == {"success": True}

    with pytest.raises(ValueError, match="Collection not found"):
        await get_collection(db_session, col.id)


@pytest.mark.asyncio
async def test_delete_collection_not_found(db_session: AsyncSession):
    with pytest.raises(ValueError, match="Collection not found"):
        await delete_collection(db_session, 9999)


@pytest.mark.asyncio
async def test_delete_collection_removes_junction_entries(db_session: AsyncSession):
    from sqlalchemy import func, select

    col = await _make_collection(db_session, name="Junction Del")
    fic = await _make_fic(db_session, source_id="501")
    await db_session.execute(
        fic_collections.insert().values(fic_id=fic.id, collection_id=col.id, position=1)
    )
    await db_session.flush()
    col_id = col.id

    await delete_collection(db_session, col_id)
    await db_session.flush()

    count_result = await db_session.execute(
        select(func.count()).select_from(fic_collections).where(
            fic_collections.c.collection_id == col_id
        )
    )
    assert count_result.scalar() == 0


@pytest.mark.asyncio
async def test_add_fic_to_collection_success(db_session: AsyncSession):
    col = await _make_collection(db_session, name="Add Fic Col")
    fic = await _make_fic(db_session, source_id="601")

    result = await add_fic_to_collection(db_session, col.id, fic.id)

    assert result["success"] is True
    assert "position" in result


@pytest.mark.asyncio
async def test_add_fic_to_collection_auto_position(db_session: AsyncSession):
    col = await _make_collection(db_session, name="Auto Pos Col")
    fic1 = await _make_fic(db_session, source_id="602")
    fic2 = await _make_fic(db_session, source_id="603")

    r1 = await add_fic_to_collection(db_session, col.id, fic1.id)
    r2 = await add_fic_to_collection(db_session, col.id, fic2.id)

    assert r1["position"] == 1
    assert r2["position"] == 2


@pytest.mark.asyncio
async def test_add_fic_to_collection_explicit_position(db_session: AsyncSession):
    col = await _make_collection(db_session, name="Explicit Pos Col")
    fic = await _make_fic(db_session, source_id="604")

    result = await add_fic_to_collection(db_session, col.id, fic.id, position=10)

    assert result["position"] == 10


@pytest.mark.asyncio
async def test_add_fic_to_collection_duplicate_is_noop(db_session: AsyncSession):
    col = await _make_collection(db_session, name="Dup Col")
    fic = await _make_fic(db_session, source_id="605")

    await add_fic_to_collection(db_session, col.id, fic.id)
    result = await add_fic_to_collection(db_session, col.id, fic.id)

    assert result == {"success": True}


@pytest.mark.asyncio
async def test_add_fic_to_collection_missing_collection(db_session: AsyncSession):
    fic = await _make_fic(db_session, source_id="606")

    with pytest.raises(ValueError, match="Collection not found"):
        await add_fic_to_collection(db_session, 9999, fic.id)


@pytest.mark.asyncio
async def test_add_fic_to_collection_missing_fic(db_session: AsyncSession):
    col = await _make_collection(db_session, name="Missing Fic Col")

    with pytest.raises(ValueError, match="Fic not found"):
        await add_fic_to_collection(db_session, col.id, 9999)


@pytest.mark.asyncio
async def test_remove_fic_from_collection_success(db_session: AsyncSession):
    col = await _make_collection(db_session, name="Remove Fic Col")
    fic = await _make_fic(db_session, source_id="701")
    await add_fic_to_collection(db_session, col.id, fic.id)

    result = await remove_fic_from_collection(db_session, col.id, fic.id)

    assert result == {"success": True}

    detail = await get_collection(db_session, col.id)
    assert detail["fic_count"] == 0


@pytest.mark.asyncio
async def test_remove_fic_not_in_collection_is_noop(db_session: AsyncSession):
    col = await _make_collection(db_session, name="Noop Remove Col")
    fic = await _make_fic(db_session, source_id="702")

    result = await remove_fic_from_collection(db_session, col.id, fic.id)

    assert result == {"success": True}


@pytest.mark.asyncio
async def test_get_collection_fics_default_sort(db_session: AsyncSession):
    col = await _make_collection(db_session, name="Fics Col")
    fic_b = await _make_fic_with_author(db_session, source_id="801", title="Beta Story", author_name="Bob")
    fic_a = await _make_fic_with_author(db_session, source_id="802", title="Alpha Story", author_name="Alice")
    await add_fic_to_collection(db_session, col.id, fic_b.id, position=1)
    await add_fic_to_collection(db_session, col.id, fic_a.id, position=2)

    result = await get_collection_fics(db_session, col.id)

    assert result["total"] == 2
    assert len(result["items"]) == 2
    assert result["items"][0]["title"] == "Beta Story"
    assert result["items"][0]["position"] == 1
    assert result["items"][1]["title"] == "Alpha Story"
    assert result["items"][1]["position"] == 2


@pytest.mark.asyncio
async def test_get_collection_fics_sort_by_title(db_session: AsyncSession):
    col = await _make_collection(db_session, name="Title Sort Col")
    fic_b = await _make_fic_with_author(db_session, source_id="811", title="Zebra")
    fic_a = await _make_fic_with_author(db_session, source_id="812", title="Apple")
    await add_fic_to_collection(db_session, col.id, fic_b.id, position=1)
    await add_fic_to_collection(db_session, col.id, fic_a.id, position=2)

    result = await get_collection_fics(db_session, col.id, sort="title")

    titles = [item["title"] for item in result["items"]]
    assert titles == ["Apple", "Zebra"]


@pytest.mark.asyncio
async def test_get_collection_fics_sort_fallback(db_session: AsyncSession):
    col = await _make_collection(db_session, name="Fallback Sort Col")
    fic = await _make_fic_with_author(db_session, source_id="813", title="Only Fic")
    await add_fic_to_collection(db_session, col.id, fic.id, position=1)

    result = await get_collection_fics(db_session, col.id, sort="unknown_sort")

    assert result["total"] == 1
    assert result["items"][0]["title"] == "Only Fic"


@pytest.mark.asyncio
async def test_get_collection_fics_pagination(db_session: AsyncSession):
    col = await _make_collection(db_session, name="Paginate Col")
    for i in range(5):
        fic = await _make_fic_with_author(
            db_session, source_id=f"82{i}", title=f"Fic {i}", author_name=f"Auth{i}"
        )
        await add_fic_to_collection(db_session, col.id, fic.id, position=i + 1)

    page1 = await get_collection_fics(db_session, col.id, limit=2, offset=0)
    page2 = await get_collection_fics(db_session, col.id, limit=2, offset=2)
    page3 = await get_collection_fics(db_session, col.id, limit=2, offset=4)

    assert page1["total"] == 5
    assert len(page1["items"]) == 2
    assert len(page2["items"]) == 2
    assert len(page3["items"]) == 1


@pytest.mark.asyncio
async def test_get_collection_fics_empty(db_session: AsyncSession):
    col = await _make_collection(db_session, name="Empty Fics Col")

    result = await get_collection_fics(db_session, col.id)

    assert result["total"] == 0
    assert result["items"] == []


@pytest.mark.asyncio
async def test_get_collection_fics_not_found(db_session: AsyncSession):
    with pytest.raises(ValueError, match="Collection not found"):
        await get_collection_fics(db_session, 9999)


@pytest.mark.asyncio
async def test_get_collection_fics_includes_authors(db_session: AsyncSession):
    col = await _make_collection(db_session, name="Author Col")
    fic = await _make_fic_with_author(db_session, source_id="830", title="Authored", author_name="TestAuth")
    await add_fic_to_collection(db_session, col.id, fic.id, position=1)

    result = await get_collection_fics(db_session, col.id)

    assert len(result["items"]) == 1
    assert len(result["items"][0]["authors"]) == 1
    assert result["items"][0]["authors"][0]["name"] == "TestAuth"


@pytest.mark.asyncio
async def test_get_collection_fics_item_fields(db_session: AsyncSession):
    col = await _make_collection(db_session, name="Fields Col")
    fic = await _make_fic(db_session, source_id="840", title="Field Fic", word_count=2500)
    fic.rating = "T"
    fic.chapter_count = 3
    fic.is_complete = False
    fic.is_favourite = True
    await db_session.flush()
    await add_fic_to_collection(db_session, col.id, fic.id, position=5)

    result = await get_collection_fics(db_session, col.id)
    item = result["items"][0]

    assert item["id"] == fic.id
    assert item["source_site"] == "ao3"
    assert item["source_id"] == "840"
    assert item["title"] == "Field Fic"
    assert item["rating"] == "T"
    assert item["word_count"] == 2500
    assert item["chapter_count"] == 3
    assert item["is_complete"] is False
    assert item["is_favourite"] is True
    assert item["import_method"] == "manual_url"
    assert item["position"] == 5


@pytest.mark.asyncio
async def test_get_or_create_source_collection_creates(db_session: AsyncSession):
    col = await get_or_create_source_collection(
        db_session, "ao3", "series_1", "My Series", description="Desc", source_url="https://ao3.org/series/1"
    )

    assert col.id is not None
    assert col.name == "My Series"
    assert col.description == "Desc"
    assert col.collection_type == "source"
    assert col.source_site == "ao3"
    assert col.source_id == "series_1"
    assert col.source_url == "https://ao3.org/series/1"


@pytest.mark.asyncio
async def test_get_or_create_source_collection_idempotent(db_session: AsyncSession):
    col1 = await get_or_create_source_collection(
        db_session, "ao3", "series_2", "Series A"
    )
    col2 = await get_or_create_source_collection(
        db_session, "ao3", "series_2", "Series A"
    )

    assert col1.id == col2.id


@pytest.mark.asyncio
async def test_get_or_create_source_collection_updates_name(db_session: AsyncSession):
    col1 = await get_or_create_source_collection(
        db_session, "ao3", "series_3", "Old Name"
    )
    col2 = await get_or_create_source_collection(
        db_session, "ao3", "series_3", "New Name"
    )

    assert col1.id == col2.id
    assert col2.name == "New Name"


@pytest.mark.asyncio
async def test_get_or_create_source_collection_updates_description(db_session: AsyncSession):
    col1 = await get_or_create_source_collection(
        db_session, "ao3", "series_4", "Name", description="Old Desc"
    )
    col2 = await get_or_create_source_collection(
        db_session, "ao3", "series_4", "Name", description="New Desc"
    )

    assert col2.description == "New Desc"


@pytest.mark.asyncio
async def test_get_or_create_source_collection_updates_url(db_session: AsyncSession):
    col1 = await get_or_create_source_collection(
        db_session, "ao3", "series_5", "Name", source_url="https://old.url"
    )
    col2 = await get_or_create_source_collection(
        db_session, "ao3", "series_5", "Name", source_url="https://new.url"
    )

    assert col2.source_url == "https://new.url"


@pytest.mark.asyncio
async def test_get_or_create_source_different_sites(db_session: AsyncSession):
    col_ao3 = await get_or_create_source_collection(
        db_session, "ao3", "shared_id", "AO3 Series"
    )
    col_ffn = await get_or_create_source_collection(
        db_session, "ffn", "shared_id", "FFN Series"
    )

    assert col_ao3.id != col_ffn.id


@pytest.mark.asyncio
async def test_list_collections_cover_image_url(db_session: AsyncSession):
    col = await _make_collection(db_session, name="Cover Col")
    col.cover_image_path = "/some/path/cover.jpg"
    await db_session.flush()

    result = await list_collections(db_session)

    matched = [c for c in result if c["name"] == "Cover Col"]
    assert matched[0]["cover_image_url"] == f"/api/collections/{col.id}/cover"


@pytest.mark.asyncio
async def test_list_collections_no_cover(db_session: AsyncSession):
    await _make_collection(db_session, name="No Cover Col")

    result = await list_collections(db_session)

    matched = [c for c in result if c["name"] == "No Cover Col"]
    assert matched[0]["cover_image_url"] is None


@pytest.mark.asyncio
async def test_list_collections_metadata_json(db_session: AsyncSession):
    import json

    col = await _make_collection(db_session, name="Meta Col")
    col.metadata_json = json.dumps({"key": "value"})
    await db_session.flush()

    result = await list_collections(db_session)

    matched = [c for c in result if c["name"] == "Meta Col"]
    assert matched[0]["metadata"] == {"key": "value"}


@pytest.mark.asyncio
async def test_create_collection_default_favourite(db_session: AsyncSession):
    result = await create_collection(db_session, "Fav Test")

    assert result["is_favourite"] is False


# --- Smart collection tests ---


@pytest.mark.asyncio
async def test_create_smart_collection(db_session: AsyncSession):
    import json

    rule = json.dumps({"is_complete": "true", "rating": "Explicit"})
    result = await create_collection(
        db_session, "Smart Test", "Auto fics", collection_type="smart", filter_rule=rule
    )

    assert result["collection_type"] == "smart"
    assert result["filter_rule"] is not None
    assert result["name"] == "Smart Test"
    assert result["description"] == "Auto fics"


@pytest.mark.asyncio
async def test_smart_collection_dynamic_fic_count(db_session: AsyncSession):
    import json

    fic1 = await _make_fic(db_session, source_id="s1", title="Complete Fic", word_count=10000)
    fic1.is_complete = True
    fic1.rating = "Explicit"
    await db_session.flush()

    fic2 = await _make_fic(db_session, source_id="s2", title="Incomplete Fic", word_count=5000)
    fic2.is_complete = False
    fic2.rating = "Explicit"
    await db_session.flush()

    rule = json.dumps({"is_complete": "true", "rating": "Explicit"})
    col = await create_collection(db_session, "Smart Count", collection_type="smart", filter_rule=rule)

    assert col["fic_count"] == 1

    detail = await get_collection(db_session, col["id"])
    assert detail["fic_count"] == 1


@pytest.mark.asyncio
async def test_smart_collection_get_fics(db_session: AsyncSession):
    import json

    fic1 = await _make_fic_with_author(db_session, source_id="sf1", title="Match A")
    fic_obj = await db_session.get(Fic, fic1.id)
    fic_obj.is_complete = True
    await db_session.flush()

    fic2 = await _make_fic_with_author(db_session, source_id="sf2", title="No Match")
    fic_obj2 = await db_session.get(Fic, fic2.id)
    fic_obj2.is_complete = False
    await db_session.flush()

    rule = json.dumps({"is_complete": "true"})
    col_result = await create_collection(db_session, "Smart Fics", collection_type="smart", filter_rule=rule)

    fics = await get_collection_fics(db_session, col_result["id"])

    assert fics["total"] == 1
    assert fics["items"][0]["title"] == "Match A"


@pytest.mark.asyncio
async def test_smart_collection_add_fic_blocked(db_session: AsyncSession):
    import json

    rule = json.dumps({"is_complete": "true"})
    col_result = await create_collection(db_session, "Guard Add", collection_type="smart", filter_rule=rule)
    fic = await _make_fic(db_session, source_id="g1")

    with pytest.raises(ValueError, match="Cannot manually add fics to a smart collection"):
        await add_fic_to_collection(db_session, col_result["id"], fic.id)


@pytest.mark.asyncio
async def test_smart_collection_remove_fic_blocked(db_session: AsyncSession):
    import json

    rule = json.dumps({"is_complete": "true"})
    col_result = await create_collection(db_session, "Guard Remove", collection_type="smart", filter_rule=rule)
    fic = await _make_fic(db_session, source_id="g2")

    with pytest.raises(ValueError, match="Cannot manually remove fics from a smart collection"):
        await remove_fic_from_collection(db_session, col_result["id"], fic.id)


@pytest.mark.asyncio
async def test_smart_collection_update_filter_rule(db_session: AsyncSession):
    import json

    rule = json.dumps({"is_complete": "true"})
    col_result = await create_collection(db_session, "Update Rule", collection_type="smart", filter_rule=rule)

    new_rule = json.dumps({"is_complete": "false"})
    updated = await update_collection(db_session, col_result["id"], filter_rule=new_rule)

    assert updated["filter_rule"] == new_rule


@pytest.mark.asyncio
async def test_smart_collection_update_rule_ignored_for_user(db_session: AsyncSession):
    import json

    col_result = await create_collection(db_session, "User Col Rule")

    updated = await update_collection(
        db_session, col_result["id"], filter_rule=json.dumps({"is_complete": "true"})
    )

    assert updated["filter_rule"] is None


@pytest.mark.asyncio
async def test_list_collections_includes_smart(db_session: AsyncSession):
    import json

    await _make_collection(db_session, name="Regular")
    rule = json.dumps({"is_complete": "true"})
    smart_col = Collection(name="Smart One", collection_type="smart", filter_rule=rule)
    db_session.add(smart_col)
    await db_session.flush()

    result = await list_collections(db_session)

    types = {c["name"]: c["collection_type"] for c in result}
    assert types["Regular"] == "user"
    assert types["Smart One"] == "smart"


@pytest.mark.asyncio
async def test_list_smart_collections_by_type(db_session: AsyncSession):
    import json

    await _make_collection(db_session, name="Regular2")
    rule = json.dumps({"is_complete": "true"})
    smart_col = Collection(name="Smart Two", collection_type="smart", filter_rule=rule)
    db_session.add(smart_col)
    await db_session.flush()

    smart_only = await list_collections(db_session, collection_type="smart")

    names = [c["name"] for c in smart_only]
    assert "Smart Two" in names
    assert "Regular2" not in names


@pytest.mark.asyncio
async def test_smart_collection_get_fics_pagination(db_session: AsyncSession):
    import json

    for i in range(5):
        fic = await _make_fic(db_session, source_id=f"pg{i}", title=f"Paginate {i}")
        fic_obj = await db_session.get(Fic, fic.id)
        fic_obj.is_complete = True
        await db_session.flush()

    rule = json.dumps({"is_complete": "true"})
    col_result = await create_collection(db_session, "Smart Page", collection_type="smart", filter_rule=rule)

    page1 = await get_collection_fics(db_session, col_result["id"], limit=2, offset=0)
    page2 = await get_collection_fics(db_session, col_result["id"], limit=2, offset=2)

    assert page1["total"] == 5
    assert len(page1["items"]) == 2
    assert len(page2["items"]) == 2


@pytest.mark.asyncio
async def test_smart_collection_delete(db_session: AsyncSession):
    import json

    rule = json.dumps({"is_complete": "true"})
    col_result = await create_collection(db_session, "Delete Smart", collection_type="smart", filter_rule=rule)

    result = await delete_collection(db_session, col_result["id"])

    assert result == {"success": True}

    with pytest.raises(ValueError, match="Collection not found"):
        await get_collection(db_session, col_result["id"])
