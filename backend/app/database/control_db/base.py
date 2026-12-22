"""Base declarativa de la Control Database.

Solo contiene metadatos de infraestructura y configuración de aplicación; nunca
manuscritos, mensajes ni memoria narrativa (ADR-0001, ``modelo-datos.md``).
"""

from __future__ import annotations

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

from app.database.base import NAMING_CONVENTION


class ControlBase(DeclarativeBase):
    """Base declarativa del esquema de control."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


__all__ = ["ControlBase"]
