# Load libraries
import logging
import os
import re
import shutil
import sqlite3
import tarfile

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import settings as app_settings
from backend.core.utils import utcnow
from backend.models.settings import Settings

logger = logging.getLogger(__name__)

_BACKUP_PATTERN = re.compile(r"^backup_\d{4}-\d{2}-\d{2}_\d{6}$")


def _get_db_path() -> str:
    return app_settings.DATABASE_URL.replace("sqlite+aiosqlite:///", "")


def _backup_database(src_path: str, dest_path: str) -> None:
    src = sqlite3.connect(src_path)
    dst = sqlite3.connect(dest_path)
    src.backup(dst)
    dst.close()
    src.close()


def _dir_size(path: str) -> int:
    total = 0

    for dirpath, _dirnames, filenames in os.walk(path):
        for f in filenames:
            try:
                total += os.path.getsize(os.path.join(dirpath, f))
                
            except OSError:
                pass

    return total


async def create_backup(db: AsyncSession) -> dict:
    logger.info("Backup starting", extra={"event_type": "backup"})

    result = await db.execute(select(Settings).where(Settings.id == 1))
    settings_row = result.scalar_one_or_none()

    if not settings_row or not settings_row.backup_location:
        raise ValueError("Backup location not configured")

    if not settings_row.storage_path:
        raise ValueError("Storage path not configured")

    backup_location = settings_row.backup_location
    storage_path = settings_row.storage_path
    retain_count = settings_row.backup_retain_count or 5

    os.makedirs(backup_location, exist_ok=True)

    timestamp = utcnow().strftime("%Y-%m-%d_%H%M%S")
    backup_name = f"backup_{timestamp}"
    backup_dir = os.path.join(backup_location, backup_name)
    os.makedirs(backup_dir)

    db_src = _get_db_path()
    db_dest = os.path.join(backup_dir, "database.db")
    _backup_database(db_src, db_dest)

    if os.path.isdir(storage_path):
        archive_path = os.path.join(backup_dir, "storage.tar.gz")

        with tarfile.open(archive_path, "w:gz") as tar:
            tar.add(storage_path, arcname="storage")

    size_bytes = _dir_size(backup_dir)

    _prune_old_backups(backup_location, retain_count)

    logger.info("Backup complete: %s (%d bytes)", backup_name, size_bytes, extra={"event_type": "backup"})

    return {
        "name": backup_name,
        "path": backup_dir,
        "size_bytes": size_bytes,
        "created_at": utcnow().isoformat(),
    }


async def list_backups(db: AsyncSession) -> list[dict]:
    result = await db.execute(select(Settings).where(Settings.id == 1))
    settings_row = result.scalar_one_or_none()

    if not settings_row or not settings_row.backup_location:
        return []

    backup_location = settings_row.backup_location

    if not os.path.isdir(backup_location):
        return []

    backups = []

    for entry in sorted(os.scandir(backup_location), key=lambda e: e.name, reverse=True):
        if entry.is_dir() and _BACKUP_PATTERN.match(entry.name):
            backups.append({
                "name": entry.name,
                "path": entry.path,
                "size_bytes": _dir_size(entry.path),
                "created_at": _parse_backup_timestamp(entry.name),
            })

    return backups


async def delete_backup(db: AsyncSession, backup_name: str) -> dict:
    if os.sep in backup_name or "/" in backup_name or not _BACKUP_PATTERN.match(backup_name):
        raise ValueError("Invalid backup name")

    result = await db.execute(select(Settings).where(Settings.id == 1))
    settings_row = result.scalar_one_or_none()

    if not settings_row or not settings_row.backup_location:
        raise ValueError("Backup location not configured")

    backup_path = os.path.join(settings_row.backup_location, backup_name)

    if not os.path.isdir(backup_path):
        raise ValueError("Backup not found")

    real_backup = os.path.realpath(backup_path)
    real_location = os.path.realpath(settings_row.backup_location)

    if not real_backup.startswith(real_location + os.sep):
        raise ValueError("Invalid backup path")

    shutil.rmtree(backup_path)

    logger.info("Backup deleted: %s", backup_name, extra={"event_type": "backup"})

    return {"deleted": backup_name}


def _prune_old_backups(backup_location: str, retain_count: int) -> None:
    if retain_count <= 0:
        return

    backups = sorted(
        [e for e in os.scandir(backup_location) if e.is_dir() and _BACKUP_PATTERN.match(e.name)],
        key=lambda e: e.name,
        reverse=True,
    )

    for old in backups[retain_count:]:
        shutil.rmtree(old.path, ignore_errors=True)
        logger.info("Pruned old backup: %s", old.name, extra={"event_type": "backup"})


def _parse_backup_timestamp(name: str) -> str | None:
    match = re.match(r"backup_(\d{4})-(\d{2})-(\d{2})_(\d{2})(\d{2})(\d{2})", name)

    if not match:
        return None

    return f"{match[1]}-{match[2]}-{match[3]}T{match[4]}:{match[5]}:{match[6]}"
