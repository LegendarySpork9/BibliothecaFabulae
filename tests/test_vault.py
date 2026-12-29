# Load libraries
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest


@pytest.fixture(autouse=True)
def _clean_vault_module():
    mod_key = "backend.core.vault"
    saved = sys.modules.pop(mod_key, None)
    yield
    if saved is not None:
        sys.modules[mod_key] = saved
    else:
        sys.modules.pop(mod_key, None)


def _import_vault(**settings_overrides):
    defaults = {"VAULT_ADDR": "", "VAULT_ROLE_ID": "", "VAULT_CA_CERT": ""}
    defaults.update(settings_overrides)
    mock_settings = MagicMock(**defaults)
    with patch("backend.core.config.settings", mock_settings):
        import importlib
        import backend.core.vault as mod
        importlib.reload(mod)
        return mod, mock_settings


def test_vault_config_empty_when_no_addr():
    mod, _ = _import_vault(VAULT_ADDR="", VAULT_ROLE_ID="role-123")
    assert mod._vault_config() == {}


def test_vault_config_empty_when_no_role_id():
    mod, _ = _import_vault(VAULT_ADDR="https://vault:8200", VAULT_ROLE_ID="")
    assert mod._vault_config() == {}


def test_vault_config_returns_dict_when_configured():
    mod, _ = _import_vault(
        VAULT_ADDR="https://vault:8200",
        VAULT_ROLE_ID="role-abc",
        VAULT_CA_CERT="/path/to/ca.pem",
    )
    result = mod._vault_config()
    assert result == {
        "vault": {
            "address": "https://vault:8200",
            "role_id": "role-abc",
            "ca_cert": "/path/to/ca.pem",
        }
    }


def test_vault_config_ca_cert_defaults_to_true():
    mod, _ = _import_vault(
        VAULT_ADDR="https://vault:8200",
        VAULT_ROLE_ID="role-abc",
        VAULT_CA_CERT="",
    )
    result = mod._vault_config()
    assert result["vault"]["ca_cert"] is True


def test_docker_secret_id_returns_none_when_missing():
    mod, _ = _import_vault()
    with patch.object(mod, "DOCKER_SECRET_PATH", Path("/nonexistent/path")):
        assert mod._get_docker_secret_id() is None


def test_docker_secret_id_returns_value_when_present(tmp_path):
    secret_file = tmp_path / "vault_secret_id"
    secret_file.write_text("  my-secret-id  \n")
    mod, _ = _import_vault()
    with patch.object(mod, "DOCKER_SECRET_PATH", secret_file):
        assert mod._get_docker_secret_id() == "my-secret-id"


def test_docker_secret_id_returns_none_for_empty_file(tmp_path):
    secret_file = tmp_path / "vault_secret_id"
    secret_file.write_text("   \n")
    mod, _ = _import_vault()
    with patch.object(mod, "DOCKER_SECRET_PATH", secret_file):
        assert mod._get_docker_secret_id() is None


def test_get_vault_secrets_returns_none_when_no_config():
    mod, _ = _import_vault(VAULT_ADDR="", VAULT_ROLE_ID="")
    assert mod.get_vault_secrets("some/path") is None


def test_get_vault_secrets_uses_docker_secret(tmp_path):
    secret_file = tmp_path / "vault_secret_id"
    secret_file.write_text("docker-secret")

    mod, _ = _import_vault(VAULT_ADDR="https://vault:8200", VAULT_ROLE_ID="role-1")

    mock_client = MagicMock()
    mock_client.secrets.kv.v2.read_secret_version.return_value = {
        "data": {"data": {"username": "admin", "password": "s3cret"}}
    }

    with patch.object(mod, "DOCKER_SECRET_PATH", secret_file), \
         patch.dict("sys.modules", {"hvac": MagicMock(Client=MagicMock(return_value=mock_client))}):
        result = mod.get_vault_secrets("app/auth")

    assert result == {"username": "admin", "password": "s3cret"}
    mock_client.auth.approle.login.assert_called_once_with(
        role_id="role-1", secret_id="docker-secret",
    )


