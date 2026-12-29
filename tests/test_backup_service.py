# Load libraries
import os
import shutil

import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from unittest.mock import patch

from backend.models.settings import Settings
from backend.services.backup_service import (
    _parse_backup_timestamp,
    _prune_old_backups,
    create_backup,
    delete_backup,
    list_backups,
)


async def _setup_settings(db: AsyncSession, backup_location: str, storage_path: str = "/tmp/storage") -> None:
    settings = Settings(
        id=1, storage_path=storage_path, setup_complete=True,
        backup_location=backup_location, backup_retain_count=3,
    )
    db.add(settings)
    await db.flush()


@pytest.mark.asyncio
async def test_create_backup_success(db_session: AsyncSession, tmp_path):
    backup_dir = str(tmp_path / "backups")
    storage_dir = str(tmp_path / "storage")
    os.makedirs(storage_dir)

    with open(os.path.join(storage_dir, "test.txt"), "w") as f:
        f.write("test data")

    await _setup_settings(db_session, backup_dir, storage_dir)

    with patch("backend.services.backup_service._get_db_path", return_value=":memory:"):
        result = await create_backup(db_session)

    assert result["name"].startswith("backup_")
    assert result["size_bytes"] > 0
    assert os.path.isdir(result["path"])
    assert os.path.isfile(os.path.join(result["path"], "database.db"))


@pytest.mark.asyncio
async def test_create_backup_no_backup_location(db_session: AsyncSession):
    settings = Settings(id=1, storage_path="/tmp/storage", setup_complete=True)
    db_session.add(settings)
    await db_session.flush()

    with pytest.raises(ValueError, match="Backup location not configured"):
        await create_backup(db_session)


@pytest.mark.asyncio
async def test_create_backup_no_storage_path(db_session: AsyncSession, tmp_path):
    settings = Settings(id=1, storage_path="", setup_complete=True, backup_location=str(tmp_path))
    db_session.add(settings)
    await db_session.flush()

    with pytest.raises(ValueError, match="Storage path not configured"):
        await create_backup(db_session)


@pytest.mark.asyncio
async def test_list_backups_no_location(db_session: AsyncSession):
    settings = Settings(id=1, storage_path="/tmp/storage", setup_complete=True)
    db_session.add(settings)
    await db_session.flush()

    result = await list_backups(db_session)
    assert result == []


@pytest.mark.asyncio
async def test_list_backups_returns_sorted(db_session: AsyncSession, tmp_path):
    backup_dir = str(tmp_path / "backups")
    os.makedirs(backup_dir)

    names = ["backup_2026-01-01_120000", "backup_2026-01-03_120000", "backup_2026-01-02_120000"]

    for name in names:
        d = os.path.join(backup_dir, name)
        os.makedirs(d)
        with open(os.path.join(d, "database.db"), "w") as f:
            f.write("x")

    await _setup_settings(db_session, backup_dir)

    result = await list_backups(db_session)
    assert len(result) == 3
    assert result[0]["name"] == "backup_2026-01-03_120000"
    assert result[1]["name"] == "backup_2026-01-02_120000"
    assert result[2]["name"] == "backup_2026-01-01_120000"


@pytest.mark.asyncio
async def test_list_backups_ignores_non_matching_dirs(db_session: AsyncSession, tmp_path):
    backup_dir = str(tmp_path / "backups")
    os.makedirs(backup_dir)
    os.makedirs(os.path.join(backup_dir, "backup_2026-01-01_120000"))
    os.makedirs(os.path.join(backup_dir, "not_a_backup"))

    await _setup_settings(db_session, backup_dir)

    result = await list_backups(db_session)
    assert len(result) == 1


@pytest.mark.asyncio
async def test_delete_backup_success(db_session: AsyncSession, tmp_path):
    backup_dir = str(tmp_path / "backups")
    target = os.path.join(backup_dir, "backup_2026-01-01_120000")
    os.makedirs(target)
    with open(os.path.join(target, "database.db"), "w") as f:
        f.write("x")

    await _setup_settings(db_session, backup_dir)

    result = await delete_backup(db_session, "backup_2026-01-01_120000")
    assert result["deleted"] == "backup_2026-01-01_120000"
    assert not os.path.exists(target)


@pytest.mark.asyncio
async def test_delete_backup_path_traversal(db_session: AsyncSession, tmp_path):
    await _setup_settings(db_session, str(tmp_path))

    with pytest.raises(ValueError, match="Invalid backup name"):
        await delete_backup(db_session, "../something")


@pytest.mark.asyncio
async def test_delete_backup_invalid_name(db_session: AsyncSession, tmp_path):
    await _setup_settings(db_session, str(tmp_path))

    with pytest.raises(ValueError, match="Invalid backup name"):
        await delete_backup(db_session, "not_valid")


@pytest.mark.asyncio
async def test_delete_backup_not_found(db_session: AsyncSession, tmp_path):
    await _setup_settings(db_session, str(tmp_path))

    with pytest.raises(ValueError, match="Backup not found"):
        await delete_backup(db_session, "backup_2099-01-01_120000")


def test_prune_old_backups(tmp_path):
    backup_dir = str(tmp_path)
    names = [
        "backup_2026-01-01_120000",
        "backup_2026-01-02_120000",
        "backup_2026-01-03_120000",
        "backup_2026-01-04_120000",
        "backup_2026-01-05_120000",
    ]

    for name in names:
        os.makedirs(os.path.join(backup_dir, name))

    _prune_old_backups(backup_dir, 2)

    remaining = sorted(os.listdir(backup_dir))
    assert len(remaining) == 2
    assert remaining == ["backup_2026-01-04_120000", "backup_2026-01-05_120000"]


def test_prune_does_nothing_when_under_limit(tmp_path):
    backup_dir = str(tmp_path)
    os.makedirs(os.path.join(backup_dir, "backup_2026-01-01_120000"))

    _prune_old_backups(backup_dir, 5)

    assert len(os.listdir(backup_dir)) == 1


def test_parse_backup_timestamp():
    assert _parse_backup_timestamp("backup_2026-01-15_093045") == "2026-01-15T09:30:45"
    assert _parse_backup_timestamp("not_a_backup") is None
