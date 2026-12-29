# Load libraries
import json
import logging
import os

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.settings import Settings

logger = logging.getLogger(__name__)

SCANNABLE_SITES = [
    {"key": "ao3", "name": "AO3", "tier": 1, "tier_label": "Stable",
     "tag_format": "Character A/Character B",
     "tag_help": "AO3 relationship tags use the format 'Character A/Character B' (romantic) or 'Character A & Character B' (platonic). Use the exact tag as shown on AO3."},
    {"key": "ffnet", "name": "FFNet", "tier": 1, "tier_label": "Stable",
     "tag_format": "category/Fandom?c1=ID&c2=ID",
     "tag_help": "FFNet tags use the format 'category/Fandom?c1=ID&c2=ID'. Find character IDs by inspecting FFNet's filter dropdowns. Example: 'book/Harry-Potter?c1=1&c2=5549' for Harry/Draco."},
    {"key": "fimfiction", "name": "Fimfiction", "tier": 1, "tier_label": "Stable",
     "tag_format": "character-name",
     "tag_help": "Fimfiction character tags use character names as shown on the site, e.g. 'fluttershy', 'rainbow-dash'. Separate multiple characters with commas."},
    {"key": "spacebattles", "name": "SpaceBattles", "tier": 1, "tier_label": "Stable",
     "tag_format": "slug.id",
     "tag_help": "SpaceBattles tags use the forum identifier in the format 'slug.id', e.g. 'creative-writing.18' or 'worm.115'. Find the identifier in the forum URL."},
    {"key": "sufficientvelocity", "name": "Sufficient Velocity", "tier": 1, "tier_label": "Stable",
     "tag_format": "slug.id",
     "tag_help": "Sufficient Velocity tags use the forum identifier in the format 'slug.id', e.g. 'creative-writing.18'. Find the identifier in the forum URL."},
    {"key": "quotev", "name": "Quotev", "tier": 2, "tier_label": "Experimental",
     "tag_format": "freeform tag",
     "tag_help": "Quotev uses freeform tags, e.g. 'drarry', 'draco-x-harry'. Use the tag as it appears in Quotev's search or story tags."},
    {"key": "wattpad", "name": "Wattpad", "tier": 2, "tier_label": "Experimental",
     "tag_format": "freeform tag",
     "tag_help": "Wattpad uses freeform ship-name tags, e.g. 'drarry', 'bakudeku'. Use the tag as it appears in Wattpad's search or story tags."},
]


# Returns the list of sites the Scanner supports with tier and tag format info
def get_scannable_sites() -> list[dict]:
    return SCANNABLE_SITES


# Retrieves the scanner config file path from application settings
async def _get_config_path(db: AsyncSession) -> str | None:
    result = await db.execute(select(Settings).where(Settings.id == 1))
    settings_row = result.scalar_one_or_none()

    if settings_row is None:
        return None

    return settings_row.scanner_config_path


# Reads and parses the Scanner's config.json file
def _read_config_file(config_path: str) -> dict | None:
    if not config_path or not os.path.isfile(config_path):
        return None

    try:
        with open(config_path, "r", encoding="utf-8") as f:
            return json.load(f)

    except (json.JSONDecodeError, OSError) as e:
        logger.error("Failed to read scanner config", extra={"event_type": "scanner", "details": json.dumps({"error": str(e)})})
        return None


# Resolves the Scanner's database path by trying the configured path, remapping to the mounted volume, or falling back to Data.db
def resolve_scanner_db_path(config_path: str, config_data: dict | None = None) -> tuple[str | None, str]:
    if config_data is None:
        config_data = _read_config_file(config_path)

    if config_data is None:
        return None, "Config file could not be read"

    storage = config_data.get("storage", {})

    if storage.get("mode") != "sqlite":
        return None, f"Storage mode is '{storage.get('mode', 'json')}', not 'sqlite'"

    sqlite_path = storage.get("sqlite_path", "")

    if sqlite_path and os.path.isfile(sqlite_path):
        return sqlite_path, "ok"

    config_dir = os.path.dirname(config_path)

    if sqlite_path:
        filename = os.path.basename(sqlite_path.replace("\\", "/"))
        remapped = os.path.join(config_dir, filename)

        if os.path.isfile(remapped):
            return remapped, "ok"

        subpath = sqlite_path.replace("\\", "/")
        config_dir_name = os.path.basename(config_dir)

        if config_dir_name and config_dir_name in subpath:
            idx = subpath.index(config_dir_name)
            relative = subpath[idx + len(config_dir_name):].lstrip("/")

            if relative:
                remapped_sub = os.path.join(config_dir, relative)

                if os.path.isfile(remapped_sub):
                    return remapped_sub, "ok"

    fallback = os.path.join(config_dir, "Data.db")

    if os.path.isfile(fallback):
        return fallback, "ok"

    return None, f"Scanner database not found. Configured path '{sqlite_path}' is not accessible inside the container and could not be remapped to the mounted volume"


