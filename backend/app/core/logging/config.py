"""Configuración de logging estructurado con redacción de contenido.

Nunca se registran credenciales, prompts ni manuscritos (ADR-0012).
"""

from __future__ import annotations

import json
import logging
import sys
from typing import Any

from app.core.config import Settings
from app.core.security.redaction import redact_mapping, truncate_text

_RESERVED_ATTRS = frozenset(
    {
        "args",
        "asctime",
        "created",
        "exc_info",
        "exc_text",
        "filename",
        "funcName",
        "levelname",
        "levelno",
        "lineno",
        "message",
        "module",
        "msecs",
        "msg",
        "name",
        "pathname",
        "process",
        "processName",
        "relativeCreated",
        "stack_info",
        "stacklevel",
        "taskName",
        "thread",
        "threadName",
    }
)

_LOG_FORMAT = "%(asctime)s %(levelname)-8s %(name)s | %(message)s"
_DATE_FORMAT = "%Y-%m-%dT%H:%M:%S%z"


def _extra_fields(record: logging.LogRecord) -> dict[str, Any]:
    """Extrae los campos adicionales del registro, ya redactados."""
    raw = {
        key: value
        for key, value in record.__dict__.items()
        if key not in _RESERVED_ATTRS and not key.startswith("_")
    }
    return redact_mapping(raw) if raw else {}


class JsonFormatter(logging.Formatter):
    """Formateador JSON con redacción de datos sensibles."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "time": self.formatTime(record, _DATE_FORMAT),
            "level": record.levelname,
            "logger": record.name,
            "message": truncate_text(record.getMessage()),
        }
        payload.update(_extra_fields(record))
        if record.exc_info:
            payload["exception"] = truncate_text(
                self.formatException(record.exc_info), limit=2000
            )
        return json.dumps(payload, ensure_ascii=False, default=str)


class TextFormatter(logging.Formatter):
    """Formateador de texto legible con redacción de datos sensibles."""

    def __init__(self) -> None:
        super().__init__(fmt=_LOG_FORMAT, datefmt=_DATE_FORMAT)

    def format(self, record: logging.LogRecord) -> str:
        base = super().format(record)
        extras = _extra_fields(record)
        if extras:
            rendered = " ".join(f"{key}={value}" for key, value in sorted(extras.items()))
            base = f"{base} [{rendered}]"
        return base


def configure_logging(settings: Settings) -> None:
    """Configura el logging raíz de la aplicación."""
    handler = logging.StreamHandler(stream=sys.stdout)
    handler.setFormatter(JsonFormatter() if settings.log_json else TextFormatter())

    root = logging.getLogger()
    for existing in list(root.handlers):
        root.removeHandler(existing)
    root.addHandler(handler)
    root.setLevel(settings.log_level.upper())

    # El contenido de las solicitudes no debe registrarse.
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
    logging.getLogger("alembic").setLevel(logging.INFO)


def get_logger(name: str) -> logging.Logger:
    """Devuelve un logger con el prefijo del proyecto."""
    return logging.getLogger(name if name.startswith("openbum") else f"openbum.{name}")
