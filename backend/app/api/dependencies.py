"""Dependencias compartidas de la capa HTTP.

Agrupa las dependencias de FastAPI reutilizadas por los routers: sesión de la
Control Database, guardia del propietario, idempotencia, paginación y
confirmación destructiva.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Header, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConfirmationRequiredError, ValidationError
from app.core.security.auth import require_owner
from app.database.control_db.session import get_control_session
from app.shared.types import Pagination

#: Sesión de Control Database por solicitud.
ControlSessionDep = Annotated[AsyncSession, Depends(get_control_session)]

#: Guardia del token de propietario (ADR-0010).
OwnerGuard = Depends(require_owner)


async def require_idempotency_key(
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> str:
    """Exige la cabecera ``Idempotency-Key`` en operaciones de creación."""
    if not idempotency_key or not idempotency_key.strip():
        raise ValidationError(
            "Falta la cabecera Idempotency-Key",
            details={"header": "Idempotency-Key"},
        )
    return idempotency_key.strip()


#: Clave de idempotencia validada.
IdempotencyKeyDep = Annotated[str, Depends(require_idempotency_key)]


async def get_pagination(
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Pagination:
    """Parámetros de paginación validados."""
    return Pagination(limit=limit, offset=offset)


#: Paginación validada.
PaginationDep = Annotated[Pagination, Depends(get_pagination)]


async def require_confirmation(
    confirm: Annotated[bool, Query()] = False,
) -> bool:
    """Exige ``?confirm=true`` en operaciones destructivas."""
    if not confirm:
        raise ConfirmationRequiredError(
            "La operación es destructiva y requiere confirmación explícita",
            details={"query": "confirm=true"},
        )
    return True


#: Confirmación destructiva validada.
ConfirmationDep = Annotated[bool, Depends(require_confirmation)]

__all__ = [
    "ConfirmationDep",
    "ControlSessionDep",
    "IdempotencyKeyDep",
    "OwnerGuard",
    "PaginationDep",
    "get_pagination",
    "require_confirmation",
    "require_idempotency_key",
]
