import json
import os
import tempfile

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.settings import Settings
from backend.services.scanner_config_service import (
    add_tracked_tag,
    generate_config_snippet,
    get_scannable_sites,
    get_scanner_config,
    get_tracked_tags,
    remove_tracked_tag,
    resolve_scanner_db_path,
    update_tracked_tag,
)


async def _setup_settings(db: AsyncSession, config_path: str, storage_path: str = "/app/data") -> None:
    settings = Settings(id=1, storage_path=storage_path, setup_complete=True, scanner_config_path=config_path)
    db.add(settings)
    await db.flush()


def _write_config(path: str, data: dict) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f)


@pytest.mark.asyncio
async def test_get_scannable_sites():
    sites = get_scannable_sites()
    assert len(sites) == 7
    keys = [s["key"] for s in sites]
    assert "ao3" in keys
    assert "ffnet" in keys

    tier1 = [s for s in sites if s["tier"] == 1]
    tier2 = [s for s in sites if s["tier"] == 2]
    assert len(tier1) == 5
    assert len(tier2) == 2


@pytest.mark.asyncio
async def test_get_scanner_config_no_path(db_session: AsyncSession):
    settings = Settings(id=1, storage_path="/data", setup_complete=True)
    db_session.add(settings)
    await db_session.flush()

    result = await get_scanner_config(db_session)
    assert result["config_path"] is None
    assert result["config_exists"] is False


@pytest.mark.asyncio
async def test_get_scanner_config_file_exists(db_session: AsyncSession):
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
        json.dump({"storage": {"mode": "sqlite", "sqlite_path": "/db/bf.db"}}, f)
        config_path = f.name

    try:
        await _setup_settings(db_session, config_path)
        result = await get_scanner_config(db_session)

        assert result["config_exists"] is True
        assert result["storage_mode"] == "sqlite"
        assert result["sqlite_path"] == "/db/bf.db"
    finally:
        os.unlink(config_path)


@pytest.mark.asyncio
async def test_get_scanner_config_file_missing(db_session: AsyncSession):
    await _setup_settings(db_session, "/nonexistent/config.json")
    result = await get_scanner_config(db_session)

    assert result["config_path"] == "/nonexistent/config.json"
    assert result["config_exists"] is False


@pytest.mark.asyncio
async def test_get_tracked_tags(db_session: AsyncSession):
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
        json.dump({
            "ao3": {"username": "u", "password": "p"},
            "relationships": [
                {"site": "ao3", "tag": "A/B", "track_from": "2026-01-01T00:00:00Z"},
                {"site": "wattpad", "tag": "drarry", "track_from": "2026-06-01T00:00:00Z", "display_name": "Drarry"},
            ],
            "smtp": {"host": "h", "port": 587, "username": "u", "password": "p"},
            "email": {"from_address": "a", "to_address": "b"},
        }, f)
        config_path = f.name

    try:
        await _setup_settings(db_session, config_path)
        tags = await get_tracked_tags(db_session)

        assert len(tags) == 2
        assert tags[0]["site"] == "ao3"
        assert tags[0]["tag"] == "A/B"
        assert tags[0]["index"] == 0
        assert tags[1]["display_name"] == "Drarry"
    finally:
        os.unlink(config_path)


@pytest.mark.asyncio
async def test_add_tracked_tag(db_session: AsyncSession):
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
        json.dump({
            "ao3": {"username": "u", "password": "p"},
            "relationships": [],
            "smtp": {"host": "h", "port": 587, "username": "u", "password": "p"},
            "email": {"from_address": "a", "to_address": "b"},
        }, f)
        config_path = f.name

    try:
        await _setup_settings(db_session, config_path)
        result = await add_tracked_tag(db_session, "ao3", "X/Y", "2026-12-01T00:00:00Z")

        assert result["site"] == "ao3"
        assert result["tag"] == "X/Y"
        assert result["index"] == 0

        with open(config_path, "r") as f:
            data = json.load(f)
        assert len(data["relationships"]) == 1
        assert data["relationships"][0]["tag"] == "X/Y"
    finally:
        os.unlink(config_path)


