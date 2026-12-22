"""Esquemas y utilidades comunes de la API."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict

from app.shared.types import Page, Pagination


class OrmModel(BaseModel):
    """Base de los esquemas de lectura construidos desde modelos ORM."""

    model_config = ConfigDict(from_attributes=True)


class CursorPage(BaseModel):
    """Documenta la forma de las respuestas paginadas del contrato."""

    items: list[Any]
    total: int
    limit: int
    offset: int


__all__ = ["CursorPage", "OrmModel", "Page", "Pagination"]
