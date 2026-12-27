"""Repositorios de la Control Database.

Toda consulta de metadatos de infraestructura pasa por aquí. Los repositorios no
deciden ubicaciones ni abren conexiones: solo leen y escriben en la Control
Database a través de la sesión recibida.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.control_db.models import (
    AppSetting,
    AuditLogEntry,
    NodeHealthCheck,
    PendingOperation,
    RoutingConfig,
    StoryAssignment,
    StoryCatalogEntry,
)
from app.shared.utils import utc_now

# ---------------------------------------------------------------------------
# Catálogo de Historias
# ---------------------------------------------------------------------------

_CATALOG_SORT: dict[str, Any] = {
    "created_at": StoryCatalogEntry.created_at,
    "updated_at": StoryCatalogEntry.updated_at,
    "title": StoryCatalogEntry.title,
    "status": StoryCatalogEntry.status,
}


def _apply_sort(
    statement: Select[Any],
    sort: str | None,
    allowed: dict[str, Any],
    default_column: Any,
) -> Select[Any]:
    """Aplica orden por columna permitida (prefijo ``-`` para descendente)."""
    if not sort:
        return statement.order_by(default_column.desc())
    descending = sort.startswith("-")
    field = sort[1:] if descending else sort
    column = allowed.get(field)
    if column is None:
        return statement.order_by(default_column.desc())
    return statement.order_by(column.desc() if descending else column.asc())


async def get_catalog_entry(
    session: AsyncSession, story_id: uuid.UUID
) -> StoryCatalogEntry | None:
    """Catálogo de una Historia o ``None``."""
    return await session.get(StoryCatalogEntry, story_id)


async def get_catalog_by_idempotency_key(
    session: AsyncSession, idempotency_key: str
) -> StoryCatalogEntry | None:
    """Entrada de catálogo creada con la clave de idempotencia indicada."""
    result = await session.execute(
        select(StoryCatalogEntry).where(StoryCatalogEntry.idempotency_key == idempotency_key)
    )
    return result.scalar_one_or_none()


async def add_catalog_entry(
    session: AsyncSession, entry: StoryCatalogEntry
) -> StoryCatalogEntry:
    """Registra una Historia en el catálogo."""
    session.add(entry)
    await session.flush()
    return entry


async def list_catalog_entries(
    session: AsyncSession,
    *,
    status: str | None = None,
    node_id: uuid.UUID | None = None,
    query: str | None = None,
    owner_id: uuid.UUID | None = None,
    limit: int = 50,
    offset: int = 0,
    sort: str | None = None,
) -> tuple[list[StoryCatalogEntry], int]:
    """Lista Historias del catálogo con filtros opcionales.

    ``owner_id`` limita el resultado a las Historias de una cuenta (Fase 12);
    ``None`` no filtra (propietario por token o modo abierto local).
    """
    statement = select(StoryCatalogEntry)
    if owner_id is not None:
        statement = statement.where(StoryCatalogEntry.owner_id == owner_id)
    if node_id is not None:
        statement = statement.join(
            StoryAssignment, StoryAssignment.story_id == StoryCatalogEntry.story_id
        ).where(StoryAssignment.node_id == node_id)
    if status is not None:
        statement = statement.where(StoryCatalogEntry.status == status)
    if query:
        statement = statement.where(StoryCatalogEntry.title.ilike(f"%{query}%"))

    count_result = await session.execute(
        select(func.count()).select_from(statement.subquery())
    )
    total = int(count_result.scalar_one())

    statement = _apply_sort(statement, sort, _CATALOG_SORT, StoryCatalogEntry.created_at)
    result = await session.execute(statement.limit(limit).offset(offset))
    return list(result.scalars().all()), total


async def delete_catalog_entry(session: AsyncSession, entry: StoryCatalogEntry) -> None:
    """Elimina una entrada del catálogo."""
    await session.delete(entry)


# ---------------------------------------------------------------------------
# Asignaciones de Historia
# ---------------------------------------------------------------------------


async def get_assignment(
    session: AsyncSession, story_id: uuid.UUID
) -> StoryAssignment | None:
    """Asignación de almacenamiento de una Historia."""
    return await session.get(StoryAssignment, story_id)


async def add_assignment(
    session: AsyncSession, assignment: StoryAssignment
) -> StoryAssignment:
    """Registra la ubicación principal de una Historia."""
    session.add(assignment)
    await session.flush()
    return assignment


async def list_assignments(
    session: AsyncSession, *, limit: int = 50, offset: int = 0
) -> tuple[list[StoryAssignment], int]:
    """Lista todas las asignaciones."""
    count_result = await session.execute(select(func.count()).select_from(StoryAssignment))
    total = int(count_result.scalar_one())
    result = await session.execute(
        select(StoryAssignment)
        .order_by(StoryAssignment.assigned_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(result.scalars().all()), total


async def list_assignments_by_stories(
    session: AsyncSession, story_ids: Sequence[uuid.UUID]
) -> dict[uuid.UUID, StoryAssignment]:
    """Asignaciones de un conjunto de Historias, indexadas por ``story_id``."""
    if not story_ids:
        return {}
    result = await session.execute(
        select(StoryAssignment).where(StoryAssignment.story_id.in_(list(story_ids)))
    )
    return {assignment.story_id: assignment for assignment in result.scalars().all()}


async def list_assignments_for_node(
    session: AsyncSession, node_id: uuid.UUID, *, limit: int = 50, offset: int = 0
) -> tuple[list[StoryAssignment], int]:
    """Asignaciones alojadas en un nodo."""
    base = select(StoryAssignment).where(StoryAssignment.node_id == node_id)
    count_result = await session.execute(select(func.count()).select_from(base.subquery()))
    total = int(count_result.scalar_one())
    result = await session.execute(
        base.order_by(StoryAssignment.assigned_at.desc()).limit(limit).offset(offset)
    )
    return list(result.scalars().all()), total


async def count_assignments_for_node(session: AsyncSession, node_id: uuid.UUID) -> int:
    """Número de Historias asignadas a un nodo."""
    result = await session.execute(
        select(func.count()).select_from(StoryAssignment).where(StoryAssignment.node_id == node_id)
    )
    return int(result.scalar_one())


async def delete_assignment(session: AsyncSession, assignment: StoryAssignment) -> None:
    """Elimina la asignación de una Historia."""
    await session.delete(assignment)


# ---------------------------------------------------------------------------
# Comprobaciones de salud
# ---------------------------------------------------------------------------


async def add_health_check(session: AsyncSession, check: NodeHealthCheck) -> NodeHealthCheck:
    """Persiste el resultado de una comprobación de salud."""
    session.add(check)
    await session.flush()
    return check


async def list_health_checks(
    session: AsyncSession, node_id: uuid.UUID, *, limit: int = 50, offset: int = 0
) -> tuple[list[NodeHealthCheck], int]:
    """Historial de comprobaciones de un nodo, más reciente primero."""
    base = select(NodeHealthCheck).where(NodeHealthCheck.node_id == node_id)
    count_result = await session.execute(select(func.count()).select_from(base.subquery()))
    total = int(count_result.scalar_one())
    result = await session.execute(
        base.order_by(NodeHealthCheck.checked_at.desc()).limit(limit).offset(offset)
    )
    return list(result.scalars().all()), total


# ---------------------------------------------------------------------------
# Configuración de enrutamiento
# ---------------------------------------------------------------------------


async def get_routing_config(session: AsyncSession) -> RoutingConfig | None:
    """Fila única de configuración de enrutamiento."""
    result = await session.execute(select(RoutingConfig).limit(1))
    return result.scalar_one_or_none()


async def add_routing_config(session: AsyncSession, config: RoutingConfig) -> RoutingConfig:
    """Crea la fila de configuración de enrutamiento."""
    session.add(config)
    await session.flush()
    return config


# ---------------------------------------------------------------------------
# Ajustes de aplicación
# ---------------------------------------------------------------------------


async def list_app_settings(session: AsyncSession) -> list[AppSetting]:
    """Todos los pares clave/valor de configuración."""
    result = await session.execute(select(AppSetting).order_by(AppSetting.key.asc()))
    return list(result.scalars().all())


async def upsert_app_setting(
    session: AsyncSession, key: str, value: Any
) -> AppSetting:
    """Crea o actualiza un par clave/valor."""
    existing = await session.get(AppSetting, key)
    if existing is None:
        existing = AppSetting(key=key, value=value)
        session.add(existing)
    else:
        existing.value = value
        existing.updated_at = utc_now()
    await session.flush()
    return existing


# ---------------------------------------------------------------------------
# Operaciones pendientes (saga, ADR-0008)
# ---------------------------------------------------------------------------


async def get_pending_operation(
    session: AsyncSession, operation_type: str, idempotency_key: str
) -> PendingOperation | None:
    """Operación pendiente por tipo y clave de idempotencia."""
    result = await session.execute(
        select(PendingOperation).where(
            PendingOperation.operation_type == operation_type,
            PendingOperation.idempotency_key == idempotency_key,
        )
    )
    return result.scalar_one_or_none()


async def add_pending_operation(
    session: AsyncSession, operation: PendingOperation
) -> PendingOperation:
    """Registra una operación pendiente."""
    session.add(operation)
    await session.flush()
    return operation


async def mark_pending_operation_completed(
    session: AsyncSession, operation: PendingOperation
) -> None:
    """Marca una operación pendiente como completada."""
    operation.state = "completed"
    operation.last_error = None
    operation.updated_at = utc_now()
    await session.flush()


async def mark_pending_operation_failed(
    session: AsyncSession, operation: PendingOperation, error: str
) -> None:
    """Marca una operación pendiente como fallida y guarda el motivo."""
    operation.state = "failed"
    operation.attempts += 1
    operation.last_error = error[:500]
    operation.updated_at = utc_now()
    await session.flush()


# ---------------------------------------------------------------------------
# Auditoría
# ---------------------------------------------------------------------------


async def record_audit(
    session: AsyncSession,
    *,
    action: str,
    actor: str | None = None,
    entity_type: str | None = None,
    entity_id: uuid.UUID | None = None,
    node_id: uuid.UUID | None = None,
    meta: dict[str, Any] | None = None,
) -> AuditLogEntry:
    """Registra una entrada de auditoría redactada (sin contenido narrativo)."""
    entry = AuditLogEntry(
        actor=actor,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        node_id=node_id,
        meta=meta or {},
    )
    session.add(entry)
    await session.flush()
    return entry


__all__ = [
    "add_assignment",
    "add_catalog_entry",
    "add_health_check",
    "add_pending_operation",
    "add_routing_config",
    "count_assignments_for_node",
    "delete_assignment",
    "delete_catalog_entry",
    "get_assignment",
    "get_catalog_by_idempotency_key",
    "get_catalog_entry",
    "get_pending_operation",
    "get_routing_config",
    "list_app_settings",
    "list_assignments",
    "list_assignments_by_stories",
    "list_assignments_for_node",
    "list_catalog_entries",
    "list_health_checks",
    "mark_pending_operation_completed",
    "mark_pending_operation_failed",
    "record_audit",
    "upsert_app_setting",
]
