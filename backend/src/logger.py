import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

# ``python-json-logger`` is optional for unit-test environments.
# Fallback to the built-in formatter when the dependency is absent.
try:
    from pythonjsonlogger import jsonlogger  # type: ignore

    class _JsonFormatterMixin(jsonlogger.JsonFormatter):  # type: ignore
        pass

except ModuleNotFoundError:  # pragma: no cover
    import json

    class _JsonFormatterMixin(logging.Formatter):  # type: ignore
        def add_fields(self, log_record, record, message_dict):  # noqa: D401
            log_record.update(message_dict)

        def format(self, record):  # noqa: D401
            log_record = {
                "timestamp": self.formatTime(record, datefmt="%Y-%m-%dT%H:%M:%S"),
                "level": record.levelname,
                "name": record.name,
                "message": record.getMessage(),
            }
            return json.dumps(log_record)


# Re-export under the original name so downstream code works.
jsonlogger = _JsonFormatterMixin  # type: ignore

from src.config import settings

# Create logs directory if it doesn't exist
log_dir = Path("logs")
log_dir.mkdir(exist_ok=True)


# Configure JSON formatter
# The *jsonlogger* symbol may refer to a module or a fallback class.
# We detect which case and derive from the correct base class.

_jsonformatter_base = (
    getattr(jsonlogger, "JsonFormatter", jsonlogger)  # type: ignore[arg-type]
    if hasattr(jsonlogger, "JsonFormatter")
    else jsonlogger  # Fallback stub already acts as formatter
)


class CustomJsonFormatter(_jsonformatter_base):  # type: ignore[misc]
    def add_fields(self, log_record, record, message_dict):
        super(CustomJsonFormatter, self).add_fields(log_record, record, message_dict)
        log_record["level"] = record.levelname
        log_record["logger"] = record.name


# Create logger
logger = logging.getLogger("api")
logger.setLevel(settings.LOG_LEVEL)

# Create JSON formatter
json_formatter = CustomJsonFormatter("%(timestamp)s %(level)s %(name)s %(message)s")

# Create console handler
console_handler = logging.StreamHandler(sys.stdout)
console_handler.setFormatter(json_formatter)
logger.addHandler(console_handler)

# Create rotating file handler
file_handler = RotatingFileHandler(
    log_dir / "api.log",
    maxBytes=10 * 1024 * 1024,  # 10MB
    backupCount=5,
)
file_handler.setFormatter(json_formatter)
logger.addHandler(file_handler)


def get_logger():
    return logger
