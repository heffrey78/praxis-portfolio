"""Project-wide logging utilities.

This module sets up a JSON logger that works *even when the optional
``python-json-logger`` package is not installed*.  It degrades
gracefully to a minimal JSON formatter implemented with the standard
library.
"""

from __future__ import annotations

import json
import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any, Dict

# ---------------------------------------------------------------------------
# JSON formatter (optional dependency)
# ---------------------------------------------------------------------------


try:
    from pythonjsonlogger import jsonlogger as _jsonlogger  # type: ignore

    class _BaseJsonFormatter(_jsonlogger.JsonFormatter):  # type: ignore[misc]
        pass

except ModuleNotFoundError:  # pragma: no cover – fallback path

    class _BaseJsonFormatter(logging.Formatter):  # type: ignore[no-redef]
        """Minimal JSON formatter used when *python-json-logger* is absent."""

        def format(self, record: logging.LogRecord) -> str:  # noqa: D401
            log_entry: Dict[str, Any] = {
                "timestamp": self.formatTime(record, datefmt="%Y-%m-%dT%H:%M:%S"),
                "level": record.levelname,
                "logger": record.name,
                "message": record.getMessage(),
            }
            return json.dumps(log_entry)


class CustomJsonFormatter(_BaseJsonFormatter):
    """Adds extra fields that are expected by downstream log pipelines."""

    def add_fields(  # type: ignore[override]
        self,
        log_record: Dict[str, Any],
        record: logging.LogRecord,
        message_dict: Dict[str, Any],
    ) -> None:  # pragma: no cover
        # Only available when inheriting from python-json-logger variant
        if hasattr(super(), "add_fields"):
            super().add_fields(log_record, record, message_dict)  # type: ignore[misc]
        log_record.setdefault("level", record.levelname)
        log_record.setdefault("logger", record.name)


# ---------------------------------------------------------------------------
# Public helper
# ---------------------------------------------------------------------------


def get_logger(name: str | None = None) -> logging.Logger:  # noqa: D401
    """Return a project-configured logger (singleton)."""

    logger = logging.getLogger(name or "praxis")
    if logger.handlers:
        return logger  # Already set up

    logger.setLevel(logging.INFO)

    # Console handler ------------------------------------------------------

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(CustomJsonFormatter())
    logger.addHandler(console_handler)

    # File handler ---------------------------------------------------------

    logs_dir = Path("logs")
    logs_dir.mkdir(exist_ok=True)
    file_handler = RotatingFileHandler(
        logs_dir / "praxis.log", maxBytes=10 * 1024 * 1024, backupCount=5
    )
    file_handler.setFormatter(CustomJsonFormatter())
    logger.addHandler(file_handler)

    return logger
