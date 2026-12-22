"""Motor y sesión asíncronos de la Control Database.

Un único motor por proceso. La sesión no confirma automáticamente: los servicios
deciden cuándo hacer ``commit`` para poder registrar operaciones pendientes antes
de tocar los nodos (ADR-0008).
"""

from __future__ import annotations

import time
from collections.abc import AsyncIterator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import Settings, get_settings

_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def _build_engine(settings: Settings) -> AsyncEngine:
    connect_args: dict[str, object] = {
        "timeout": settings.db_connect_timeout,
        "command_timeout": settings.db_statement_timeout,
    }
    return create_async_engine(
        settings.control_database_url,
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_timeout=settings.db_pool_timeout,
        pool_recycle=settings.db_pool_recycle,
        pool_pre_ping=True,
        connect_args=connect_args,
        echo=False,
    )


def get_control_engine() -> AsyncEngine:
    """Devuelve el motor de la Control Database, creándolo si es necesario."""
    global _engine
    if _engine is None:
        _engine = _build_engine(get_settings())
    return _engine


def get_control_session_factory() -> async_sessionmaker[AsyncSession]:
    """Devuelve la fábrica de sesiones de la Control Database."""
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(
            bind=get_control_engine(), expire_on_commit=False, autoflush=False
        )
    return _session_factory


async def get_control_session() -> AsyncIterator[AsyncSession]:
    """Dependencia de FastAPI: sesión de Control Database por solicitud."""
    factory = get_control_session_factory()
    async with factory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise


async def ping_control_database() -> tuple[bool, int | None]:
    """Comprueba la Control Database. Devuelve ``(ok, latencia_ms)``."""
    try:
        engine = get_control_engine()
        started = time.perf_counter()
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
        latency = int((time.perf_counter() - started) * 1000)
        return True, latency
    except Exception:
        return False, None


async def dispose_control_database() -> None:
    """Libera el motor de la Control Database al detener el servicio."""
    global _engine, _session_factory
    if _engine is not None:
        await _engine.dispose()
        _engine = None
        _session_factory = None


def reset_control_database() -> None:
    """Descarta el motor cacheado sin esperar (usado en pruebas)."""
    global _engine, _session_factory
    _engine = None
    _session_factory = None


__all__ = [
    "dispose_control_database",
    "get_control_engine",
    "get_control_session",
    "get_control_session_factory",
    "ping_control_database",
    "reset_control_database",
]
