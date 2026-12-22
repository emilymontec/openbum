"""Base declarativa del esquema narrativo de un Storage Node.

El mismo esquema se aplica, mediante Alembic, a cada nodo PostgreSQL registrado
(ADR-0004). ``story_id`` es la raíz de aislamiento: toda consulta se filtra por
él (``modelo-datos.md`` §4.1).
"""

from __future__ import annotations

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

from app.database.base import NAMING_CONVENTION


class NodeBase(DeclarativeBase):
    """Base declarativa del esquema narrativo de un nodo."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


__all__ = ["NodeBase"]