# Atomically writes updated config data to the Scanner's config.json
def _write_config_file(config_path: str, data: dict) -> bool:
    try:
        tmp_path = config_path + ".tmp"

        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

        os.replace(tmp_path, config_path)
        return True

    except OSError as e:
        logger.error("Failed to write scanner config", extra={"event_type": "scanner", "details": json.dumps({"error": str(e)})})
        return False


# Retrieves the current scanner configuration status including database accessibility
async def get_scanner_config(db: AsyncSession) -> dict:
    config_path = await _get_config_path(db)

    result = {
        "config_path": config_path,
        "config_exists": False,
        "storage_mode": None,
        "sqlite_path": None,
        "db_accessible": False,
        "db_resolved_path": None,
        "db_error": None,
    }

    if not config_path:
        return result

    data = _read_config_file(config_path)

    if data is None:
        return result

    result["config_exists"] = True
    storage = data.get("storage", {})
    result["storage_mode"] = storage.get("mode", "json")
    result["sqlite_path"] = storage.get("sqlite_path", "")

    resolved_path, status = resolve_scanner_db_path(config_path, data)
    result["db_accessible"] = resolved_path is not None
    result["db_resolved_path"] = resolved_path

    if resolved_path is None:
        result["db_error"] = status

    return result


# Returns the list of tracked relationship tags from the Scanner's config
async def get_tracked_tags(db: AsyncSession) -> list[dict]:
    config_path = await _get_config_path(db)

    if not config_path:
        return []

    data = _read_config_file(config_path)

    if data is None:
        return []

    relationships = data.get("relationships", [])
    tags = []

    for i, rel in enumerate(relationships):
        tags.append({
            "index": i,
            "site": rel.get("site", ""),
            "tag": rel.get("tag", ""),
            "track_from": rel.get("track_from", ""),
            "display_name": rel.get("display_name", ""),
        })

    return tags


# Adds a new relationship tag to the Scanner's config
async def add_tracked_tag(
    db: AsyncSession,
    site: str,
    tag: str,
    track_from: str,
    display_name: str = "",
) -> dict:
    config_path = await _get_config_path(db)

    if not config_path:
        raise ValueError("Scanner config path not configured")

    data = _read_config_file(config_path)

    if data is None:
        raise ValueError("Scanner config file not found or invalid")

    if "relationships" not in data:
        data["relationships"] = []

    new_rel: dict = {
        "site": site,
        "tag": tag,
        "track_from": track_from,
    }

    if display_name:
        new_rel["display_name"] = display_name

    data["relationships"].append(new_rel)

    if not _write_config_file(config_path, data):
        raise ValueError("Failed to write scanner config file")

    logger.info("Tracked tag added: %s/%s", site, display_name or tag, extra={"event_type": "scanner", "source_site": site})

    return {
        "index": len(data["relationships"]) - 1,
        **new_rel,
    }


