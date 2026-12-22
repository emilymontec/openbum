"""Pruebas unitarias de las utilidades compartidas (``app.shared.utils``)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta, timezone

from app.shared.utils import ensure_utc, new_uuid, to_iso, utc_now


def test_to_iso_devuelve_sufijo_z() -> None:
    """El contrato §1 exige ISO-8601 en UTC con sufijo ``Z``."""
    value = datetime(2026, 11, 29, 10, 0, 0, tzinfo=UTC)
    assert to_iso(value) == "2026-11-29T10:00:00Z"


def test_to_iso_acepta_fechas_sin_zona() -> None:
    """Una fecha ingenua se interpreta como UTC."""
    assert to_iso(datetime(2026, 11, 29, 10, 0, 0)) == "2026-11-29T10:00:00Z"


def test_to_iso_normaliza_a_utc() -> None:
    """Cualquier zona horaria se convierte a UTC antes de serializar."""
    other = timezone(timedelta(hours=-5))
    value = datetime(2026, 11, 29, 5, 0, 0, tzinfo=other)
    assert to_iso(value) == "2026-11-29T10:00:00Z"


def test_to_iso_con_none() -> None:
    """``None`` se propaga sin error."""
    assert to_iso(None) is None


def test_utc_now_tiene_zona_utc() -> None:
    """La marca temporal siempre lleva zona explícita UTC."""
    now = utc_now()
    assert now.tzinfo is UTC


def test_ensure_utc_normaliza_ingenua() -> None:
    """Una fecha ingenua se eleva a UTC."""
    value = datetime(2026, 11, 29, 10, 0, 0)
    assert ensure_utc(value).tzinfo is UTC


def test_ensure_utc_convierte_otra_zona() -> None:
    """Una fecha con otra zona se convierte a UTC."""
    other = timezone(timedelta(hours=2))
    value = datetime(2026, 11, 29, 12, 0, 0, tzinfo=other)
    assert ensure_utc(value) == datetime(2026, 11, 29, 10, 0, 0, tzinfo=UTC)


def test_new_uuid_es_uuid4_del_backend() -> None:
    """El identificador se genera en el backend (ADR-0013)."""
    value = new_uuid()
    assert isinstance(value, uuid.UUID)
    assert value.version == 4
    assert new_uuid() != new_uuid()
