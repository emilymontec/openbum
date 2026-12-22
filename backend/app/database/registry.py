"""Registro de Storage Nodes.

Agrupa el ciclo de vida de un nodo: alta (con cifrado de credenciales e
idempotencia), consulta, edición, prueba de conexión, inicialización de esquema,
comprobaciones de salud, métricas y baja. Es infraestructura pura: no conoce
dominios narrativos.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import (
    ConfirmationRequiredError,
    InvalidStateTransitionError,
    NodeCapacityExceededError,
    NodeConnectionError,
    NodeHasStoriesError,
    NodeValidationFailedError,
    NotFoundError,
)
from app.core.security.crypto import get_cipher
from app.database.control_db.models import NodeHealthCheck, SchemaVersion, StorageNode
from app.database.health.checks import ConnectionProbe, probe_connection, probe_engine
from app.database.nodes.manager import invalidate_node_engine, resolve_node_connection
from app.database.repositories import control as control_repo
from app.database.schema import ensure_node_schema, read_schema_version
from app.shared.utils import utc_now

#: Transiciones de estado permitidas (``docs/api/contratos-api.md`` §4).
NODE_STATE_TRANSITIONS: dict[str, set[str]] = {
    "pending_setup": {"active", "error"},
    "active": {"readonly", "maintenance", "offline", "full"},
    "readonly": {"active", "maintenance", "offline"},
    "maintenance": {"active", "offline"},
    "offline": {"active", "maintenance"},
    "full": {"active", "readonly", "offline"},
    "error": {"pending_setup", "offline", "active"},
}

#: Estados que exigen confirmación explícita.
_CONFIRM_REQUIRED_STATES = {"offline", "full"}

_CONNECTION_FIELDS = ("host", "port", "database_name", "username", "ssl_mode")

_CREATE_FIELDS = (
    "name",
    "provider",
    "service_type",
    "host",
    "port",
    "database_name",
    "username",
    "ssl_mode",
    "connection_params",
    "priority",
    "max_connections",
    "pool_size",
    "capacity_bytes",
    "capacity_warning_percent",
)

_UPDATABLE_FIELDS = _CREATE_FIELDS

_SORT_FIELDS: dict[str, Any] = {
    "name": StorageNode.name,
    "created_at": StorageNode.created_at,
    "updated_at": StorageNode.updated_at,
    "priority": StorageNode.priority,
    "state": StorageNode.state,
}


@dataclass(slots=True)
class NodeMetrics:
    """Capacidad y uso medidos de un nodo."""

    node_id: uuid.UUID
    capacity_bytes: int | None
    used_bytes: int | None
    available_bytes: int | None
    used_percent: float | None
    stories_count: int
    connections: dict[str, int | None] | None = None
    measured_at: str | None = None


@dataclass(slots=True)
class NodeHealthSummary:
    """Resumen de salud de un nodo para ``GET /health/nodes``."""

    id: uuid.UUID
    name: str
    state: str
    reachable: bool
    latency_ms: int | None
    stories_count: int


@dataclass(slots=True)
class NodeSetupOutcome:
    """Resultado de inicializar el esquema de un nodo."""

    node: StorageNode
    schema_version: str | None
    applied_revisions: list[str] = field(default_factory=list)
    already_up_to_date: bool = False


def encrypt_password(password: str) -> str:
    """Cifra una credencial con AES-256-GCM (ADR-0005)."""
    return get_cipher().encrypt(password)


def node_connection_args(node: StorageNode) -> tuple[str, dict[str, Any]]:
    """URL y argumentos de conexión del nodo, descifrando la credencial."""
    return resolve_node_connection(
        host=node.host,
        port=node.port,
        database_name=node.database_name,
        username=node.username,
        password_encrypted=node.password_encrypted,
        ssl_mode=node.ssl_mode,
    )


def _apply_create_fields(node: StorageNode, payload: Mapping[str, Any], password: str) -> None:
    node.name = str(payload["name"])
    node.provider = str(payload.get("provider") or "postgres")
    node.service_type = str(payload.get("service_type") or "self_hosted")
    node.host = str(payload["host"])
    node.port = int(payload["port"])
    node.database_name = str(payload["database_name"])
    node.username = str(payload["username"])
    node.password_encrypted = encrypt_password(password)
    node.ssl_mode = str(payload.get("ssl_mode") or "prefer")
    node.connection_params = dict(payload.get("connection_params") or {})
    node.priority = int(payload.get("priority", 100))
    node.max_connections = int(payload.get("max_connections", 20))
    node.pool_size = int(payload.get("pool_size", 5))
    capacity = payload.get("capacity_bytes")
    node.capacity_bytes = int(capacity) if capacity is not None else None
    node.available_bytes = node.capacity_bytes
    node.used_bytes = None
    node.capacity_warning_percent = int(
        payload.get("capacity_warning_percent") or get_settings().capacity_warning_percent
    )
    node.state = "pending_setup"
    node.migration_state = "pending"
    node.stories_count = 0


async def create_node(
    session: AsyncSession,
    *,
    payload: Mapping[str, Any],
    password: str,
    idempotency_key: str,
) -> StorageNode:
    """Registra un nodo. Idempotente por ``Idempotency-Key``."""
    existing = await session.execute(
        select(StorageNode).where(StorageNode.idempotency_key == idempotency_key)
    )
    reused = existing.scalar_one_or_none()
    if reused is not None:
        return reused

    node = StorageNode(idempotency_key=idempotency_key)
    _apply_create_fields(node, payload, password)
    session.add(node)
    await session.flush()
    await control_repo.record_audit(
        session,
        action="node.create",
        entity_type="storage_node",
        entity_id=node.id,
        node_id=node.id,
        meta={"name": node.name, "host": node.host, "port": node.port},
    )
    await session.commit()
    return node


async def list_nodes(
    session: AsyncSession,
    *,
    state: str | None = None,
    provider: str | None = None,
    limit: int = 50,
    offset: int = 0,
    sort: str | None = None,
) -> tuple[list[StorageNode], int]:
    """Lista nodos con filtros opcionales."""
    statement = select(StorageNode)
    if state:
        statement = statement.where(StorageNode.state == state)
    if provider:
        statement = statement.where(StorageNode.provider == provider)

    count_result = await session.execute(select(func.count()).select_from(statement.subquery()))
    total = int(count_result.scalar_one())

    column: Any = StorageNode.created_at
    normalized_sort = sort or ""
    descending = normalized_sort.startswith("-")
    field_name = normalized_sort[1:] if descending else normalized_sort
    if field_name in _SORT_FIELDS:
        column = _SORT_FIELDS[field_name]
    statement = statement.order_by(column.desc() if descending else column.asc())
    result = await session.execute(statement.limit(limit).offset(offset))
    return list(result.scalars().all()), total


async def get_node(session: AsyncSession, node_id: uuid.UUID) -> StorageNode:
    """Nodo por identificador o ``NotFoundError``."""
    node = await session.get(StorageNode, node_id)
    if node is None:
        raise NotFoundError(
            "El nodo indicado no existe", details={"node_id": str(node_id)}
        )
    return node


async def update_node(
    session: AsyncSession,
    node_id: uuid.UUID,
    *,
    payload: Mapping[str, Any],
    password: str | None = None,
) -> StorageNode:
    """Edita la configuración de un nodo.

    Cambiar host, puerto, base, usuario, cifrado TLS o contraseña de un nodo
    ``active`` lo devuelve a ``pending_setup`` y exige nueva verificación.
    """
    node = await get_node(session, node_id)
    connection_changed = False

    for field_name in _UPDATABLE_FIELDS:
        if field_name not in payload:
            continue
        value = payload[field_name]
        if field_name in _CONNECTION_FIELDS and value is not None and value != getattr(
            node, field_name
        ):
            connection_changed = True
        if field_name == "connection_params":
            node.connection_params = dict(value or {})
        elif field_name == "capacity_bytes":
            node.capacity_bytes = int(value) if value is not None else None
            node.available_bytes = node.capacity_bytes
        elif value is not None:
            setattr(node, field_name, value)

    if password is not None:
        node.password_encrypted = encrypt_password(password)
        connection_changed = True

    if connection_changed and node.state == "active":
        node.state = "pending_setup"
        node.migration_state = "pending"
        await invalidate_node_engine(str(node.id))

    node.updated_at = utc_now()
    await control_repo.record_audit(
        session,
        action="node.update",
        entity_type="storage_node",
        entity_id=node.id,
        node_id=node.id,
        meta={"connection_changed": connection_changed},
    )
    await session.commit()
    return node


async def delete_node(session: AsyncSession, node_id: uuid.UUID) -> None:
    """Elimina un nodo solo si no tiene Historias asignadas."""
    node = await get_node(session, node_id)
    assigned = await control_repo.count_assignments_for_node(session, node.id)
    if assigned > 0:
        raise NodeHasStoriesError(
            "El nodo contiene Historias asignadas; reasígnalas antes de eliminarlo",
            details={"node_id": str(node.id), "stories_count": assigned},
        )
    await invalidate_node_engine(str(node.id))
    await session.delete(node)
    await session.commit()


async def change_node_state(
    session: AsyncSession,
    node_id: uuid.UUID,
    *,
    state: str,
    reason: str | None = None,
    confirm: bool = False,
) -> StorageNode:
    """Cambia el estado de un nodo validando la transición."""
    node = await get_node(session, node_id)
    if state == node.state:
        return node
    allowed = NODE_STATE_TRANSITIONS.get(node.state, set())
    if state not in allowed:
        raise InvalidStateTransitionError(
            f"No se puede pasar de «{node.state}» a «{state}»",
            details={"from": node.state, "to": state, "allowed": sorted(allowed)},
        )
    if state in _CONFIRM_REQUIRED_STATES and not confirm:
        raise ConfirmationRequiredError(
            f"El cambio a «{state}» requiere confirmación explícita",
            details={"state": state},
        )
    if state == "active" and not node.schema_version:
        raise InvalidStateTransitionError(
            "El nodo debe inicializarse (setup) antes de activarse",
            details={"node_id": str(node.id), "state": node.state},
        )
    node.state = state
    node.updated_at = utc_now()
    await control_repo.record_audit(
        session,
        action="node.state_change",
        entity_type="storage_node",
        entity_id=node.id,
        node_id=node.id,
        meta={"to": state, "reason": reason or ""},
    )
    await session.commit()
    return node


async def test_node(node: StorageNode) -> ConnectionProbe:
    """Comprueba conectividad, permisos y compatibilidad sin modificar el esquema."""
    url, connect_args = node_connection_args(node)
    return await probe_connection(url, connect_args)


async def setup_node(session: AsyncSession, node_id: uuid.UUID) -> NodeSetupOutcome:
    """Inicializa el esquema del nodo y lo activa si todo es correcto."""
    node = await get_node(session, node_id)
    url, connect_args = node_connection_args(node)

    probe = await probe_connection(url, connect_args)
    if not probe.ok:
        if probe.error_code == "NODE_VALIDATION_FAILED":
            raise NodeValidationFailedError(
                probe.error_message or "El nodo no supera las comprobaciones",
                details={"node_id": str(node.id)},
            )
        raise NodeConnectionError(
            probe.error_message or "No se pudo conectar con el nodo",
            details={"node_id": str(node.id), "error_code": probe.error_code},
        )
    if not probe.can_read_write:
        raise NodeValidationFailedError(
            "El nodo no permite escritura con el usuario configurado",
            details={"node_id": str(node.id)},
        )

    applied = await ensure_node_schema(url, connect_args)
    if applied.schema_version is None:
        applied.schema_version = await read_schema_version(url, connect_args)

    for revision in applied.applied_revisions:
        session.add(SchemaVersion(node_id=node.id, revision=revision))

    node.state = "active"
    node.schema_version = applied.schema_version
    node.migration_state = "up_to_date"
    node.last_check_at = utc_now()
    node.updated_at = utc_now()
    await control_repo.record_audit(
        session,
        action="node.setup",
        entity_type="storage_node",
        entity_id=node.id,
        node_id=node.id,
        meta={"schema_version": applied.schema_version},
    )
    await session.commit()
    await invalidate_node_engine(str(node.id))
    return NodeSetupOutcome(
        node=node,
        schema_version=applied.schema_version,
        applied_revisions=applied.applied_revisions,
        already_up_to_date=applied.already_up_to_date,
    )


async def check_node(session: AsyncSession, node_id: uuid.UUID) -> NodeHealthCheck:
    """Ejecuta una comprobación de salud, la persiste y ajusta el estado."""
    node = await get_node(session, node_id)
    url, connect_args = node_connection_args(node)
    probe = await probe_connection(url, connect_args)

    previous_state = node.state
    if not probe.ok:
        new_state = "offline"
    elif previous_state in {"offline", "error"}:
        new_state = "active"
    else:
        new_state = previous_state

    check = NodeHealthCheck(
        node_id=node.id,
        status="ok" if probe.ok else "error",
        state=new_state,
        latency_ms=probe.latency_ms,
        error_code=None if probe.ok else probe.error_code,
        message=None if probe.ok else probe.error_message,
        details=probe.details,
    )
    session.add(check)
    node.state = new_state
    node.last_check_at = utc_now()
    node.updated_at = utc_now()
    await session.commit()
    return check


async def list_health_checks(
    session: AsyncSession, node_id: uuid.UUID, *, limit: int = 50, offset: int = 0
) -> tuple[list[NodeHealthCheck], int]:
    """Historial de comprobaciones de un nodo."""
    await get_node(session, node_id)
    return await control_repo.list_health_checks(session, node_id, limit=limit, offset=offset)


async def node_metrics(session: AsyncSession, node_id: uuid.UUID) -> NodeMetrics:
    """Capacidad y uso medidos del nodo (best effort)."""
    node = await get_node(session, node_id)
    capacity = node.capacity_bytes
    used = node.used_bytes
    available = node.available_bytes
    connections: dict[str, int | None] | None = {
        "max": node.max_connections,
        "pool": node.pool_size,
        "active": None,
    }

    url, connect_args = node_connection_args(node)
    measured = await _measure_node(url, connect_args)
    if measured is not None:
        if measured.get("database_size") is not None:
            used = int(measured["database_size"])
            if capacity is not None:
                available = max(0, capacity - used)
        if measured.get("active_connections") is not None and connections is not None:
            connections["active"] = int(measured["active_connections"])
        node.used_bytes = used
        node.available_bytes = available
        if capacity is not None and used is not None and used > capacity:
            node.state = "full"
        await session.commit()

    used_percent: float | None = None
    if capacity and used is not None:
        used_percent = round(used / capacity * 100, 2)

    return NodeMetrics(
        node_id=node.id,
        capacity_bytes=capacity,
        used_bytes=used,
        available_bytes=available,
        used_percent=used_percent,
        stories_count=node.stories_count,
        connections=connections,
        measured_at=utc_now().isoformat() if measured is not None else None,
    )


async def _measure_node(url: str, connect_args: dict[str, Any]) -> dict[str, Any] | None:
    """Consulta tamaño de base y conexiones activas del nodo (silencioso)."""
    engine = probe_engine(url, connect_args)
    try:
        async with engine.connect() as connection:
            size = (
                await connection.execute(text("SELECT pg_database_size(current_database())"))
            ).scalar_one()
            active = (
                await connection.execute(
                    text("SELECT count(*) FROM pg_stat_activity WHERE datname = current_database()")
                )
            ).scalar_one()
        return {"database_size": int(size), "active_connections": int(active)}
    except Exception:
        return None
    finally:
        await engine.dispose()


async def health_summary(session: AsyncSession) -> list[NodeHealthSummary]:
    """Resumen de alcanzabilidad y latencia de todos los nodos."""
    result = await session.execute(select(StorageNode).order_by(StorageNode.name.asc()))
    summaries: list[NodeHealthSummary] = []
    for node in result.scalars().all():
        reachable = False
        latency: int | None = None
        try:
            url, connect_args = node_connection_args(node)
            probe = await probe_connection(url, connect_args)
            reachable = probe.ok
            latency = probe.latency_ms
        except Exception:
            reachable = False
        summaries.append(
            NodeHealthSummary(
                id=node.id,
                name=node.name,
                state=node.state,
                reachable=reachable,
                latency_ms=latency,
                stories_count=node.stories_count,
            )
        )
    return summaries


async def assert_node_capacity(node: StorageNode, requested_bytes: int | None) -> None:
    """Verifica que el nodo admita la capacidad solicitada."""
    if requested_bytes is None or node.capacity_bytes is None:
        return
    available = node.available_bytes
    if available is None:
        available = max(0, node.capacity_bytes - (node.used_bytes or 0))
    if available < requested_bytes:
        raise NodeCapacityExceededError(
            "El nodo no tiene capacidad disponible para la Historia",
            details={"node_id": str(node.id), "available_bytes": available},
        )


__all__ = [
    "NODE_STATE_TRANSITIONS",
    "NodeHealthSummary",
    "NodeMetrics",
    "NodeSetupOutcome",
    "assert_node_capacity",
    "change_node_state",
    "check_node",
    "create_node",
    "delete_node",
    "encrypt_password",
    "get_node",
    "health_summary",
    "list_health_checks",
    "list_nodes",
    "node_connection_args",
    "node_metrics",
    "setup_node",
    "test_node",
    "update_node",
]
