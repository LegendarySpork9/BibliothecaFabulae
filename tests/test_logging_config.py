# Load libraries
import asyncio
import logging
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from backend.core.logging_config import _RedactingFilter, SystemLogHandler


def test_redacting_filter_redacts_password():
    filt = _RedactingFilter()
    record = logging.LogRecord("test", logging.INFO, "", 0, 'password: mysecret123', (), None)
    filt.filter(record)

    assert "mysecret123" not in record.msg
    assert "***REDACTED***" in record.msg


def test_redacting_filter_redacts_secret_key():
    filt = _RedactingFilter()
    record = logging.LogRecord("test", logging.INFO, "", 0, 'secret_key="abc123def"', (), None)
    filt.filter(record)

    assert "abc123def" not in record.msg
    assert "***REDACTED***" in record.msg


def test_redacting_filter_redacts_authorization():
    filt = _RedactingFilter()
    record = logging.LogRecord("test", logging.INFO, "", 0, 'Authorization: Bearer_eyJhbGciOi', (), None)
    filt.filter(record)

    assert "Bearer_eyJhbGciOi" not in record.msg
    assert "***REDACTED***" in record.msg


def test_redacting_filter_passes_non_sensitive():
    filt = _RedactingFilter()
    original = "Scanner poll complete: 5 new discoveries"
    record = logging.LogRecord("test", logging.INFO, "", 0, original, (), None)
    filt.filter(record)

    assert record.msg == original


def test_redacting_filter_handles_non_string_msg():
    filt = _RedactingFilter()
    record = logging.LogRecord("test", logging.INFO, "", 0, 42, (), None)
    result = filt.filter(record)

    assert result is True
    assert record.msg == 42


def test_system_log_handler_drops_when_no_event_loop():
    mock_factory = MagicMock()
    handler = SystemLogHandler(mock_factory)
    record = logging.LogRecord("test", logging.INFO, "", 0, "Test message", (), None)

    handler.emit(record)

    mock_factory.assert_not_called()


@pytest.mark.asyncio
async def test_system_log_handler_creates_task_when_loop_running():
    mock_factory = MagicMock()
    handler = SystemLogHandler(mock_factory)

    record = logging.LogRecord("test", logging.INFO, "", 0, "Test message", (), None)

    with patch.object(handler, "_write", new_callable=AsyncMock) as mock_write:
        handler.emit(record)
        await asyncio.sleep(0)

    mock_write.assert_called_once()
    args = mock_write.call_args[0]
    assert args[0] == "info"
    assert args[1] == "general"
    assert "Test message" in args[2]


@pytest.mark.asyncio
async def test_system_log_handler_extracts_event_type():
    mock_factory = MagicMock()
    handler = SystemLogHandler(mock_factory)

    record = logging.LogRecord("test", logging.WARNING, "", 0, "Scanner poll failed", (), None)
    record.event_type = "scanner"
    record.source_site = "ao3"

    with patch.object(handler, "_write", new_callable=AsyncMock) as mock_write:
        handler.emit(record)
        await asyncio.sleep(0)

    args = mock_write.call_args[0]
    assert args[0] == "warning"
    assert args[1] == "scanner"
    assert args[3] == "ao3"
