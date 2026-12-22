"""Manejadores globales de errores.

Convierten cualquier excepción en el sobre de error documentado en
``docs/api/contratos-api.md`` §2, sin exponer trazas internas.
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.exceptions.base import AppError, DuplicateResourceError
from app.core.exceptions.codes import ErrorCode
from app.core.security.redaction import redact_mapping

logger = logging.getLogger("openbum.errors")

_STATUS_TO_CODE: dict[int, ErrorCode] = {
    400: ErrorCode.VALIDATION_ERROR,
    401: ErrorCode.UNAUTHENTICATED,
    403: ErrorCode.FORBIDDEN,
    404: ErrorCode.NOT_FOUND,
    409: ErrorCode.VERSION_CONFLICT,
    422: ErrorCode.VALIDATION_ERROR,
}


def _request_id(request: Request) -> str:
    """Identificador de correlación de la solicitud."""
    value = getattr(request.state, "request_id", None)
    if isinstance(value, str) and value:
        return value
    return ""


def build_error_payload(
    code: ErrorCode,
    message: str,
    *,
    request_id: str,
    details: dict[str, object] | None = None,
) -> dict[str, object]:
    """Construye el cuerpo de error normalizado."""
    return {
        "error": {
            "code": code.value,
            "message": message,
            "details": details or {},
            "request_id": request_id,
        }
    }


def _json_error(
    request: Request,
    *,
    status_code: int,
    code: ErrorCode,
    message: str,
    details: dict[str, object] | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=build_error_payload(
            code, message, request_id=_request_id(request), details=details
        ),
    )


async def _handle_app_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, AppError)
    if exc.http_status >= 500:
        logger.error(
            "Error de aplicación",
            extra={
                "error_code": exc.code.value,
                "request_id": _request_id(request),
                "path": request.url.path,
            },
            exc_info=exc,
        )
    return _json_error(
        request,
        status_code=exc.http_status,
        code=exc.code,
        message=exc.message,
        details=dict(exc.details),
    )


async def _handle_validation_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    fields = [
        {
            "location": ".".join(str(part) for part in error.get("loc", ())),
            "message": str(error.get("msg", "")),
            "type": str(error.get("type", "")),
        }
        for error in exc.errors()
    ]
    return _json_error(
        request,
        status_code=400,
        code=ErrorCode.VALIDATION_ERROR,
        message="La solicitud contiene datos inválidos",
        details={"fields": fields},
    )


async def _handle_http_exception(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, StarletteHTTPException)
    code = _STATUS_TO_CODE.get(exc.status_code, ErrorCode.INTERNAL_ERROR)
    detail = exc.detail if isinstance(exc.detail, str) else ""
    return _json_error(
        request,
        status_code=exc.status_code,
        code=code,
        message=detail or code.value,
    )


async def _handle_integrity_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, IntegrityError)
    logger.warning(
        "Violación de integridad en la base de datos",
        extra={"request_id": _request_id(request), "path": request.url.path},
    )
    error = DuplicateResourceError()
    return _json_error(
        request,
        status_code=error.http_status,
        code=error.code,
        message=error.message,
    )


async def _handle_sqlalchemy_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, SQLAlchemyError)
    logger.error(
        "Error de base de datos no controlado",
        extra={"request_id": _request_id(request), "path": request.url.path},
        exc_info=exc,
    )
    return _json_error(
        request,
        status_code=500,
        code=ErrorCode.INTERNAL_ERROR,
        message="Se produjo un error al acceder a los datos",
    )


async def _handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    logger.error(
        "Error inesperado",
        extra={
            "request_id": _request_id(request),
            "path": request.url.path,
            "error_type": type(exc).__name__,
            "error_detail": redact_mapping({"detail": str(exc)}),
        },
        exc_info=exc,
    )
    return _json_error(
        request,
        status_code=500,
        code=ErrorCode.INTERNAL_ERROR,
        message="Se produjo un error inesperado",
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Registra los manejadores globales de errores en la aplicación."""
    app.add_exception_handler(AppError, _handle_app_error)
    app.add_exception_handler(RequestValidationError, _handle_validation_error)
    app.add_exception_handler(StarletteHTTPException, _handle_http_exception)
    app.add_exception_handler(IntegrityError, _handle_integrity_error)
    app.add_exception_handler(SQLAlchemyError, _handle_sqlalchemy_error)
    app.add_exception_handler(Exception, _handle_unexpected_error)


__all__ = ["build_error_payload", "register_exception_handlers"]
