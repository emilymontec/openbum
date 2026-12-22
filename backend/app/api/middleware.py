"""Middleware HTTP de correlación y límites de solicitud.

``RequestContextMiddleware`` asigna (o reutiliza) un ``X-Request-Id`` por
solicitud, lo expone en ``request.state.request_id`` para los manejadores de
error y lo devuelve en la respuesta. ``BodySizeLimitMiddleware`` rechaza
solicitudes cuyo cuerpo supere el límite configurado. Ambos son la base de
trazabilidad y de protección del sobre de error (contrato §2).
"""

from __future__ import annotations

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp

from app.core.exceptions import ErrorCode, build_error_payload
from app.shared.utils import new_uuid

REQUEST_ID_HEADER = "X-Request-Id"


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Añade un identificador de correlación a cada solicitud y respuesta."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        incoming = request.headers.get(REQUEST_ID_HEADER, "").strip()
        request_id = incoming or str(new_uuid())
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers[REQUEST_ID_HEADER] = request_id
        return response


class BodySizeLimitMiddleware(BaseHTTPMiddleware):
    """Rechaza solicitudes cuyo ``Content-Length`` supere el máximo permitido.

    Se comprueba antes de que la ruta consuma el cuerpo. Las solicitudes sin
    ``Content-Length`` (por ejemplo, con transferencia por fragmentos) no se
    bloquean aquí; el límite real lo aplica el servidor ASGI.
    """

    def __init__(self, app: ASGIApp, max_body_bytes: int) -> None:
        super().__init__(app)
        self._max_body_bytes = max_body_bytes

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if self._max_body_bytes > 0:
            raw_length = request.headers.get("content-length")
            if (
                raw_length is not None
                and raw_length.isdigit()
                and int(raw_length) > self._max_body_bytes
            ):
                return self._too_large(request)
        return await call_next(request)

    def _too_large(self, request: Request) -> JSONResponse:
        request_id = getattr(request.state, "request_id", "") or ""
        payload = build_error_payload(
            ErrorCode.PAYLOAD_TOO_LARGE,
            "El cuerpo de la solicitud supera el tamaño permitido",
            request_id=request_id,
            details={"max_bytes": self._max_body_bytes},
        )
        return JSONResponse(status_code=413, content=payload)


__all__ = [
    "REQUEST_ID_HEADER",
    "BodySizeLimitMiddleware",
    "RequestContextMiddleware",
]
