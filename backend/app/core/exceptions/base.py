"""Jerarquía de errores de aplicación.

Toda excepción de negocio hereda de :class:`AppError` y declara un
:class:`~app.core.exceptions.codes.ErrorCode` y un código HTTP. El manejador
global convierte cualquier ``AppError`` en el sobre de error documentado.
"""

from __future__ import annotations

from typing import Any

from app.core.exceptions.codes import ErrorCode


class AppError(Exception):
    """Error de aplicación con código estable y estado HTTP."""

    default_code: ErrorCode = ErrorCode.INTERNAL_ERROR
    default_status: int = 500
    default_message: str = "Se produjo un error inesperado"

    def __init__(
        self,
        message: str | None = None,
        *,
        code: ErrorCode | None = None,
        http_status: int | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.message = message or self.default_message
        self.code = code or self.default_code
        self.http_status = http_status or self.default_status
        self.details: dict[str, Any] = details or {}
        super().__init__(self.message)


class ValidationError(AppError):
    default_code = ErrorCode.VALIDATION_ERROR
    default_status = 400
    default_message = "La solicitud contiene datos inválidos"


class NotFoundError(AppError):
    default_code = ErrorCode.NOT_FOUND
    default_status = 404
    default_message = "El recurso solicitado no existe"


class ConflictError(AppError):
    default_code = ErrorCode.VERSION_CONFLICT
    default_status = 409
    default_message = "La operación entra en conflicto con el estado actual"


class VersionConflictError(ConflictError):
    default_code = ErrorCode.VERSION_CONFLICT
    default_message = "El recurso fue modificado por otra operación"


class DuplicateResourceError(ConflictError):
    default_code = ErrorCode.DUPLICATE_RESOURCE
    default_message = "Ya existe un recurso con esos datos"


class ConfirmationRequiredError(ConflictError):
    default_code = ErrorCode.CONFIRMATION_REQUIRED
    default_message = "La operación es destructiva y requiere confirmación explícita"


class InvalidStateTransitionError(ConflictError):
    default_code = ErrorCode.INVALID_STATE_TRANSITION
    default_message = "La transición de estado solicitada no está permitida"


class NodeHasStoriesError(ConflictError):
    default_code = ErrorCode.NODE_HAS_STORIES
    default_message = (
        "El nodo contiene Historias asignadas; reasígnalas antes de eliminarlo"
    )


class UnauthenticatedError(AppError):
    default_code = ErrorCode.UNAUTHENTICATED
    default_status = 401
    default_message = "Se requiere autenticación"


class ForbiddenError(AppError):
    default_code = ErrorCode.FORBIDDEN
    default_status = 403
    default_message = "La operación no está permitida"


class NodeValidationFailedError(AppError):
    default_code = ErrorCode.NODE_VALIDATION_FAILED
    default_status = 422
    default_message = "El nodo no supera las comprobaciones requeridas"


class NodeConnectionError(AppError):
    default_code = ErrorCode.NODE_CONNECTION_ERROR
    default_status = 502
    default_message = "No se pudo establecer conexión con el nodo de almacenamiento"


class NodeUnavailableError(AppError):
    default_code = ErrorCode.NODE_UNAVAILABLE
    default_status = 503
    default_message = "El nodo de almacenamiento no está disponible"


class NodeCapacityExceededError(AppError):
    default_code = ErrorCode.NODE_CAPACITY_EXCEEDED
    default_status = 507
    default_message = "El nodo de almacenamiento alcanzó su capacidad"


class NoNodeAvailableError(AppError):
    default_code = ErrorCode.NO_NODE_AVAILABLE
    default_status = 503
    default_message = "No hay ningún nodo activo con capacidad disponible"


class ControlDatabaseUnavailableError(AppError):
    default_code = ErrorCode.CONTROL_DB_UNAVAILABLE
    default_status = 503
    default_message = "La base de datos de control no está disponible"


class AssignmentNotFoundError(NotFoundError):
    default_code = ErrorCode.ASSIGNMENT_NOT_FOUND
    default_message = "La Historia no tiene asignación de almacenamiento"


class PersistenceNotConfirmedError(AppError):
    default_code = ErrorCode.PERSISTENCE_NOT_CONFIRMED
    default_status = 503
    default_message = (
        "No se pudo confirmar la persistencia en el nodo de almacenamiento"
    )


class ConfigurationError(AppError):
    default_code = ErrorCode.CONFIGURATION_ERROR
    default_status = 500
    default_message = "La configuración del sistema es inválida o incompleta"


class ModelNotConfiguredError(AppError):
    """No hay ningún modelo activo seleccionable para atender la solicitud."""

    default_code = ErrorCode.MODEL_NOT_CONFIGURED
    default_status = 503
    default_message = "No hay ningún modelo de IA activo configurado"


class ModelUnavailableError(AppError):
    """El proveedor del modelo no está disponible."""

    default_code = ErrorCode.MODEL_UNAVAILABLE
    default_status = 503
    default_message = "El modelo de IA no está disponible"


class ModelTimeoutError(AppError):
    """El proveedor no respondió dentro del tiempo configurado."""

    default_code = ErrorCode.MODEL_TIMEOUT
    default_status = 504
    default_message = "El modelo de IA no respondió dentro del tiempo configurado"


class ModelRequestError(AppError):
    """El proveedor rechazó o falló al atender la solicitud."""

    default_code = ErrorCode.MODEL_REQUEST_FAILED
    default_status = 502
    default_message = "El proveedor del modelo devolvió un error"


class ModelAuthError(ModelRequestError):
    """El proveedor rechazó la credencial configurada."""

    default_code = ErrorCode.MODEL_AUTH_ERROR
    default_message = "El proveedor rechazó la credencial configurada"


class RemoteConsentRequiredError(AppError):
    """Se requiere autorización explícita antes de enviar contenido a un proveedor remoto."""

    default_code = ErrorCode.REMOTE_CONSENT_REQUIRED
    default_status = 403
    default_message = (
        "Se requiere autorización explícita antes de enviar contenido a un proveedor remoto"
    )


class RemoteDisabledError(AppError):
    """Las conexiones remotas están desactivadas a nivel de aplicación."""

    default_code = ErrorCode.REMOTE_DISABLED
    default_status = 403
    default_message = "Las conexiones a proveedores remotos están desactivadas"


class QuotaExceededError(AppError):
    """La cuenta agotó su cuota de uso para el periodo vigente (Fase 12)."""

    default_code = ErrorCode.QUOTA_EXCEEDED
    default_status = 429
    default_message = "Se alcanzó el límite de uso de su cuenta para este periodo"


class InternalError(AppError):
    default_code = ErrorCode.INTERNAL_ERROR
    default_status = 500
    default_message = "Se produjo un error inesperado"