@pytest.mark.asyncio
async def test_update_tracked_tag(db_session: AsyncSession):
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
        json.dump({
            "ao3": {"username": "u", "password": "p"},
            "relationships": [
                {"site": "ao3", "tag": "A/B", "track_from": "2026-01-01T00:00:00Z"},
            ],
            "smtp": {"host": "h", "port": 587, "username": "u", "password": "p"},
            "email": {"from_address": "a", "to_address": "b"},
        }, f)
        config_path = f.name

    try:
        await _setup_settings(db_session, config_path)
        result = await update_tracked_tag(db_session, 0, track_from="2025-01-01T00:00:00Z")

        assert result["track_from"] == "2025-01-01T00:00:00Z"
    finally:
        os.unlink(config_path)


@pytest.mark.asyncio
async def test_remove_tracked_tag(db_session: AsyncSession):
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
        json.dump({
            "ao3": {"username": "u", "password": "p"},
            "relationships": [
                {"site": "ao3", "tag": "A/B", "track_from": "2026-01-01T00:00:00Z"},
                {"site": "wattpad", "tag": "drarry", "track_from": "2026-06-01T00:00:00Z"},
            ],
            "smtp": {"host": "h", "port": 587, "username": "u", "password": "p"},
            "email": {"from_address": "a", "to_address": "b"},
        }, f)
        config_path = f.name

    try:
        await _setup_settings(db_session, config_path)
        await remove_tracked_tag(db_session, 0)

        with open(config_path, "r") as f:
            data = json.load(f)
        assert len(data["relationships"]) == 1
        assert data["relationships"][0]["tag"] == "drarry"
    finally:
        os.unlink(config_path)


@pytest.mark.asyncio
async def test_remove_invalid_index(db_session: AsyncSession):
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
        json.dump({
            "ao3": {"username": "u", "password": "p"},
            "relationships": [],
            "smtp": {"host": "h", "port": 587, "username": "u", "password": "p"},
            "email": {"from_address": "a", "to_address": "b"},
        }, f)
        config_path = f.name

    try:
        await _setup_settings(db_session, config_path)

        with pytest.raises(ValueError, match="Invalid tag index"):
            await remove_tracked_tag(db_session, 0)
    finally:
        os.unlink(config_path)


@pytest.mark.asyncio
async def test_generate_config_snippet(db_session: AsyncSession):
    settings = Settings(
        id=1,
        storage_path="/app/storage",
        scanner_config_path="/app/scanner-config/config.json",
        setup_complete=True,
    )
    db_session.add(settings)
    await db_session.flush()

    result = await generate_config_snippet(db_session)
    assert result["snippet"]["storage"]["mode"] == "sqlite"
    assert "Data.db" in result["db_path"]
    assert result["db_path"].replace("\\", "/") == "/app/scanner-config/Data.db"
    assert "sqlite" in result["snippet_json"]


def test_resolve_db_path_direct_access():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "Data.db")
        config_path = os.path.join(tmpdir, "config.json")

        with open(db_path, "w") as f:
            f.write("")

        config = {"storage": {"mode": "sqlite", "sqlite_path": db_path}}
        resolved, status = resolve_scanner_db_path(config_path, config)

        assert resolved == db_path
        assert status == "ok"


def test_resolve_db_path_remapped_filename():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "Data.db")
        config_path = os.path.join(tmpdir, "config.json")

        with open(db_path, "w") as f:
            f.write("")

        config = {"storage": {"mode": "sqlite", "sqlite_path": "C:\\Some\\Other\\Path\\Data.db"}}
        resolved, status = resolve_scanner_db_path(config_path, config)

        assert resolved is not None
        assert resolved.replace("\\", "/").endswith("/Data.db")
        assert status == "ok"


def test_resolve_db_path_fallback():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "Data.db")
        config_path = os.path.join(tmpdir, "config.json")

        with open(db_path, "w") as f:
            f.write("")

        config = {"storage": {"mode": "sqlite", "sqlite_path": ""}}
        resolved, status = resolve_scanner_db_path(config_path, config)

        assert resolved is not None
        assert resolved.replace("\\", "/").endswith("/Data.db")
        assert status == "ok"


def test_resolve_db_path_nothing_accessible():
    with tempfile.TemporaryDirectory() as tmpdir:
        config_path = os.path.join(tmpdir, "config.json")

        config = {"storage": {"mode": "sqlite", "sqlite_path": "/nonexistent/Data.db"}}
        resolved, status = resolve_scanner_db_path(config_path, config)

        assert resolved is None
        assert "not accessible" in status


def test_resolve_db_path_not_sqlite():
    config_path = "/app/scanner/config.json"
    config = {"storage": {"mode": "json"}}
    resolved, status = resolve_scanner_db_path(config_path, config)

    assert resolved is None
    assert "not 'sqlite'" in status