# Updates the display name or track-from date of an existing tracked tag
async def update_tracked_tag(
    db: AsyncSession,
    index: int,
    track_from: str | None = None,
    display_name: str | None = None,
) -> dict:
    config_path = await _get_config_path(db)

    if not config_path:
        raise ValueError("Scanner config path not configured")

    data = _read_config_file(config_path)

    if data is None:
        raise ValueError("Scanner config file not found or invalid")

    relationships = data.get("relationships", [])

    if index < 0 or index >= len(relationships):
        raise ValueError(f"Invalid tag index: {index}")

    if track_from is not None:
        relationships[index]["track_from"] = track_from

    if display_name is not None:
        if display_name:
            relationships[index]["display_name"] = display_name

        else:
            relationships[index].pop("display_name", None)

    if not _write_config_file(config_path, data):
        raise ValueError("Failed to write scanner config file")

    rel = relationships[index]

    logger.info(
        "Tracked tag updated", extra={"event_type": "scanner", "source_site": rel.get("site"),
        "details": json.dumps({"index": index, "tag": rel.get("tag")})},
    )

    return {
        "index": index,
        "site": rel.get("site", ""),
        "tag": rel.get("tag", ""),
        "track_from": rel.get("track_from", ""),
        "display_name": rel.get("display_name", ""),
    }


# Removes a tracked tag from the Scanner's config by index
async def remove_tracked_tag(db: AsyncSession, index: int) -> bool:
    config_path = await _get_config_path(db)

    if not config_path:
        raise ValueError("Scanner config path not configured")

    data = _read_config_file(config_path)

    if data is None:
        raise ValueError("Scanner config file not found or invalid")

    relationships = data.get("relationships", [])

    if index < 0 or index >= len(relationships):
        raise ValueError(f"Invalid tag index: {index}")

    removed = relationships.pop(index)

    if not _write_config_file(config_path, data):
        raise ValueError("Failed to write scanner config file")

    logger.info(
        "Tracked tag removed: %s/%s", removed.get("site"), removed.get("display_name") or removed.get("tag"),
        extra={"event_type": "scanner", "source_site": removed.get("site")},
    )

    return True


async def sync_ao3_credentials_to_scanner(db: AsyncSession) -> bool:
    from backend.services.source_service import get_source_credentials

    auth_data = await get_source_credentials(db, "ao3")

    if not auth_data:
        return False

    try:
        creds = json.loads(auth_data)
        username = creds.get("username", "").strip()
        password = creds.get("password", "").strip()
        
    except Exception:
        return False

    if not username or not password:
        return False

    config_path = await _get_config_path(db)

    if not config_path:
        return False

    data = _read_config_file(config_path)

    if data is None:
        return False

    scanner_vault = data.get("vault", {})

    if scanner_vault.get("address") and scanner_vault.get("role_id"):
        return _sync_to_scanner_vault(username, password)

    existing = data.get("ao3", {})

    if existing.get("username") == username and existing.get("password") == password:
        return False

    data["ao3"] = {"username": username, "password": password}

    if not _write_config_file(config_path, data):
        return False

    logger.info("Synced AO3 credentials to scanner config file", extra={"event_type": "scanner", "source_site": "ao3"})
    return True


def _sync_to_scanner_vault(username: str, password: str) -> bool:
    from backend.core.vault import get_vault_client

    client = get_vault_client()

    if not client:
        logger.warning("Cannot sync AO3 credentials to scanner Vault: client unavailable", extra={"event_type": "scanner", "source_site": "ao3"})
        return False

    try:
        client.secrets.kv.v2.create_or_update_secret(
            path="archive-scanner/ao3",
            secret={"username": username, "password": password},
        )
        logger.info("Synced AO3 credentials to scanner Vault path", extra={"event_type": "scanner", "source_site": "ao3"})
        return True

    except Exception:
        logger.warning("Failed to sync AO3 credentials to scanner Vault", exc_info=True, extra={"event_type": "scanner", "source_site": "ao3"})
        return False


# Generates a storage config snippet for the Scanner's config.json
async def generate_config_snippet(db: AsyncSession) -> dict:
    result = await db.execute(select(Settings).where(Settings.id == 1))
    settings_row = result.scalar_one_or_none()

    if settings_row is None or not settings_row.scanner_config_path:
        raise ValueError("Scanner config path not configured")

    scanner_dir = os.path.dirname(settings_row.scanner_config_path)
    db_path = os.path.join(scanner_dir, "Data.db")

    snippet = {
        "storage": {
            "mode": "sqlite",
            "sqlite_path": db_path,
        }
    }

    return {
        "snippet": snippet,
        "snippet_json": json.dumps(snippet, indent=2),
        "db_path": db_path,
    }
