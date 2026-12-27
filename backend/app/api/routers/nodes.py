"""Endpoints del dominio de nodos de almacenamiento (contrato §4)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Response, status

from app.api.dependencies import (
    AccountGuard,
    ConfirmationDep,
    ControlSessionDep,
    IdempotencyKeyDep,
    PaginationDep,
)
from app.api.schemas.common import Page
from app.api.schemas.node import (
    NodeConnections,
    NodeCreate,
    NodeHealthCheckRead,
    NodeMetricsRead,
    NodeRead,
    NodeSetupResult,
    NodeStateChange,
    NodeTestCapabilities,
    NodeTestResult,
    NodeUpdate,
)
from app.api.schemas.story import StoryRead
from app.api.services import story_service
from app.core.exceptions import NodeConnectionError
from app.core.exceptions.codes import ErrorCode
from app.database.control_db.models import NodeHealthCheck
from app.database.registry import (
    change_node_state,
    check_node,
    create_node,
    delete_node,
    get_node,
    list_health_checks,
    list_nodes,
    node_metrics,
    setup_node,
    test_node,
    update_node,
)
from app.database.repositories import control as control_repo

router = APIRouter(prefix="/nodes", tags=["nodos"], dependencies=[AccountGuard])

_CONNECTION_FAILURES = {
    ErrorCode.NODE_CONNECTION_ERROR.value,
    ErrorCode.NODE_UNAVAILABLE.value,
}


def _health_check_read(check: NodeHealthCheck) -> NodeHealthCheckRead:
    """Adapta la comprobación persistida a la representación pública."""
    return NodeHealthCheckRead(
        id=check.id,
        node_id=check.node_id,
        ok=check.status == "ok",
        state=check.state,
        latency_ms=check.latency_ms,
        message=check.message,
        checked_at=check.checked_at,
    )


@router.get("", response_model=Page[NodeRead], summary="Lista nodos")
async def list_nodes_endpoint(
    session: ControlSessionDep,
    pagination: PaginationDep,
    state: str | None = None,
    provider: str | None = None,
    sort: str | None = None,
) -> Page[NodeRead]:
    """Lista los nodos registrados con filtros opcionales."""
    nodes, total = await list_nodes(
        session,
        state=state,
        provider=provider,
        limit=pagination.limit,
        offset=pagination.offset,
        sort=sort,
    )
    return Page[NodeRead](
        items=[NodeRead.model_validate(node) for node in nodes],
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
    )


@router.post(
    "",
    response_model=NodeRead,
    status_code=status.HTTP_201_CREATED,
    summary="Registra un nodo",
)
async def create_node_endpoint(
    payload: NodeCreate,
    session: ControlSessionDep,
    idempotency_key: IdempotencyKeyDep,
) -> NodeRead:
    """Registra un nodo. El nodo entra en ``pending_setup``."""
    node = await create_node(
        session,
        payload=payload.model_dump(),
        password=payload.password,
        idempotency_key=idempotency_key,
    )
    return NodeRead.model_validate(node)


@router.get("/{node_id}", response_model=NodeRead, summary="Consulta un nodo")
async def get_node_endpoint(node_id: uuid.UUID, session: ControlSessionDep) -> NodeRead:
    """Devuelve la configuración pública de un nodo."""
    node = await get_node(session, node_id)
    return NodeRead.model_validate(node)


@router.patch("/{node_id}", response_model=NodeRead, summary="Edita un nodo")
async def update_node_endpoint(
    node_id: uuid.UUID, payload: NodeUpdate, session: ControlSessionDep
) -> NodeRead:
    """Edita la configuración de un nodo (``password`` opcional)."""
    data = payload.model_dump(exclude_unset=True)
    password = data.pop("password", None)
    node = await update_node(session, node_id, payload=data, password=password)
    return NodeRead.model_validate(node)


@router.delete(
    "/{node_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Elimina un nodo",
)
async def delete_node_endpoint(
    node_id: uuid.UUID, session: ControlSessionDep, _: ConfirmationDep
) -> Response:
    """Elimina un nodo solo si no tiene Historias asignadas."""
    await delete_node(session, node_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{node_id}/test", response_model=NodeTestResult, summary="Prueba de conexión")
async def test_node_endpoint(
    node_id: uuid.UUID, session: ControlSessionDep
) -> NodeTestResult:
    """Comprueba conectividad, permisos y compatibilidad sin tocar el esquema."""
    node = await get_node(session, node_id)
    probe = await test_node(node)
    if probe.ok:
        return NodeTestResult(
            ok=True,
            latency_ms=probe.latency_ms,
            server_version=probe.server_version,
            capabilities=NodeTestCapabilities(
                can_create_schema=probe.can_create_schema,
                can_read_write=probe.can_read_write,
            ),
            error=None,
        )
    if probe.error_code in _CONNECTION_FAILURES:
        raise NodeConnectionError(
            probe.error_message or "No se pudo conectar con el nodo",
            details={"node_id": str(node.id), "error_code": probe.error_code},
        )
    return NodeTestResult(
        ok=False,
        latency_ms=None,
        server_version=None,
        capabilities=None,
        error=probe.error_message or "El nodo no supera las comprobaciones",
    )


@router.post("/{node_id}/setup", response_model=NodeSetupResult, summary="Inicializa el esquema")
async def setup_node_endpoint(
    node_id: uuid.UUID, session: ControlSessionDep
) -> NodeSetupResult:
    """Aplica las migraciones del esquema narrativo y activa el nodo."""
    outcome = await setup_node(session, node_id)
    return NodeSetupResult(
        node_id=outcome.node.id,
        state=outcome.node.state,
        schema_version=outcome.schema_version,
        applied_revisions=outcome.applied_revisions,
        already_up_to_date=outcome.already_up_to_date,
    )


@router.post("/{node_id}/state", response_model=NodeRead, summary="Cambia el estado")
async def change_state_endpoint(
    node_id: uuid.UUID, payload: NodeStateChange, session: ControlSessionDep
) -> NodeRead:
    """Cambia el estado de un nodo validando la transición."""
    node = await change_node_state(
        session,
        node_id,
        state=payload.state,
        reason=payload.reason,
        confirm=payload.confirm,
    )
    return NodeRead.model_validate(node)


@router.post(
    "/{node_id}/check", response_model=NodeHealthCheckRead, summary="Comprobación de salud"
)
async def check_node_endpoint(
    node_id: uuid.UUID, session: ControlSessionDep
) -> NodeHealthCheckRead:
    """Ejecuta y persiste una comprobación de salud del nodo."""
    check = await check_node(session, node_id)
    return _health_check_read(check)


@router.get(
    "/{node_id}/health-checks",
    response_model=Page[NodeHealthCheckRead],
    summary="Historial de comprobaciones",
)
async def list_health_checks_endpoint(
    node_id: uuid.UUID, session: ControlSessionDep, pagination: PaginationDep
) -> Page[NodeHealthCheckRead]:
    """Historial paginado de comprobaciones de salud de un nodo."""
    checks, total = await list_health_checks(
        session, node_id, limit=pagination.limit, offset=pagination.offset
    )
    return Page[NodeHealthCheckRead](
        items=[_health_check_read(check) for check in checks],
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
    )


@router.get("/{node_id}/metrics", response_model=NodeMetricsRead, summary="Métricas del nodo")
async def node_metrics_endpoint(
    node_id: uuid.UUID, session: ControlSessionDep
) -> NodeMetricsRead:
    """Capacidad y uso medidos del nodo."""
    metrics = await node_metrics(session, node_id)
    connections = (
        NodeConnections(**metrics.connections) if metrics.connections is not None else None
    )
    return NodeMetricsRead(
        node_id=metrics.node_id,
        capacity_bytes=metrics.capacity_bytes,
        used_bytes=metrics.used_bytes,
        available_bytes=metrics.available_bytes,
        used_percent=metrics.used_percent,
        stories_count=metrics.stories_count,
        connections=connections,
        measured_at=metrics.measured_at,
    )


@router.get(
    "/{node_id}/stories", response_model=Page[StoryRead], summary="Historias del nodo"
)
async def list_node_stories_endpoint(
    node_id: uuid.UUID, session: ControlSessionDep, pagination: PaginationDep
) -> Page[StoryRead]:
    """Historias del catálogo asignadas a un nodo."""
    await get_node(session, node_id)
    entries, total = await control_repo.list_catalog_entries(
        session, node_id=node_id, limit=pagination.limit, offset=pagination.offset
    )
    items = await story_service.hydrate_entries(session, entries)
    return Page[StoryRead](
        items=items, total=total, limit=pagination.limit, offset=pagination.offset
    )


__all__ = ["router"]
