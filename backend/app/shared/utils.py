"""Utilidades compartidas sin dependencias de dominio."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime


def utc_now() -> datetime:
    """Marca temporal actual con zona horaria UTC."""
    return datetime.now(UTC)


def new_uuid() -> uuid.UUID:
    """Nuevo identificador estable generado en el backend (ADR-0013)."""
    return uuid.uuid4()


def to_iso(value: datetime | None) -> str | None:
    """Serializa una fecha a ISO-8601 en UTC."""
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def ensure_utc(value: datetime) -> datetime:
    """Normaliza una fecha a UTC con zona horaria explícita."""
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)
