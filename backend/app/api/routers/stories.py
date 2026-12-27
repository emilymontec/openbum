"""Endpoints del dominio de Historias (contrato §6).

La creación cruza la Control Database (catálogo y asignación) y un Storage Node
(contenido de la Historia). Se resuelve con una saga idempotente (ADR-0008): la
operación pendiente se registra antes de tocar el nodo y nunca se declara
guardada una Historia sin confirmación de persistencia.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Response, status

from app.api.dependencies import (
    AccountGuard,
    ConfirmationDep,
    ControlSessionDep,
    IdempotencyKeyDep,
    PaginationDep,
    PrincipalDep,
)
from app.api.schemas.common import Page
from app.api.schemas.story import (
    ActiveStoryRead,
    CreateStoryInput,
    CreateStoryResponse,
    SetActiveStoryInput,
    StoryRead,
    StorySettingsRead,
    StorySettingsUpdateResponse,
    StoryUpdateResponse,
    UpdateStoryInput,
    UpdateStorySettingsInput,
)
from app.api.services import story_service
from app.core.config import get_settings
from app.core.exceptions import NodeUnavailableError, NotFoundError, VersionConflictError
from app.database import router as storage_router
from app.database.control_db.models import StoryAssignment, StoryCatalogEntry
from app.database.nodes.models import Story, StorySettings
from app.database.repositories import control as control_repo
from app.database.repositories import stories as stories_repo
from app.database.transactions import (
    complete_pending_operation,
    create_pending_operation,
    fail_pending_operation,
)
from app.shared.types import PersistenceInfo
from app.shared.utils import new_uuid, utc_now

router = APIRouter(prefix="/stories", tags=["historias"], dependencies=[AccountGuard])

_ARCHIVED = "archived"
_ACTIVE = "active"
_ACTIVE_SETTING_KEY = "active_story_id"


async def _read_active_story(session: ControlSessionDep) -> ActiveStoryRead:
    """Historia activa guardada en los ajustes de aplicación."""
    rows = await control_repo.list_app_settings(session)
    for row in rows:
        if row.key == _ACTIVE_SETTING_KEY and row.value:
            try:
                return ActiveStoryRead(active_story_id=uuid.UUID(str(row.value)))
            except ValueError:
                break
    return ActiveStoryRead(active_story_id=None)


async def _placement_policy(session: ControlSessionDep) -> tuple[str, dict[str, object]]:
    """Política activa y sus parámetros (o los valores por defecto)."""
    config = await control_repo.get_routing_config(session)
    if config is not None:
        return config.active_policy, dict(config.policy_params or {})
    settings = get_settings()
    return settings.default_placement_policy, {}


@router.get("", response_model=Page[StoryRead], summary="Lista Historias")
async def list_stories_endpoint(
    session: ControlSessionDep,
    pagination: PaginationDep,
    principal: PrincipalDep,
    status_filter: str | None = None,
    node_id: uuid.UUID | None = None,
    q: str | None = None,
    sort: str | None = None,
) -> Page[StoryRead]:
    """Lista las Historias del catálogo con filtros opcionales."""
    entries, total = await control_repo.list_catalog_entries(
        session,
        status=status_filter,
        node_id=node_id,
        query=q,
        owner_id=principal.owner_id,
        limit=pagination.limit,
        offset=pagination.offset,
        sort=sort,
    )
    items = await story_service.hydrate_entries(session, entries)
    return Page[StoryRead](
        items=items, total=total, limit=pagination.limit, offset=pagination.offset
    )


@router.post(
    "",
    response_model=CreateStoryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Crea una Historia",
)
async def create_story_endpoint(
    payload: CreateStoryInput,
    session: ControlSessionDep,
    idempotency_key: IdempotencyKeyDep,
    principal: PrincipalDep,
) -> CreateStoryResponse:
    """Crea una Historia, resuelve su nodo y confirma la persistencia."""
    existing = await control_repo.get_catalog_by_idempotency_key(session, idempotency_key)
    if existing is not None:
        existing_story = await story_service.load_story_read(session, existing.story_id)
        assignment = await control_repo.get_assignment(session, existing.story_id)
        if assignment is None:
            raise NotFoundError(
                "La Historia recreada no tiene asignación",
                details={"story_id": str(existing.story_id)},
            )
        return CreateStoryResponse(
            story=existing_story,
            assignment=story_service.assignment_read(assignment),
            persistence=PersistenceInfo(confirmed=True, node_id=assignment.node_id),
        )

    if payload.node_id is not None:
        policy: str = "manual"
        policy_params: dict[str, object] = {}
        preferred_node_id = payload.node_id
    else:
        policy, policy_params = await _placement_policy(session)
        preferred_node_id = None

    node, decision = await storage_router.select_node_for_story(
        session,
        policy=policy,
        policy_params=policy_params,
        preferred_node_id=preferred_node_id,
    )

    story_id = new_uuid()
    operation = await create_pending_operation(
        session,
        operation_type="story.create",
        idempotency_key=idempotency_key,
        story_id=story_id,
        node_id=node.id,
        payload={"title": payload.title, "policy": decision.policy},
    )

    try:
        connection = await storage_router.build_connection(node)
        async with storage_router.open_node_session(connection) as node_session:
            story = Story(
                id=story_id,
                title=payload.title,
                description=payload.description,
                status=_ACTIVE,
                language=payload.language,
                version=1,
            )
            await stories_repo.add_story(node_session, story)
            await stories_repo.add_story_settings(
                node_session, StorySettings(story_id=story_id)
            )
            await node_session.commit()
    except Exception as exc:
        await fail_pending_operation(session, operation, str(exc))
        raise NodeUnavailableError(
            "No se pudo persistir la Historia en el nodo de almacenamiento",
            details={"node_id": str(node.id)},
        ) from exc

    entry = StoryCatalogEntry(
        story_id=story_id,
        owner_id=principal.owner_id,
        title=payload.title,
        status=_ACTIVE,
        language=payload.language,
        word_count=0,
        idempotency_key=idempotency_key,
    )
    await control_repo.add_catalog_entry(session, entry)
    assignment = StoryAssignment(
        story_id=story_id,
        node_id=node.id,
        placement_policy=decision.policy,
        placement_reason=decision.reason,
    )
    await control_repo.add_assignment(session, assignment)
    node.stories_count += 1
    await control_repo.record_audit(
        session,
        action="story.create",
        entity_type="story",
        entity_id=story_id,
        node_id=node.id,
        meta={"policy": decision.policy},
    )
    await complete_pending_operation(session, operation)

    return CreateStoryResponse(
        story=story_service.story_read(story, node.id),
        assignment=story_service.assignment_read(assignment),
        persistence=PersistenceInfo(confirmed=True, node_id=node.id),
    )


@router.get("/active", response_model=ActiveStoryRead, summary="Consulta la Historia activa")
async def get_active_story_endpoint(session: ControlSessionDep) -> ActiveStoryRead:
    """Devuelve la Historia activa de la aplicación (o ``null``)."""
    return await _read_active_story(session)


@router.put("/active", response_model=ActiveStoryRead, summary="Define la Historia activa")
async def set_active_story_endpoint(
    payload: SetActiveStoryInput, session: ControlSessionDep
) -> ActiveStoryRead:
    """Fija la Historia activa; ``story_id`` nulo la despeja."""
    if payload.story_id is None:
        await control_repo.upsert_app_setting(session, _ACTIVE_SETTING_KEY, None)
    else:
        entry = await control_repo.get_catalog_entry(session, payload.story_id)
        if entry is None:
            raise NotFoundError(
                "La Historia indicada no existe",
                details={"story_id": str(payload.story_id)},
            )
        await control_repo.upsert_app_setting(
            session, _ACTIVE_SETTING_KEY, str(payload.story_id)
        )
    await session.commit()
    return await _read_active_story(session)


@router.get("/{story_id}", response_model=StoryRead, summary="Consulta una Historia")
async def get_story_endpoint(story_id: uuid.UUID, session: ControlSessionDep) -> StoryRead:
    """Devuelve una Historia con su contenido desde su nodo."""
    return await story_service.load_story_read(session, story_id)


@router.patch(
    "/{story_id}", response_model=StoryUpdateResponse, summary="Edita una Historia"
)
async def update_story_endpoint(
    story_id: uuid.UUID, payload: UpdateStoryInput, session: ControlSessionDep
) -> StoryUpdateResponse:
    """Edita una Historia con control de concurrencia optimista (ADR-0017)."""
    node, connection = await storage_router.resolve_story_connection(session, story_id)
    data = payload.model_dump(exclude_unset=True)
    data.pop("version", None)

    async with storage_router.open_node_session(connection) as node_session:
        story = await stories_repo.get_story(node_session, story_id)
        if story is None:
            raise NotFoundError(
                "La Historia indicada no existe", details={"story_id": str(story_id)}
            )
        if story.version != payload.version:
            raise VersionConflictError(
                "La Historia fue modificada por otra operación",
                details={"current_version": story.version, "sent_version": payload.version},
            )
        if data.get("title") is not None:
            story.title = data["title"]
        if "description" in data:
            story.description = data["description"]
        if data.get("language") is not None:
            story.language = data["language"]
        story.version += 1
        story.updated_at = utc_now()
        await node_session.commit()
        await node_session.refresh(story)

    entry = await control_repo.get_catalog_entry(session, story_id)
    if entry is not None and data.get("title") is not None:
        entry.title = data["title"]
        entry.language = story.language
        entry.updated_at = utc_now()
        await session.commit()

    read = story_service.story_read(story, node.id)
    return StoryUpdateResponse(
        **read.model_dump(),
        persistence=PersistenceInfo(confirmed=True, node_id=node.id),
    )


async def _set_story_status(
    session: ControlSessionDep, story_id: uuid.UUID, *, status_value: str
) -> StoryRead:
    """Cambia el estado de una Historia (archivar / restaurar) y lo propaga."""
    node, connection = await storage_router.resolve_story_connection(session, story_id)
    async with storage_router.open_node_session(connection) as node_session:
        story = await stories_repo.get_story(node_session, story_id)
        if story is None:
            raise NotFoundError(
                "La Historia indicada no existe", details={"story_id": str(story_id)}
            )
        story.status = status_value
        story.archived_at = utc_now() if status_value == _ARCHIVED else None
        story.version += 1
        story.updated_at = utc_now()
        await node_session.commit()
        await node_session.refresh(story)

    entry = await control_repo.get_catalog_entry(session, story_id)
    if entry is not None:
        entry.status = status_value
        entry.updated_at = utc_now()
        await session.commit()

    return story_service.story_read(story, node.id)


@router.post("/{story_id}/archive", response_model=StoryRead, summary="Archiva una Historia")
async def archive_story_endpoint(
    story_id: uuid.UUID, session: ControlSessionDep
) -> StoryRead:
    """Archiva una Historia (reversible)."""
    return await _set_story_status(session, story_id, status_value=_ARCHIVED)


@router.post("/{story_id}/restore", response_model=StoryRead, summary="Restaura una Historia")
async def restore_story_endpoint(
    story_id: uuid.UUID, session: ControlSessionDep
) -> StoryRead:
    """Restaura una Historia archivada."""
    return await _set_story_status(session, story_id, status_value=_ACTIVE)


@router.get(
    "/{story_id}/settings",
    response_model=StorySettingsRead,
    summary="Consulta los ajustes de una Historia",
)
async def get_story_settings_endpoint(
    story_id: uuid.UUID, session: ControlSessionDep
) -> StorySettingsRead:
    """Devuelve la configuración del AU de una Historia."""
    _, connection = await storage_router.resolve_story_connection(session, story_id)
    async with storage_router.open_node_session(connection) as node_session:
        settings = await stories_repo.get_story_settings(node_session, story_id)
        if settings is None:
            raise NotFoundError(
                "La Historia no tiene configuración",
                details={"story_id": str(story_id)},
            )
        return story_service.story_settings_read(settings)


@router.patch(
    "/{story_id}/settings",
    response_model=StorySettingsUpdateResponse,
    summary="Actualiza los ajustes de una Historia",
)
async def update_story_settings_endpoint(
    story_id: uuid.UUID, payload: UpdateStorySettingsInput, session: ControlSessionDep
) -> StorySettingsUpdateResponse:
    """Actualiza parcialmente la configuración del AU de una Historia."""
    data = payload.model_dump(exclude_unset=True)
    node, connection = await storage_router.resolve_story_connection(session, story_id)
    async with storage_router.open_node_session(connection) as node_session:
        settings = await stories_repo.get_story_settings(node_session, story_id)
        if settings is None:
            settings = StorySettings(story_id=story_id)
            await stories_repo.add_story_settings(node_session, settings)
        if data.get("general_instructions") is not None:
            settings.general_instructions = data["general_instructions"]
        if data.get("writing_preferences") is not None:
            settings.writing_preferences = data["writing_preferences"]
        if data.get("ai_config") is not None:
            settings.ai_config = data["ai_config"]
        settings.updated_at = utc_now()
        await node_session.commit()
        await node_session.refresh(settings)
        read = story_service.story_settings_read(settings)
    return StorySettingsUpdateResponse(
        **read.model_dump(), persistence=PersistenceInfo(confirmed=True, node_id=node.id)
    )


@router.delete(
    "/{story_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Elimina una Historia"
)
async def delete_story_endpoint(
    story_id: uuid.UUID, session: ControlSessionDep, _: ConfirmationDep
) -> Response:
    """Elimina una Historia de su nodo y de la biblioteca de control."""
    entry = await control_repo.get_catalog_entry(session, story_id)
    if entry is None:
        raise NotFoundError(
            "La Historia indicada no existe", details={"story_id": str(story_id)}
        )
    assignment = await control_repo.get_assignment(session, story_id)
    if assignment is not None:
        node, connection = await storage_router.resolve_story_connection(session, story_id)
        async with storage_router.open_node_session(connection) as node_session:
            story = await stories_repo.get_story(node_session, story_id)
            if story is not None:
                await stories_repo.delete_story(node_session, story)
                await node_session.commit()
        if node.stories_count > 0:
            node.stories_count -= 1
        await control_repo.delete_assignment(session, assignment)

    await control_repo.delete_catalog_entry(session, entry)
    await control_repo.record_audit(
        session,
        action="story.delete",
        entity_type="story",
        entity_id=story_id,
        node_id=assignment.node_id if assignment is not None else None,
    )
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


__all__ = ["router"]
