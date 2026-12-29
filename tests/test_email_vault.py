# Load libraries
from unittest.mock import patch

import pytest

from backend.core.config import settings
from backend.core.encryption import encrypt
from backend.services.email_service import (
    _decrypt_graph_client_secret,
    _decrypt_smtp_password,
)


class FakeSettings:
    def __init__(self, smtp_password_encrypted=None, graph_client_secret_encrypted=None):
        self.smtp_password_encrypted = smtp_password_encrypted
        self.graph_client_secret_encrypted = graph_client_secret_encrypted


def test_decrypt_smtp_password_from_vault():
    vault = {"password": "vault_smtp_pass"}

    with patch("backend.services.email_service._get_vault_smtp_secrets", return_value=vault):
        result = _decrypt_smtp_password(FakeSettings())

    assert result == "vault_smtp_pass"


def test_decrypt_smtp_password_falls_back_to_db():
    encrypted = encrypt("db_smtp_pass", settings.ENCRYPTION_KEY)

    with patch("backend.services.email_service._get_vault_smtp_secrets", return_value=None):
        result = _decrypt_smtp_password(FakeSettings(smtp_password_encrypted=encrypted))

    assert result == "db_smtp_pass"


def test_decrypt_smtp_password_returns_none_when_both_empty():
    with patch("backend.services.email_service._get_vault_smtp_secrets", return_value=None):
        result = _decrypt_smtp_password(FakeSettings())

    assert result is None


def test_decrypt_smtp_password_vault_without_password_key():
    vault = {"host": "smtp.example.com"}

    with patch("backend.services.email_service._get_vault_smtp_secrets", return_value=vault):
        result = _decrypt_smtp_password(FakeSettings())

    assert result is None


def test_decrypt_graph_client_secret_from_vault():
    vault = {"graph_client_secret": "vault_secret"}

    with patch("backend.services.email_service._get_vault_smtp_secrets", return_value=vault):
        result = _decrypt_graph_client_secret(FakeSettings())

    assert result == "vault_secret"


def test_decrypt_graph_client_secret_falls_back_to_db():
    encrypted = encrypt("db_graph_secret", settings.ENCRYPTION_KEY)

    with patch("backend.services.email_service._get_vault_smtp_secrets", return_value=None):
        result = _decrypt_graph_client_secret(FakeSettings(graph_client_secret_encrypted=encrypted))

    assert result == "db_graph_secret"


def test_decrypt_graph_client_secret_returns_none_when_both_empty():
    with patch("backend.services.email_service._get_vault_smtp_secrets", return_value=None):
        result = _decrypt_graph_client_secret(FakeSettings())

    assert result is None