def test_get_vault_secrets_falls_back_to_hunter_vault():
    mod, _ = _import_vault(VAULT_ADDR="https://vault:8200", VAULT_ROLE_ID="role-1")

    fake_hunter = MagicMock()
    fake_hunter.get_secrets = MagicMock(return_value={"key": "val"})

    with patch.object(mod, "_get_docker_secret_id", return_value=None), \
         patch.dict("sys.modules", {"hunter_vault": fake_hunter}):
        result = mod.get_vault_secrets("app/secrets")

    assert result == {"key": "val"}
    fake_hunter.get_secrets.assert_called_once()


def test_get_vault_secrets_returns_none_on_import_error():
    mod, _ = _import_vault(VAULT_ADDR="https://vault:8200", VAULT_ROLE_ID="role-1")

    with patch.object(mod, "_get_docker_secret_id", return_value=None):
        orig_import = __builtins__.__import__ if hasattr(__builtins__, "__import__") else __import__

        def _fake_import(name, *args, **kwargs):
            if name == "hunter_vault":
                raise ImportError("not installed")
            return orig_import(name, *args, **kwargs)

        with patch("builtins.__import__", side_effect=_fake_import):
            result = mod.get_vault_secrets("app/secrets")

    assert result is None


def test_get_vault_secrets_returns_none_on_hvac_exception(tmp_path):
    secret_file = tmp_path / "vault_secret_id"
    secret_file.write_text("docker-secret")

    mod, _ = _import_vault(VAULT_ADDR="https://vault:8200", VAULT_ROLE_ID="role-1")

    mock_hvac = MagicMock()
    mock_hvac.Client.return_value.auth.approle.login.side_effect = ConnectionError("refused")

    with patch.object(mod, "DOCKER_SECRET_PATH", secret_file), \
         patch.dict("sys.modules", {"hvac": mock_hvac}):
        result = mod.get_vault_secrets("app/secrets")

    assert result is None


def test_get_vault_client_returns_none_when_no_config():
    mod, _ = _import_vault(VAULT_ADDR="", VAULT_ROLE_ID="")
    assert mod.get_vault_client() is None


def test_get_vault_client_via_docker_secret(tmp_path):
    secret_file = tmp_path / "vault_secret_id"
    secret_file.write_text("docker-secret")

    mod, _ = _import_vault(VAULT_ADDR="https://vault:8200", VAULT_ROLE_ID="role-1")

    mock_client = MagicMock()
    mock_hvac = MagicMock()
    mock_hvac.Client.return_value = mock_client

    with patch.object(mod, "DOCKER_SECRET_PATH", secret_file), \
         patch.dict("sys.modules", {"hvac": mock_hvac}):
        result = mod.get_vault_client()

    assert result is mock_client
    mock_client.auth.approle.login.assert_called_once_with(
        role_id="role-1", secret_id="docker-secret",
    )


def test_get_vault_client_via_hunter_vault():
    mod, _ = _import_vault(VAULT_ADDR="https://vault:8200", VAULT_ROLE_ID="role-1")

    mock_client = MagicMock()
    mock_hvac = MagicMock()
    mock_hvac.Client.return_value = mock_client
    mock_hunter = MagicMock()
    mock_hunter.get_secret_id = MagicMock(return_value="keyring-secret")

    with patch.object(mod, "_get_docker_secret_id", return_value=None), \
         patch.dict("sys.modules", {"hvac": mock_hvac, "hunter_vault": mock_hunter}):
        result = mod.get_vault_client()

    assert result is mock_client
    mock_client.auth.approle.login.assert_called_once_with(
        role_id="role-1", secret_id="keyring-secret",
    )


def test_get_vault_client_returns_none_when_no_secret_id():
    mod, _ = _import_vault(VAULT_ADDR="https://vault:8200", VAULT_ROLE_ID="role-1")

    mock_hunter = MagicMock()
    mock_hunter.get_secret_id = MagicMock(return_value=None)

    with patch.object(mod, "_get_docker_secret_id", return_value=None), \
         patch.dict("sys.modules", {"hunter_vault": mock_hunter}):
        result = mod.get_vault_client()

    assert result is None
