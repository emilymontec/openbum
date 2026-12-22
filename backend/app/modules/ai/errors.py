"""Errores normalizados del AI Gateway.

Cada adaptador traduce los fallos de su proveedor a uno de estos errores, de
modo que el Gateway decide reintentos y el resto de la aplicación trabaja con
códigos estables (``docs/api/contratos-api.md`` §2).
"""

from __future__ import annotations

from typing import Any

from app.core.exceptions import ErrorCode


class AdapterError(Exception):
    """Error de un adaptador de proveedor de IA.

    ``transient`` indica si conviene reintentar (fallos de red o límite de tasa)
    y ``code`` el código de error de aplicación con el que se responde.
    """

    code: ErrorCode = ErrorCode.MODEL_REQUEST_FAILED
    transient: bool = False

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        self.message = message
        self.details: dict[str, Any] = details or {}
        super().__init__(message)


class AdapterConnectionError(AdapterError):
    """No se pudo establecer conexión con el proveedor."""

    code = ErrorCode.MODEL_UNAVAILABLE
    transient = True


class AdapterTimeoutError(AdapterError):
    """El proveedor no respondió dentro del tiempo configurado."""

    code = ErrorCode.MODEL_TIMEOUT
    transient = True


class AdapterAuthError(AdapterError):
    """El proveedor rechazó la credencial configurada."""

    code = ErrorCode.MODEL_AUTH_ERROR
    transient = False


class AdapterRequestError(AdapterError):
    """El proveedor rechazó o no pudo atender la solicitud."""

    code = ErrorCode.MODEL_REQUEST_FAILED
    transient = False


__all__ = [
    "AdapterAuthError",
    "AdapterConnectionError",
    "AdapterError",
    "AdapterRequestError",
    "AdapterTimeoutError",
]
