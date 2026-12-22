"""Inicialización y verificación del esquema de los Storage Nodes.

Cada nodo tiene su propio conjunto de revisiones Alembic (``migrations/node``,
ADR-0004). Este módulo comprueba la revisión aplicada y ejecuta las migraciones
necesarias al dar de alta un nodo (``POST /nodes/{id}/setup``).
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any

from alembic.script import ScriptDirectory
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.database.migrations import MigrationKind, build_config, run_migrations

_VERSION_TABLE_QUERY = text("SELECT version_num FROM alembic_version LIMIT 1")


@dataclass(slots=True)
class SchemaSetupResult:
    """Resultado de inicializar el esquema de un nodo."""

    schema_version: str | None
    applied_revisions: list[str] = field(default_factory=list)
    already_up_to_date: bool = False


def head_revision(kind: MigrationKind) -> str | None:
    """Revisión cabeza del conjunto de migraciones indicado."""
    script = ScriptDirectory.from_config(build_config(kind, ""))
    return script.get_current_head()


def _ephemeral_engine(url: str, connect_args: dict[str, Any] | None = None) -> AsyncEngine:
    settings = get_settings()
    args: dict[str, Any] = {
        "timeout": settings.db_connect_timeout,
        "command_timeout": settings.db_statement_timeout,
    }
    args.update(connect_args or {})
    return create_async_engine(url, poolclass=NullPool, connect_args=args, echo=False)


async def read_schema_version(
    url: str, connect_args: dict[str, Any] | None = None
) -> str | None:
    """Revisión de esquema aplicada en el nodo, o ``None`` si no está inicializado."""
    engine = _ephemeral_engine(url, connect_args)
    try:
        async with engine.connect() as connection:
            result = await connection.execute(_VERSION_TABLE_QUERY)
            return result.scalar_one_or_none()
    except Exception:
        return None
    finally:
        await engine.dispose()


async def ensure_node_schema(
    url: str, connect_args: dict[str, Any] | None = None
) -> SchemaSetupResult:
    """Aplica las migraciones del esquema narrativo y devuelve el resultado."""
    before = await read_schema_version(url, connect_args)
    head = head_revision("node")
    already_up_to_date = before is not None and head is not None and before == head
    if not already_up_to_date:
        # ``command.upgrade`` es síncrono: se ejecuta fuera del bucle de eventos.
        await asyncio.to_thread(run_migrations, "node", url)
    after = await read_schema_version(url, connect_args)
    applied: list[str] = []
    if after is not None and after != before:
        applied.append(after)
    return SchemaSetupResult(
        schema_version=after,
        applied_revisions=applied,
        already_up_to_date=already_up_to_date,
    )


__all__ = [
    "SchemaSetupResult",
    "ensure_node_schema",
    "head_revision",
    "read_schema_version",
]
