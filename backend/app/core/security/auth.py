"""Control de acceso por token de propietario (ADR-0010, ADR-0022).

El token de propietario protege las operaciones de administración y convive con
las cuentas de usuario introducidas en la Fase 12. Si ``OPENBUM_OWNER_TOKEN``
está vacío, la autenticación por token queda desactivada y solo es aceptable
mientras el servicio escuche en loopback (se avisa al arrancar).
"""

from __future__ import annotations

import hmac

from fastapi import Request

from app.core.config import get_settings
from app.core.exceptions import UnauthenticatedError


def extract_bearer(request: Request) -> str:
    """Extrae el token de ``Authorization: Bearer <token>`` (cadena vacía si no hay)."""
    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer":
        return ""
    return token.strip()


#: Alias retrocompatible del extractor de token.
_extract_bearer = extract_bearer


async def require_owner(request: Request) -> None:
    """Dependencia de FastAPI: exige el token del propietario si está activo."""
    settings = get_settings()
    if not settings.auth_enabled:
        return
    token = extract_bearer(request)
    if not token:
        raise UnauthenticatedError(
            "Falta el token de propietario en la cabecera Authorization",
            details={"header": "Authorization: Bearer <token>"},
        )
    if not hmac.compare_digest(token, settings.owner_token):
        raise UnauthenticatedError("El token de propietario no es válido")
