"""Servicios de lectura del dominio de Historias.

La Control Database guarda solo metadatos de infraestructura: el contenido de la
Historia vive en su Storage Node. Este servicio hidrata las representaciones
públicas cruzando el catálogo (y sus asignaciones) con el nodo correspondiente,
sin exponer nunca detalles de conexión.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas.routing import StoryAssignmentRead
from app.api.schemas.story import StoryRead, StorySettingsRead
from app.core.exceptions import NotFoundError
from app.database import router as storage_router
from app.database.control_db.models import StorageNode, StoryAssignment, StoryCatalogEntry
from app.database.nodes.models import Story, StorySettings
from app.database.repositories import control as control_repo
from app.database.repositories import stories as stories_repo
from app.shared.utils import to_iso


def story_read(story: Story, node_id: uuid.UUID | None) -> StoryRead:
    """Construye la representación pública de una Historia del nodo."""
    return StoryRead(
        id=story.id,
        title=story.title,
        description=story.description,
        language=story.language,
        status=story.status,
        version=story.version,
        created_at=story.created_at,
        updated_at=story.updated_at,
        archived_at=story.archived_at,
        node_id=node_id,
    )


def catalog_read(entry: StoryCatalogEntry, assignment: StoryAssignment | None) -> StoryRead:
    """Representación de reserva cuando el nodo no es accesible."""
    return StoryRead(
        id=entry.story_id,
        title=entry.title,
        description=None,
        language=entry.language,
        status=entry.status,
        version=1,
        created_at=entry.created_at,
        updated_at=entry.updated_at,
        archived_at=None,
        node_id=assignment.node_id if assignment is not None else None,
    )


def assignment_read(assignment: StoryAssignment) -> StoryAssignmentRead:
    """Convierte una asignación ORM en su representación pública."""
    return StoryAssignmentRead(
        story_id=assignment.story_id,
        node_id=assignment.node_id,
        placement_policy=assignment.placement_policy,
        placement_reason=assignment.placement_reason,
        assigned_at=to_iso(assignment.assigned_at) or "",
        updated_at=to_iso(assignment.updated_at) or "",
    )


def story_settings_read(settings: StorySettings) -> StorySettingsRead:
    """Representación pública de la configuración de una Historia."""
    return StorySettingsRead(
        story_id=settings.story_id,
        general_instructions=dict(settings.general_instructions or {}),
        writing_preferences=dict(settings.writing_preferences or {}),
        ai_config=dict(settings.ai_config or {}),
        updated_at=settings.updated_at,
    )


async def hydrate_entries(
    session: AsyncSession, entries: Sequence[StoryCatalogEntry]
) -> list[StoryRead]:
    """Hidrata una lista del catálogo con el contenido de cada nodo."""
    if not entries:
        return []
    assignments = await control_repo.list_assignments_by_stories(
        session, [entry.story_id for entry in entries]
    )

    grouped: dict[uuid.UUID, list[uuid.UUID]] = {}
    for entry in entries:
        assignment = assignments.get(entry.story_id)
        if assignment is not None:
            grouped.setdefault(assignment.node_id, []).append(entry.story_id)

    resolved: dict[uuid.UUID, Story] = {}
    for node_id, story_ids in grouped.items():
        node = await session.get(StorageNode, node_id)
        if node is None:
            continue
        try:
            connection = await storage_router.build_connection(node)
            async with storage_router.open_node_session(connection) as node_session:
                for story in await stories_repo.list_stories_by_ids(node_session, story_ids):
                    resolved[story.id] = story
        except Exception:
            continue

    views: list[StoryRead] = []
    for entry in entries:
        resolved_story: Story | None = resolved.get(entry.story_id)
        if resolved_story is not None:
            views.append(story_read(resolved_story, assignments[entry.story_id].node_id))
        else:
            views.append(catalog_read(entry, assignments.get(entry.story_id)))
    return views


async def load_story_read(session: AsyncSession, story_id: uuid.UUID) -> StoryRead:
    """Carga una Historia concreta desde su nodo (o falla si no existe)."""
    entry = await control_repo.get_catalog_entry(session, story_id)
    if entry is None:
        raise NotFoundError(
            "La Historia indicada no existe", details={"story_id": str(story_id)}
        )
    node, connection = await storage_router.resolve_story_connection(session, story_id)
    async with storage_router.open_node_session(connection) as node_session:
        story = await stories_repo.get_story(node_session, story_id)
        if story is None:
            raise NotFoundError(
                "El contenido de la Historia no se encontró en su nodo",
                details={"story_id": str(story_id), "node_id": str(node.id)},
            )
        return story_read(story, node.id)


__all__ = [
    "assignment_read",
    "catalog_read",
    "hydrate_entries",
    "load_story_read",
    "story_read",
    "story_settings_read",
]
