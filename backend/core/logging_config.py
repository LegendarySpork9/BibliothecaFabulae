# Load libraries
import asyncio
import logging
import os
import re
import sys
from logging.handlers import RotatingFileHandler

from sqlalchemy.ext.asyncio import async_sessionmaker

from backend.core.config import settings

_SENSITIVE_PATTERN = re.compile(
    r'(?i)(password|secret|token|key|authorization|cookie)["\s:=]+\S+',
)

_LEVEL_MAP = {
    "DEBUG": "debug",
    "INFO": "info",
    "WARNING": "warning",
    "ERROR": "error",
    "CRITICAL": "critical",
}


class _RedactingFilter(logging.Filter):

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = _SENSITIVE_PATTERN.sub(r"\1=***REDACTED***", record.msg)

        return True


class SystemLogHandler(logging.Handler):

    def __init__(self, session_factory: async_sessionmaker) -> None:
        super().__init__(level=logging.INFO)
        self._session_factory = session_factory

    def emit(self, record: logging.LogRecord) -> None:
        try:
            loop = asyncio.get_running_loop()
            
        except RuntimeError:
            return

        log_level = _LEVEL_MAP.get(record.levelname, record.levelname.lower())
        event_type = getattr(record, "event_type", "general")
        source_site = getattr(record, "source_site", None)
        details = getattr(record, "details", None)
        message = self.format(record) if not isinstance(record.msg, str) else record.getMessage()

        loop.create_task(self._write(log_level, event_type, message, source_site, details))

    async def _write(
        self,
        log_level: str,
        event_type: str,
        message: str,
        source_site: str | None,
        details: str | None,
    ) -> None:
        try:
            from backend.models.system_log import SystemLog

            async with self._session_factory() as session:
                session.add(SystemLog(
                    log_level=log_level,
                    event_type=event_type,
                    message=message,
                    source_site=source_site,
                    details=details,
                ))
                await session.commit()

        except Exception:
            print(f"SystemLogHandler: failed to write log to DB: {message}", file=sys.stderr)


def setup_logging() -> None:
    os.makedirs(settings.LOG_DIR, exist_ok=True)

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)

    redact_filter = _RedactingFilter()

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
    )

    file_handler = RotatingFileHandler(
        os.path.join(settings.LOG_DIR, "app.log"),
        maxBytes=settings.LOG_MAX_BYTES,
        backupCount=settings.LOG_BACKUP_COUNT,
    )
    file_handler.setFormatter(formatter)
    file_handler.addFilter(redact_filter)
    root_logger.addHandler(file_handler)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    console_handler.addFilter(redact_filter)
    root_logger.addHandler(console_handler)


def attach_db_handler(session_factory: async_sessionmaker) -> None:
    handler = SystemLogHandler(session_factory)
    handler.addFilter(_RedactingFilter())

    backend_logger = logging.getLogger("backend")
    backend_logger.addHandler(handler)

    apscheduler_logger = logging.getLogger("apscheduler")
    apscheduler_logger.addHandler(handler)
