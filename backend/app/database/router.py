"""Storage Router: resuelve dónde vive una Historia y abre su conexión.

Los módulos de dominio nunca conocen la infraestructura: preguntan al router por
el nodo de una Historia y este les entrega una sesión ya abierta. El router
coordina el registro de nodos, las políticas de asignación y la gestión de
motores.
"""

from __future__ import annotations

import contextlib
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    AssignmentNotFoundError,
    NodeUnavailableError,
    NoNodeAvailableError,
    NotFoundError,
)
from app.core.security.principal import get_current_principal
from app.database.control_db.models import StorageNode
from app.database.nodes.manager import open_node_session as _open_manager_session
from app.database.nodes.manager import resolve_node_connection
from app.database.placement.policies import (
    NodeCandidate,
    PlacementDecision,
    resolve_preferred,
    select_node,
)
from app.database.repositories import control as control_repo


@dataclass(frozen=True, slots=True)
class NodeConnection:
    """Parámetros de conexión resueltos de un nodo (sin secretos en claro)."""

    node: StorageNode
    url: str
    connect_args: dict[str, Any]


async def build_connection(node: StorageNode) -> NodeConnection:
    """Resuelve URL y argumentos de conexión de un nodo."""
    url, connect_args = resolve_node_connection(
        host=node.host,
        port=node.port,
        database_name=node.database_name,
        username=node.username,
        password_encrypted=node.password_encrypted,
        ssl_mode=node.ssl_mode,
    )
    return NodeConnection(node=node, url=url, connect_args=connect_args)


@contextlib.asynccontextmanager
async def open_node_session(connection: NodeConnection) -> AsyncIterator[AsyncSession]:
    """Abre una sesión contra el nodo indicado."""
    async with _open_manager_session(
        str(connection.node.id),
        connection.url,
        connect_args=connection.connect_args,
        pool_size=connection.node.pool_size,
        max_connections=connection.node.max_connections,
    ) as session:
        yield session


async def list_node_candidates(session: AsyncSession) -> list[NodeCandidate]:
    """Instantáneas de todos los nodos registrados, para evaluar placement."""
    result = await session.execute(select(StorageNode).order_by(StorageNode.priority.desc()))
    return [_to_candidate(node) for node in result.scalars().all()]


def _to_candidate(node: StorageNode) -> NodeCandidate:
    return NodeCandidate(
        node_id=node.id,
        name=node.name,
        state=node.state,
        priority=node.priority,
        stories_count=node.stories_count,
        capacity_bytes=node.capacity_bytes,
        used_bytes=node.used_bytes,
        available_bytes=node.available_bytes,
        capacity_warning_percent=node.capacity_warning_percent,
    )


async def decide_placement(
    session: AsyncSession,
    *,
    policy: str,
    policy_params: dict[str, Any] | None = None,
    requested_bytes: int | None = None,
    preferred_node_id: uuid.UUID | None = None,
) -> PlacementDecision:
    """Calcula la decisión de asignación sin modificar datos."""
    preferred = resolve_preferred(policy, policy_params, preferred_node_id)
    candidates = await list_node_candidates(session)
    return select_node(
        candidates,
        policy=policy,
        policy_params=policy_params,
        requested_bytes=requested_bytes,
        preferred_node_id=preferred,
    )


async def select_node_for_story(
    session: AsyncSession,
    *,
    policy: str,
    policy_params: dict[str, Any] | None = None,
    requested_bytes: int | None = None,
    preferred_node_id: uuid.UUID | None = None,
) -> tuple[StorageNode, PlacementDecision]:
    """Elige y devuelve el nodo destino, o falla si no hay ninguno elegible."""
    decision = await decide_placement(
        session,
        policy=policy,
        policy_params=policy_params,
        requested_bytes=requested_bytes,
        preferred_node_id=preferred_node_id,
    )
    if decision.selected_node_id is None:
        raise NoNodeAvailableError(
            "No hay ningún nodo activo con capacidad disponible para asignar la Historia",
            details={"policy": decision.policy, "candidates": len(decision.candidates)},
        )
    node = await session.get(StorageNode, decision.selected_node_id)
    if node is None:
        raise NoNodeAvailableError("El nodo seleccionado ya no existe")
    return node, decision


async def resolve_story_connection(
    session: AsyncSession, story_id: uuid.UUID
) -> tuple[StorageNode, NodeConnection]:
    """Devuelve el nodo y la conexión donde vive una Historia.

    Aplica el aislamiento por cuenta (Fase 12): si la petición está limitada a
    una cuenta, una Historia de otra cuenta se trata como inexistente.
    """
    principal = get_current_principal()
    if principal is not None and principal.owner_id is not None:
        entry = await control_repo.get_catalog_entry(session, story_id)
        if entry is None or entry.owner_id != principal.owner_id:
            raise NotFoundError(
                "La Historia indicada no existe", details={"story_id": str(story_id)}
            )
    assignment = await control_repo.get_assignment(session, story_id)
    if assignment is None:
        raise AssignmentNotFoundError(
            "La Historia no tiene asignación de almacenamiento",
            details={"story_id": str(story_id)},
        )
    return await resolve_node_connection_by_id(session, assignment.node_id)


async def resolve_node_connection_by_id(
    session: AsyncSession, node_id: uuid.UUID
) -> tuple[StorageNode, NodeConnection]:
    """Devuelve el nodo y la conexión de un nodo ya identificado.

    Usado tanto para el nodo asignado a una Historia como para el nodo de
    referencia de fandoms (ADR-0011): en ambos casos, un nodo fuera de línea
    o desconocido debe fallar igual, sin asumir disponibilidad.
    """
    node = await session.get(StorageNode, node_id)
    if node is None:
        raise NodeUnavailableError(
            "El nodo indicado ya no está registrado", details={"node_id": str(node_id)}
        )
    if node.state not in {"active", "readonly", "full"}:
        raise NodeUnavailableError(
            "El nodo indicado no está disponible",
            details={"node_id": str(node.id), "state": node.state},
        )
    return node, await build_connection(node)


__all__ = [
    "NodeConnection",
    "build_connection",
    "decide_placement",
    "list_node_candidates",
    "open_node_session",
    "resolve_node_connection_by_id",
    "resolve_story_connection",
    "select_node_for_story",
]
