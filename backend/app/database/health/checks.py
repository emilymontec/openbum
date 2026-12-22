"""Comprobaciones de conectividad, permisos y salud de los nodos.

Las sondas usan motores efímeros (``NullPool``) para no contaminar la caché de
motores con nodos mal configurados. Nunca devuelven credenciales.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.core.exceptions.codes import ErrorCode

_WRITE_PROBE = "CREATE TEMP TABLE openbum_probe (value integer) ON COMMIT DROP"
_CREATE_SCHEMA_PROBE = "SELECT has_schema_privilege(current_user, 'public', 'CREATE')"


@dataclass(slots=True)
class ConnectionProbe:
    """Resultado de una comprobación de conexión y permisos."""

    ok: bool
    latency_ms: int | None = None
    server_version: str | None = None
    can_create_schema: bool = False
    can_read_write: bool = False
    error_code: str | None = None
    error_message: str | None = None
    details: dict[str, Any] = field(default_factory=dict)


def probe_engine(url: str, connect_args: dict[str, Any] | None = None) -> Any:
    """Motor efímero (``NullPool``) para sondas y mediciones puntuales."""
    settings = get_settings()
    args: dict[str, Any] = {
        "timeout": settings.db_connect_timeout,
        "command_timeout": settings.db_statement_timeout,
    }
    args.update(connect_args or {})
    return create_async_engine(url, poolclass=NullPool, connect_args=args, echo=False)


def _match_error(exc: Exception) -> tuple[str, str]:
    """Traduce una excepción de conexión a un código estable y un mensaje."""
    name = type(exc).__name__.lower()
    message = str(exc).strip() or "Error de conexión desconocido"
    if "auth" in name or "password" in message.lower() or "authentication" in message.lower():
        return ErrorCode.NODE_VALIDATION_FAILED.value, message
    if "timeout" in name or "timeout" in message.lower() or "timed out" in message.lower():
        return ErrorCode.NODE_UNAVAILABLE.value, message
    if "does not exist" in message.lower() or "database" in message.lower():
        return ErrorCode.NODE_VALIDATION_FAILED.value, message
    return ErrorCode.NODE_CONNECTION_ERROR.value, message


async def probe_connection(url: str, connect_args: dict[str, Any] | None = None) -> ConnectionProbe:
    """Comprueba conectividad, permisos y capacidad de escritura del nodo."""
    engine = probe_engine(url, connect_args or {})
    started = time.perf_counter()
    try:
        async with engine.connect() as connection:
            latency_ms = int((time.perf_counter() - started) * 1000)
            server_version = (await connection.execute(text("SHOW server_version"))).scalar_one()
            can_create_schema = bool(
                (await connection.execute(text(_CREATE_SCHEMA_PROBE))).scalar_one()
            )
            can_read_write = False
            try:
                async with connection.begin_nested():
                    await connection.execute(text(_WRITE_PROBE))
                can_read_write = True
            except Exception as exc:
                can_read_write = False
                details = {"write_probe_error": str(exc)[:200]}
                return ConnectionProbe(
                    ok=True,
                    latency_ms=latency_ms,
                    server_version=str(server_version),
                    can_create_schema=can_create_schema,
                    can_read_write=False,
                    details=details,
                )
        return ConnectionProbe(
            ok=True,
            latency_ms=latency_ms,
            server_version=str(server_version),
            can_create_schema=can_create_schema,
            can_read_write=can_read_write,
        )
    except Exception as exc:
        code, message = _match_error(exc)
        return ConnectionProbe(
            ok=False,
            latency_ms=None,
            server_version=None,
            error_code=code,
            error_message=message,
        )
    finally:
        await engine.dispose()


async def probe_latency(
    url: str, connect_args: dict[str, Any] | None = None
) -> tuple[bool, int | None]:
    """Sonda ligera (sin comprobación de permisos) para salud y latidos."""
    engine = probe_engine(url, connect_args or {})
    started = time.perf_counter()
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
        return True, int((time.perf_counter() - started) * 1000)
    except Exception:
        return False, None
    finally:
        await engine.dispose()


__all__ = ["ConnectionProbe", "probe_connection", "probe_engine", "probe_latency"]
