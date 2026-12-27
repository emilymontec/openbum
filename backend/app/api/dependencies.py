"""Dependencias compartidas de la capa HTTP.

Agrupa las dependencias de FastAPI reutilizadas por los routers: sesión de la
Control Database, guardia del propietario, idempotencia, paginación y
confirmación destructiva.
"""

from __future__ import annotations

import hmac
from typing import Annotated

from fastapi import Depends, Header, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.services import account_service
from app.core.config import get_settings
from app.core.exceptions import (
    ConfirmationRequiredError,
    UnauthenticatedError,
    ValidationError,
)
from app.core.security.auth import extract_bearer, require_owner
from app.core.security.principal import Principal, set_current_principal
from app.database.control_db.session import get_control_session
from app.shared.types import Pagination

#: Sesión de Control Database por solicitud.
ControlSessionDep = Annotated[AsyncSession, Depends(get_control_session)]

#: Guardia del token de propietario (ADR-0010).
OwnerGuard = Depends(require_owner)


async def require_account(request: Request, session: ControlSessionDep) -> Principal:
    """Resuelve la identidad efectiva y publica el ``Principal`` (Fase 12).

    Acepta el token de propietario (acceso de administración) o un token de
    sesión de cuenta. Si no hay token de propietario configurado, la petición se
    trata como modo abierto local (coherente con ADR-0010). El aislamiento por
    cuenta se aplica luego en la capa de datos a partir del ``Principal``.
    """
    settings = get_settings()
    token = extract_bearer(request)

    if token:
        if settings.auth_enabled and hmac.compare_digest(token, settings.owner_token):
            principal = Principal(owner_id=None, is_admin=True, via="owner_token")
        elif settings.accounts_enabled:
            owner = await account_service.resolve_session_owner(session, token)
            if owner is None:
                raise UnauthenticatedError(
                    "El token de sesión no es válido o ya caducó",
                    details={"header": "Authorization: Bearer <token>"},
                )
            principal = Principal(
                owner_id=owner.id, is_admin=owner.is_admin, via="account"
            )
        else:
            raise UnauthenticatedError("El token presentado no es válido")
    elif settings.auth_enabled:
        raise UnauthenticatedError(
            "Falta la credencial en la cabecera Authorization",
            details={"header": "Authorization: Bearer <token>"},
        )
    else:
        principal = Principal(owner_id=None, is_admin=True, via="anonymous")

    set_current_principal(principal)
    return principal


#: Guardia de cuenta o propietario para endpoints de uso general (Fase 12).
AccountGuard = Depends(require_account)

#: Identidad efectiva de la petición.
PrincipalDep = Annotated[Principal, Depends(require_account)]


async def require_ai_quota(
    session: ControlSessionDep, principal: PrincipalDep
) -> None:
    """Cuenta la solicitud contra la cuota de IA de la cuenta (Fase 12)."""
    await account_service.enforce_ai_quota(session, principal.owner_id)


#: Guardia de cuota para operaciones facturables (hoy: AI Gateway).
QuotaGuard = Depends(require_ai_quota)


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
    "AccountGuard",
    "ConfirmationDep",
    "ControlSessionDep",
    "IdempotencyKeyDep",
    "OwnerGuard",
    "PaginationDep",
    "PrincipalDep",
    "QuotaGuard",
    "get_pagination",
    "require_account",
    "require_ai_quota",
    "require_confirmation",
    "require_idempotency_key",
]
