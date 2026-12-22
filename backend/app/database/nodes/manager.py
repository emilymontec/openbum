"""Gestión de motores y conexiones a Storage Nodes.

Un motor asíncrono por nodo, creado bajo demanda y cacheado (RF-01.9). Los
módulos narrativos nunca construyen motores: siempre pasan por el Storage Router,
que a su vez usa esta capa.
"""

from __future__ import annotations

import contextlib
from collections.abc import AsyncIterator, Iterator
from typing import Any
from urllib.parse import quote

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import Settings, get_settings
from app.core.security.crypto import get_cipher

_engines: dict[str, AsyncEngine] = {}
_factories: dict[str, async_sessionmaker[AsyncSession]] = {}


def build_node_url(
    *,
    host: str,
    port: int,
    database_name: str,
    username: str,
    password: str,
) -> str:
    """Construye un DSN ``postgresql+asyncpg`` con credenciales escapadas."""
    user = quote(username, safe="")
    pwd = quote(password, safe="")
    return f"postgresql+asyncpg://{user}:{pwd}@{host}:{port}/{database_name}"


def ssl_connect_args(ssl_mode: str) -> dict[str, Any]:
    """Traduce ``ssl_mode`` a los argumentos aceptados por asyncpg.

    ``prefer`` (valor por defecto) deja que asyncpg negocie TLS y recurra a texto
    plano si no está disponible, comportamiento adecuado para desarrollo local.
    """
    mode = (ssl_mode or "prefer").strip().lower()
    if mode in {"disable", "allow"}:
        return {"ssl": False}
    if mode == "prefer":
        return {}
    return {"ssl": True}


def resolve_node_connection(
    *,
    host: str,
    port: int,
    database_name: str,
    username: str,
    password_encrypted: str,
    ssl_mode: str,
) -> tuple[str, dict[str, Any]]:
    """Devuelve ``(url, connect_args)`` descifrando la credencial del nodo."""
    password = get_cipher().decrypt(password_encrypted)
    url = build_node_url(
        host=host,
        port=port,
        database_name=database_name,
        username=username,
        password=password,
    )
    return url, ssl_connect_args(ssl_mode)


def _pool_limits(settings: Settings, *, pool_size: int, max_connections: int) -> tuple[int, int]:
    """Ajusta el pool al límite de conexiones declarado por el nodo."""
    effective_pool = max(1, min(pool_size, max_connections))
    overflow = max(0, max_connections - effective_pool)
    return effective_pool, overflow


def get_node_engine(
    node_key: str,
    url: str,
    *,
    connect_args: dict[str, Any] | None = None,
    pool_size: int = 5,
    max_connections: int = 20,
) -> AsyncEngine:
    """Devuelve el motor cacheado del nodo, creándolo si no existe."""
    engine = _engines.get(node_key)
    if engine is not None:
        return engine
    settings = get_settings()
    effective_pool, overflow = _pool_limits(
        settings, pool_size=pool_size, max_connections=max_connections
    )
    base_args: dict[str, Any] = {
        "timeout": settings.db_connect_timeout,
        "command_timeout": settings.db_statement_timeout,
    }
    base_args.update(connect_args or {})
    engine = create_async_engine(
        url,
        pool_size=effective_pool,
        max_overflow=overflow,
        pool_timeout=settings.db_pool_timeout,
        pool_recycle=settings.db_pool_recycle,
        pool_pre_ping=True,
        connect_args=base_args,
        echo=False,
    )
    _engines[node_key] = engine
    return engine


def get_node_session_factory(
    node_key: str,
    url: str,
    *,
    connect_args: dict[str, Any] | None = None,
    pool_size: int = 5,
    max_connections: int = 20,
) -> async_sessionmaker[AsyncSession]:
    """Fábrica de sesiones del nodo, cacheada junto al motor."""
    factory = _factories.get(node_key)
    if factory is not None:
        return factory
    engine = get_node_engine(
        node_key,
        url,
        connect_args=connect_args,
        pool_size=pool_size,
        max_connections=max_connections,
    )
    factory = async_sessionmaker(bind=engine, expire_on_commit=False, autoflush=False)
    _factories[node_key] = factory
    return factory


@contextlib.asynccontextmanager
async def open_node_session(
    node_key: str,
    url: str,
    *,
    connect_args: dict[str, Any] | None = None,
    pool_size: int = 5,
    max_connections: int = 20,
) -> AsyncIterator[AsyncSession]:
    """Abre una sesión contra un nodo y la cierra al salir del contexto."""
    factory = get_node_session_factory(
        node_key,
        url,
        connect_args=connect_args,
        pool_size=pool_size,
        max_connections=max_connections,
    )
    session = factory()
    try:
        yield session
    finally:
        await session.close()


async def invalidate_node_engine(node_key: str) -> None:
    """Descarta el motor de un nodo (por ejemplo, al cambiar su conexión)."""
    _factories.pop(node_key, None)
    engine = _engines.pop(node_key, None)
    if engine is not None:
        await engine.dispose()


async def dispose_node_engines() -> None:
    """Libera todos los motores de nodo al detener el servicio."""
    for engine in _engines.values():
        await engine.dispose()
    _engines.clear()
    _factories.clear()


def iter_cached_node_keys() -> Iterator[str]:
    """Claves de los motores de nodo actualmente cacheados."""
    return iter(_engines.keys())


def reset_node_engines() -> None:
    """Descarta las referencias cacheadas sin esperar (usado en pruebas)."""
    _engines.clear()
    _factories.clear()


__all__ = [
    "build_node_url",
    "dispose_node_engines",
    "get_node_engine",
    "get_node_session_factory",
    "invalidate_node_engine",
    "iter_cached_node_keys",
    "open_node_session",
    "reset_node_engines",
    "resolve_node_connection",
    "ssl_connect_args",
]
