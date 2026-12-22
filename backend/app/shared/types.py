"""Tipos compartidos entre capas (paginación, confirmación de persistencia)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Generic, TypeVar

from pydantic import BaseModel, Field, PlainSerializer

from app.shared.utils import to_iso

T = TypeVar("T")

#: Fecha serializada como ISO-8601 en UTC con sufijo ``Z`` (contrato §1).
UtcDatetime = Annotated[
    datetime, PlainSerializer(to_iso, return_type=str, when_used="json")
]


class Page(BaseModel, Generic[T]):
    """Resultado paginado uniforme."""

    items: list[T]
    total: int
    limit: int
    offset: int


class Pagination(BaseModel):
    """Parámetros de paginación validados."""

    limit: int = Field(default=50, ge=1, le=200)
    offset: int = Field(default=0, ge=0)


class PersistenceInfo(BaseModel):
    """Confirmación de persistencia incluida en respuestas de escritura.

    El frontend solo muestra «guardado confirmado» cuando ``confirmed`` es
    ``True`` (regla dura del proyecto).
    """

    confirmed: bool
    node_id: uuid.UUID | None = None
    pending_operation_id: uuid.UUID | None = None
