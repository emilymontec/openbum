"""Identidad efectiva de una petición (Fase 12).

Los routers resuelven la identidad con la dependencia :func:`require_account`,
que publica un :class:`Principal` en una variable de contexto. Así, el
aislamiento por cuenta (búsqueda en el catálogo y acceso a una Historia) puede
aplicarse en un único punto sin propagar parámetros por toda la capa de datos.
"""

from __future__ import annotations

import uuid
from contextvars import ContextVar, Token
from dataclasses import dataclass
from typing import Literal

#: Vía por la que se autenticó la petición.
PrincipalVia = Literal["account", "owner_token", "anonymous"]


@dataclass(frozen=True, slots=True)
class Principal:
    """Identidad resuelta para una petición."""

    #: Cuenta autenticada; ``None`` si es el propietario por token o modo abierto.
    owner_id: uuid.UUID | None
    #: ``True`` para el propietario por token y para el modo abierto local.
    is_admin: bool
    via: PrincipalVia

    @property
    def scoped_to_account(self) -> bool:
        """Indica si la petición debe limitarse a los datos de una cuenta."""
        return self.owner_id is not None


_current: ContextVar[Principal | None] = ContextVar("openbum_principal", default=None)


def set_current_principal(principal: Principal) -> Token[Principal | None]:
    """Publica el principal de la petición en la variable de contexto."""
    return _current.set(principal)


def reset_current_principal(token: Token[Principal | None]) -> None:
    """Restaura el valor previo de la variable de contexto."""
    _current.reset(token)


def get_current_principal() -> Principal | None:
    """Devuelve el principal actual, o ``None`` si aún no se resolvió."""
    return _current.get()


__all__ = [
    "Principal",
    "PrincipalVia",
    "get_current_principal",
    "reset_current_principal",
    "set_current_principal",
]
