# Load libraries
import logging
from pathlib import Path

from backend.core.config import settings

logger = logging.getLogger(__name__)

DOCKER_SECRET_PATH = Path("/run/secrets/vault_secret_id")


# Builds the config dict expected by the hunter_vault package
def _vault_config() -> dict:
    if not settings.VAULT_ADDR or not settings.VAULT_ROLE_ID:
        return {}

    return {
        "vault": {
            "address": settings.VAULT_ADDR,
            "role_id": settings.VAULT_ROLE_ID,
            "ca_cert": settings.VAULT_CA_CERT or True,
        }
    }


# Reads the Vault secret ID from the Docker secrets mount
def _get_docker_secret_id() -> str | None:
    if DOCKER_SECRET_PATH.exists():
        secret_id = DOCKER_SECRET_PATH.read_text().strip()

        if secret_id:
            return secret_id

    return None


# Retrieves secrets from Vault, trying Docker secret auth first then hunter_vault
def get_vault_secrets(secret_path: str) -> dict | None:
    config = _vault_config()

    if not config:
        return None

    docker_secret_id = _get_docker_secret_id()

    if docker_secret_id:
        try:
            import hvac

            vault_cfg = config["vault"]
            client = hvac.Client(
                url=vault_cfg["address"],
                verify=vault_cfg.get("ca_cert", True),
            )
            client.auth.approle.login(
                role_id=vault_cfg["role_id"],
                secret_id=docker_secret_id,
            )
            response = client.secrets.kv.v2.read_secret_version(path=secret_path)

            return response["data"]["data"]

        except Exception:
            logger.warning("Vault unreachable via Docker secret — falling back to local secrets", exc_info=True, extra={"event_type": "vault"})
            return None

    try:
        from hunter_vault import get_secrets

        return get_secrets(config, secret_path)

    except ImportError:
        logger.info("hunter_vault not installed — skipping Vault integration", extra={"event_type": "vault"})
        return None

    except Exception:
        logger.warning("Vault unreachable via hunter_vault — falling back to local secrets", exc_info=True, extra={"event_type": "vault"})
        return None


# Returns an authenticated hvac Client for write operations, or None
def get_vault_client():
    config = _vault_config()

    if not config:
        return None

    docker_secret_id = _get_docker_secret_id()

    if docker_secret_id:
        try:
            import hvac

            vault_cfg = config["vault"]
            client = hvac.Client(
                url=vault_cfg["address"],
                verify=vault_cfg.get("ca_cert", True),
            )
            client.auth.approle.login(
                role_id=vault_cfg["role_id"],
                secret_id=docker_secret_id,
            )

            return client

        except Exception:
            logger.warning("Vault client authentication failed via Docker secret", exc_info=True, extra={"event_type": "vault"})
            return None

    try:
        from hunter_vault import get_secret_id
        import hvac

        vault_cfg = config["vault"]
        secret_id = get_secret_id(vault_cfg["role_id"])

        if not secret_id:
            return None

        client = hvac.Client(
            url=vault_cfg["address"],
            verify=vault_cfg.get("ca_cert", True),
        )
        client.auth.approle.login(
            role_id=vault_cfg["role_id"],
            secret_id=secret_id,
        )

        return client

    except ImportError:
        logger.info("hunter_vault not installed — cannot create Vault client", extra={"event_type": "vault"})
        return None

    except Exception:
        logger.warning("Vault client authentication failed via hunter_vault", exc_info=True, extra={"event_type": "vault"})
        return None
