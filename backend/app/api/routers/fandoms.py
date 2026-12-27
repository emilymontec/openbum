"""Endpoints de fandoms, personajes base, adaptaciones y relaciones (Fase 5).

Dos familias de rutas:

* ``/fandoms/...`` opera siempre contra el **nodo de referencia** (ADR-0011):
  las fichas base no pertenecen a ninguna Historia.
* ``/stories/{story_id}/fandoms|characters|relationships`` opera contra el
  nodo de la propia Historia: asociaciones, adaptaciones y relaciones del AU.
"""

from __future__ import annotations

import contextlib
import uuid
from collections.abc import AsyncIterator

from fastapi import APIRouter
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import (
    AccountGuard,
    ConfirmationDep,
    ControlSessionDep,
    PaginationDep,
)
from app.api.schemas.common import Page
from app.api.schemas.fandoms import (
    CreateFandomCharacterInput,
    CreateFandomCharacterResponse,
    CreateFandomInput,
    CreateFandomRelationshipInput,
    CreateFandomResponse,
    CreateFandomSourceInput,
    CreateStoryCharacterInput,
    CreateStoryRelationshipInput,
    DiscardSuggestionInput,
    DuplicateCandidateRead,
    EffectiveCharacterRead,
    FandomCharacterRead,
    FandomRead,
    FandomRelationshipRead,
    FandomSourceRead,
    LinkFandomInput,
    MergeFandomCharacterInput,
    MergeFandomInput,
    PromoteStoryCharacterInput,
    ReferenceNodeRead,
    SetReferenceNodeInput,
    StoryCharacterRead,
    StoryFandomRead,
    StoryRelationshipRead,
    StoryUsingFandomRead,
    UpdateFandomCharacterInput,
    UpdateFandomInput,
    UpdateStoryCharacterInput,
    UpdateStoryRelationshipInput,
)
from app.api.services import fandom_service
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.database import router as storage_router
from app.database.control_db.models import StorageNode
from app.database.nodes.models import (
    Fandom,
    FandomCharacter,
    FandomRelationship,
    FandomSource,
    StoryCharacter,
    StoryFandom,
    StoryRelationship,
)
from app.database.repositories import fandoms as fandoms_repo
from app.shared.utils import new_uuid, utc_now

router = APIRouter(prefix="/fandoms", tags=["fandoms"], dependencies=[AccountGuard])
story_router = APIRouter(prefix="/stories", tags=["personajes"], dependencies=[AccountGuard])


@contextlib.asynccontextmanager
async def _reference_node_session(
    control_session: AsyncSession,
) -> AsyncIterator[AsyncSession]:
    node_id = await fandom_service.ensure_reference_node_id(control_session)
    _node, connection = await storage_router.resolve_node_connection_by_id(control_session, node_id)
    async with storage_router.open_node_session(connection) as node_session:
        yield node_session


@contextlib.asynccontextmanager
async def _story_node_session(
    session: AsyncSession, story_id: uuid.UUID
) -> AsyncIterator[AsyncSession]:
    _node, connection = await storage_router.resolve_story_connection(session, story_id)
    async with storage_router.open_node_session(connection) as node_session:
        yield node_session


# ---------------------------------------------------------------------------
# Configuración: nodo de referencia (ADR-0011)
# ---------------------------------------------------------------------------


@router.get(
    "/config/reference-node",
    response_model=ReferenceNodeRead,
    summary="Consulta el nodo de referencia de fandoms vigente",
)
async def get_reference_node_endpoint(session: ControlSessionDep) -> ReferenceNodeRead:
    node_id = await fandom_service.ensure_reference_node_id(session)
    node = await session.get(StorageNode, node_id)
    assert node is not None
    return ReferenceNodeRead(node_id=node.id, node_name=node.name)


@router.put(
    "/config/reference-node",
    response_model=ReferenceNodeRead,
    summary="Fija explícitamente el nodo de referencia de fandoms",
)
async def set_reference_node_endpoint(
    payload: SetReferenceNodeInput, session: ControlSessionDep
) -> ReferenceNodeRead:
    node = await fandom_service.set_reference_node_id(session, payload.node_id)
    return ReferenceNodeRead(node_id=node.id, node_name=node.name)


# ---------------------------------------------------------------------------
# Fandoms
# ---------------------------------------------------------------------------


@router.get("", response_model=Page[FandomRead], summary="Lista fandoms")
async def list_fandoms_endpoint(
    session: ControlSessionDep,
    pagination: PaginationDep,
    status: str | None = None,
    q: str | None = None,
) -> Page[FandomRead]:
    async with _reference_node_session(session) as node_session:
        fandoms, total = await fandoms_repo.list_fandoms(
            node_session, status=status, query=q, limit=pagination.limit, offset=pagination.offset
        )
    return Page[FandomRead](
        items=[FandomRead.model_validate(f) for f in fandoms],
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
    )


@router.post(
    "",
    response_model=CreateFandomResponse,
    summary="Crea un fandom (detecta posibles duplicados)",
)
async def create_fandom_endpoint(
    payload: CreateFandomInput, session: ControlSessionDep
) -> CreateFandomResponse:
    async with _reference_node_session(session) as node_session:
        existing, _total = await fandoms_repo.list_fandoms(node_session, limit=500)
        duplicates = fandom_service.detect_duplicate_fandoms(payload.name, existing)
        fandom = Fandom(
            id=new_uuid(),
            name=payload.name,
            description=payload.description,
            notes=payload.notes,
        )
        await fandoms_repo.add_fandom(node_session, fandom)
        await node_session.commit()
        await node_session.refresh(fandom)
        return CreateFandomResponse(
            fandom=FandomRead.model_validate(fandom),
            duplicate_candidates=[
                DuplicateCandidateRead(entry_id=d.entry_id, name=d.name, similarity=d.similarity)
                for d in duplicates
            ],
        )


async def _load_fandom(node_session: AsyncSession, fandom_id: uuid.UUID) -> Fandom:
    fandom = await fandoms_repo.get_fandom(node_session, fandom_id)
    if fandom is None:
        raise NotFoundError(
            "El fandom indicado no existe", details={"fandom_id": str(fandom_id)}
        )
    return fandom


@router.get("/{fandom_id}", response_model=FandomRead, summary="Consulta un fandom")
async def get_fandom_endpoint(fandom_id: uuid.UUID, session: ControlSessionDep) -> FandomRead:
    async with _reference_node_session(session) as node_session:
        fandom = await _load_fandom(node_session, fandom_id)
        return FandomRead.model_validate(fandom)


@router.patch("/{fandom_id}", response_model=FandomRead, summary="Edita un fandom")
async def update_fandom_endpoint(
    fandom_id: uuid.UUID, payload: UpdateFandomInput, session: ControlSessionDep
) -> FandomRead:
    async with _reference_node_session(session) as node_session:
        fandom = await _load_fandom(node_session, fandom_id)
        data = payload.model_dump(exclude_unset=True)
        for field_name, value in data.items():
            setattr(fandom, field_name, value)
        await node_session.commit()
        await node_session.refresh(fandom)
        return FandomRead.model_validate(fandom)


@router.post("/{fandom_id}/archive", response_model=FandomRead, summary="Archiva un fandom")
async def archive_fandom_endpoint(
    fandom_id: uuid.UUID, session: ControlSessionDep, confirm: ConfirmationDep
) -> FandomRead:
    """Archiva (no borra) un fandom. Se conserva junto con sus fichas y fuentes."""
    async with _reference_node_session(session) as node_session:
        fandom = await _load_fandom(node_session, fandom_id)
        fandom.status = "archived"
        fandom.archived_at = utc_now()
        await node_session.commit()
        await node_session.refresh(fandom)
        return FandomRead.model_validate(fandom)


@router.post("/{fandom_id}/restore", response_model=FandomRead, summary="Restaura un fandom")
async def restore_fandom_endpoint(fandom_id: uuid.UUID, session: ControlSessionDep) -> FandomRead:
    async with _reference_node_session(session) as node_session:
        fandom = await _load_fandom(node_session, fandom_id)
        fandom.status = "active"
        fandom.archived_at = None
        await node_session.commit()
        await node_session.refresh(fandom)
        return FandomRead.model_validate(fandom)


@router.get(
    "/{fandom_id}/stories",
    response_model=list[StoryUsingFandomRead],
    summary="Lista las Historias que usan este fandom (consulta cruzada entre nodos)",
)
async def list_stories_using_fandom_endpoint(
    fandom_id: uuid.UUID, session: ControlSessionDep
) -> list[StoryUsingFandomRead]:
    async with _reference_node_session(session) as node_session:
        await _load_fandom(node_session, fandom_id)
    matches = await fandom_service.find_stories_using_fandom(session, fandom_id)
    return [
        StoryUsingFandomRead(
            story_id=story.id,
            story_title=story.title,
            story_fandom_id=link.id,
            linked_at=link.created_at,
        )
        for story, link in matches
    ]


@router.delete(
    "/{fandom_id}",
    response_model=None,
    status_code=204,
    summary="Elimina definitivamente un fandom (si ninguna Historia depende de él)",
)
async def delete_fandom_endpoint(
    fandom_id: uuid.UUID, session: ControlSessionDep, confirm: ConfirmationDep
) -> None:
    """Borrado definitivo, distinto de archivar (RF-05.1).

    Antes de borrar, comprueba en todos los nodos de Historia que ninguna
    Historia dependa de este fandom (``StoryFandom``); si alguna lo usa, la
    operación se rechaza en lugar de dejar referencias rotas. El borrado en
    cascada de fichas, relaciones y fuentes lo aplica la base de datos
    (``ondelete="CASCADE"``).
    """
    dependents = await fandom_service.find_stories_using_fandom(session, fandom_id)
    if dependents:
        raise ConflictError(
            "No se puede eliminar: hay Historias que todavía usan este fandom",
            details={
                "fandom_id": str(fandom_id),
                "story_titles": [story.title for story, _link in dependents],
            },
        )
    async with _reference_node_session(session) as node_session:
        fandom = await _load_fandom(node_session, fandom_id)
        await node_session.delete(fandom)
        await node_session.commit()


@router.post(
    "/{fandom_id}/merge",
    response_model=FandomRead,
    summary="Fusiona un fandom duplicado dentro de este (operación revisable)",
)
async def merge_fandom_endpoint(
    fandom_id: uuid.UUID, payload: MergeFandomInput, session: ControlSessionDep
) -> FandomRead:
    """El duplicado nunca se borra: sus fichas, relaciones y fuentes se
    reasignan al fandom primario y queda archivado con ``status="merged"``
    (RF-05.1, mismo criterio que la fusión de personajes)."""
    if payload.duplicate_id == fandom_id:
        raise ValidationError("Un fandom no puede fusionarse consigo mismo")
    async with _reference_node_session(session) as node_session:
        primary = await _load_fandom(node_session, fandom_id)
        duplicate = await _load_fandom(node_session, payload.duplicate_id)
        await fandoms_repo.reassign_fandom_characters(
            node_session, from_fandom_id=duplicate.id, to_fandom_id=primary.id
        )
        await fandoms_repo.reassign_fandom_relationships(
            node_session, from_fandom_id=duplicate.id, to_fandom_id=primary.id
        )
        await fandoms_repo.reassign_fandom_sources(
            node_session, from_fandom_id=duplicate.id, to_fandom_id=primary.id
        )
        duplicate.status = "merged"
        duplicate.merged_into_id = primary.id
        duplicate.archived_at = utc_now()
        await node_session.commit()
        await node_session.refresh(primary)
        return FandomRead.model_validate(primary)


@router.get(
    "/{fandom_id}/sources",
    response_model=list[FandomSourceRead],
    summary="Lista fuentes del fandom",
)
async def list_fandom_sources_endpoint(
    fandom_id: uuid.UUID, session: ControlSessionDep
) -> list[FandomSourceRead]:
    async with _reference_node_session(session) as node_session:
        await _load_fandom(node_session, fandom_id)
        sources = await fandoms_repo.list_fandom_sources(node_session, fandom_id)
        return [FandomSourceRead.model_validate(s) for s in sources]


@router.post(
    "/{fandom_id}/sources",
    response_model=FandomSourceRead,
    summary="Registra una fuente del fandom",
)
async def create_fandom_source_endpoint(
    fandom_id: uuid.UUID, payload: CreateFandomSourceInput, session: ControlSessionDep
) -> FandomSourceRead:
    async with _reference_node_session(session) as node_session:
        await _load_fandom(node_session, fandom_id)
        source = FandomSource(
            id=new_uuid(),
            fandom_id=fandom_id,
            source_type=payload.source_type,
            location=payload.location,
            notes=payload.notes,
        )
        await fandoms_repo.add_fandom_source(node_session, source)
        await node_session.commit()
        await node_session.refresh(source)
        return FandomSourceRead.model_validate(source)


# ---------------------------------------------------------------------------
# Personajes base de fandom
# ---------------------------------------------------------------------------


@router.get(
    "/{fandom_id}/characters",
    response_model=Page[FandomCharacterRead],
    summary="Lista las fichas base de personaje de un fandom",
)
async def list_fandom_characters_endpoint(
    fandom_id: uuid.UUID,
    session: ControlSessionDep,
    pagination: PaginationDep,
    status: str | None = None,
    q: str | None = None,
) -> Page[FandomCharacterRead]:
    async with _reference_node_session(session) as node_session:
        await _load_fandom(node_session, fandom_id)
        characters, total = await fandoms_repo.list_fandom_characters(
            node_session,
            fandom_id=fandom_id,
            status=status,
            query=q,
            limit=pagination.limit,
            offset=pagination.offset,
        )
    return Page[FandomCharacterRead](
        items=[FandomCharacterRead.model_validate(c) for c in characters],
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
    )


@router.post(
    "/{fandom_id}/characters",
    response_model=CreateFandomCharacterResponse,
    summary="Crea una ficha base de personaje (detecta posibles duplicados)",
)
async def create_fandom_character_endpoint(
    fandom_id: uuid.UUID, payload: CreateFandomCharacterInput, session: ControlSessionDep
) -> CreateFandomCharacterResponse:
    async with _reference_node_session(session) as node_session:
        await _load_fandom(node_session, fandom_id)
        existing, _total = await fandoms_repo.list_fandom_characters(
            node_session, fandom_id=fandom_id, limit=500
        )
        duplicates = fandom_service.detect_duplicate_characters(
            payload.name, payload.aliases, existing
        )
        character = FandomCharacter(
            id=new_uuid(),
            fandom_id=fandom_id,
            name=payload.name,
            aliases=payload.aliases,
            profile=payload.profile,
            notes=payload.notes,
            origin=payload.origin,
        )
        await fandoms_repo.add_fandom_character(node_session, character)
        await node_session.commit()
        await node_session.refresh(character)
        return CreateFandomCharacterResponse(
            character=FandomCharacterRead.model_validate(character),
            duplicate_candidates=[
                DuplicateCandidateRead(entry_id=d.entry_id, name=d.name, similarity=d.similarity)
                for d in duplicates
            ],
        )


async def _load_fandom_character(
    node_session: AsyncSession, character_id: uuid.UUID
) -> FandomCharacter:
    character = await fandoms_repo.get_fandom_character(node_session, character_id)
    if character is None:
        raise NotFoundError(
            "El personaje base indicado no existe", details={"character_id": str(character_id)}
        )
    return character


@router.get(
    "/characters/{character_id}",
    response_model=FandomCharacterRead,
    summary="Consulta una ficha base de personaje",
)
async def get_fandom_character_endpoint(
    character_id: uuid.UUID, session: ControlSessionDep
) -> FandomCharacterRead:
    async with _reference_node_session(session) as node_session:
        character = await _load_fandom_character(node_session, character_id)
        return FandomCharacterRead.model_validate(character)


@router.patch(
    "/characters/{character_id}",
    response_model=FandomCharacterRead,
    summary="Edita una ficha base de personaje",
)
async def update_fandom_character_endpoint(
    character_id: uuid.UUID, payload: UpdateFandomCharacterInput, session: ControlSessionDep
) -> FandomCharacterRead:
    async with _reference_node_session(session) as node_session:
        character = await _load_fandom_character(node_session, character_id)
        data = payload.model_dump(exclude_unset=True)
        if data:
            character.history = [
                *character.history,
                fandom_service.history_snapshot(
                    change="edit",
                    by="user",
                    previous={"name": character.name, "profile": character.profile},
                ),
            ]
        for field_name, value in data.items():
            setattr(character, field_name, value)
        await node_session.commit()
        await node_session.refresh(character)
        return FandomCharacterRead.model_validate(character)


@router.post(
    "/characters/{character_id}/archive",
    response_model=FandomCharacterRead,
    summary="Archiva una ficha base de personaje",
)
async def archive_fandom_character_endpoint(
    character_id: uuid.UUID, session: ControlSessionDep, confirm: ConfirmationDep
) -> FandomCharacterRead:
    async with _reference_node_session(session) as node_session:
        character = await _load_fandom_character(node_session, character_id)
        character.status = "archived"
        character.archived_at = utc_now()
        await node_session.commit()
        await node_session.refresh(character)
        return FandomCharacterRead.model_validate(character)


@router.post(
    "/characters/{character_id}/discard",
    response_model=FandomCharacterRead,
    summary="Descarta una sugerencia o inferencia de IA (no un dato confirmado)",
)
async def discard_fandom_character_suggestion_endpoint(
    character_id: uuid.UUID, payload: DiscardSuggestionInput, session: ControlSessionDep
) -> FandomCharacterRead:
    async with _reference_node_session(session) as node_session:
        character = await _load_fandom_character(node_session, character_id)
        if character.origin not in ("ai_suggested", "ai_inferred"):
            raise ValidationError(
                "Solo se pueden descartar sugerencias o inferencias de IA, no datos confirmados",
                details={"origin": character.origin},
            )
        character.history = [
            *character.history,
            fandom_service.history_snapshot(
                change=f"discard_suggestion:{payload.reason or 'sin motivo indicado'}",
                by="user",
                previous={"status": character.status},
            ),
        ]
        character.status = "archived"
        character.archived_at = utc_now()
        await node_session.commit()
        await node_session.refresh(character)
        return FandomCharacterRead.model_validate(character)


@router.post(
    "/characters/{character_id}/merge",
    response_model=FandomCharacterRead,
    summary="Fusiona un duplicado dentro de esta ficha base (operación revisable)",
)
async def merge_fandom_character_endpoint(
    character_id: uuid.UUID, payload: MergeFandomCharacterInput, session: ControlSessionDep
) -> FandomCharacterRead:
    """El duplicado nunca se borra: queda archivado con ``status="merged"`` y
    enlazado a través de ``merged_into_id`` (RF-05.3, conserva procedencia)."""
    if payload.duplicate_id == character_id:
        raise ValidationError("Un personaje no puede fusionarse consigo mismo")
    async with _reference_node_session(session) as node_session:
        primary = await _load_fandom_character(node_session, character_id)
        duplicate = await _load_fandom_character(node_session, payload.duplicate_id)
        if duplicate.fandom_id != primary.fandom_id:
            raise ValidationError(
                "Solo se pueden fusionar personajes del mismo fandom",
                details={"primary_fandom_id": str(primary.fandom_id)},
            )
        primary.aliases = sorted(set(primary.aliases) | {duplicate.name} | set(duplicate.aliases))
        primary.history = [
            *primary.history,
            fandom_service.history_snapshot(
                change=f"merge:{duplicate.id}",
                by="user",
                previous={"aliases": primary.aliases},
            ),
        ]
        duplicate.status = "merged"
        duplicate.merged_into_id = primary.id
        duplicate.archived_at = utc_now()
        await node_session.commit()
        await node_session.refresh(primary)
        return FandomCharacterRead.model_validate(primary)


# ---------------------------------------------------------------------------
# Relaciones canónicas de fandom
# ---------------------------------------------------------------------------


@router.get(
    "/{fandom_id}/relationships",
    response_model=list[FandomRelationshipRead],
    summary="Lista relaciones canónicas del fandom",
)
async def list_fandom_relationships_endpoint(
    fandom_id: uuid.UUID, session: ControlSessionDep
) -> list[FandomRelationshipRead]:
    async with _reference_node_session(session) as node_session:
        await _load_fandom(node_session, fandom_id)
        relationships = await fandoms_repo.list_fandom_relationships(node_session, fandom_id)
        return [FandomRelationshipRead.model_validate(r) for r in relationships]


@router.post(
    "/{fandom_id}/relationships",
    response_model=FandomRelationshipRead,
    summary="Crea una relación canónica entre dos personajes base",
)
async def create_fandom_relationship_endpoint(
    fandom_id: uuid.UUID, payload: CreateFandomRelationshipInput, session: ControlSessionDep
) -> FandomRelationshipRead:
    async with _reference_node_session(session) as node_session:
        await _load_fandom(node_session, fandom_id)
        await _load_fandom_character(node_session, payload.from_character_id)
        await _load_fandom_character(node_session, payload.to_character_id)
        relationship = FandomRelationship(
            id=new_uuid(),
            fandom_id=fandom_id,
            from_character_id=payload.from_character_id,
            to_character_id=payload.to_character_id,
            kind=payload.kind,
            confirmation_state=payload.confirmation_state,
            notes=payload.notes,
        )
        await fandoms_repo.add_fandom_relationship(node_session, relationship)
        await node_session.commit()
        await node_session.refresh(relationship)
        return FandomRelationshipRead.model_validate(relationship)


# ---------------------------------------------------------------------------
# Asociación de fandoms a una Historia
# ---------------------------------------------------------------------------


@story_router.get(
    "/{story_id}/fandoms",
    response_model=list[StoryFandomRead],
    summary="Lista los fandoms asociados a una Historia",
)
async def list_story_fandoms_endpoint(
    story_id: uuid.UUID, session: ControlSessionDep
) -> list[StoryFandomRead]:
    async with _story_node_session(session, story_id) as node_session:
        links = await fandoms_repo.list_story_fandoms(node_session, story_id)

    reads: list[StoryFandomRead] = []
    async with _reference_node_session(session) as ref_session:
        for link in links:
            fandom = await fandoms_repo.get_fandom(ref_session, link.fandom_id)
            reads.append(
                StoryFandomRead(
                    id=link.id,
                    story_id=link.story_id,
                    fandom_id=link.fandom_id,
                    local_notes=link.local_notes,
                    created_at=link.created_at,
                    fandom=FandomRead.model_validate(fandom) if fandom else None,
                )
            )
    return reads


@story_router.post(
    "/{story_id}/fandoms",
    response_model=StoryFandomRead,
    summary="Asocia un fandom existente a una Historia",
)
async def link_story_fandom_endpoint(
    story_id: uuid.UUID, payload: LinkFandomInput, session: ControlSessionDep
) -> StoryFandomRead:
    async with _reference_node_session(session) as ref_session:
        fandom = await _load_fandom(ref_session, payload.fandom_id)

    async with _story_node_session(session, story_id) as node_session:
        existing = await fandoms_repo.get_story_fandom_by_fandom_id(
            node_session, story_id, payload.fandom_id
        )
        if existing is not None:
            raise ConflictError(
                "Este fandom ya está asociado a la Historia",
                details={"story_fandom_id": str(existing.id)},
            )
        link = StoryFandom(
            id=new_uuid(),
            story_id=story_id,
            fandom_id=payload.fandom_id,
            local_notes=payload.local_notes,
        )
        await fandoms_repo.add_story_fandom(node_session, link)
        await node_session.commit()
        await node_session.refresh(link)
        return StoryFandomRead(
            id=link.id,
            story_id=link.story_id,
            fandom_id=link.fandom_id,
            local_notes=link.local_notes,
            created_at=link.created_at,
            fandom=FandomRead.model_validate(fandom),
        )


@story_router.delete(
    "/{story_id}/fandoms/{link_id}",
    status_code=204,
    summary="Desasocia un fandom de una Historia (no afecta a la ficha base)",
)
async def unlink_story_fandom_endpoint(
    story_id: uuid.UUID, link_id: uuid.UUID, session: ControlSessionDep, confirm: ConfirmationDep
) -> None:
    async with _story_node_session(session, story_id) as node_session:
        link = await fandoms_repo.get_story_fandom(node_session, story_id, link_id)
        if link is None:
            raise NotFoundError(
                "La asociación indicada no existe", details={"story_fandom_id": str(link_id)}
            )
        await fandoms_repo.delete_story_fandom(node_session, link)
        await node_session.commit()


# ---------------------------------------------------------------------------
# Personajes de una Historia (adaptaciones y originales)
# ---------------------------------------------------------------------------


async def _build_character_view(
    session: ControlSessionDep, character: StoryCharacter
) -> EffectiveCharacterRead:
    base_profile: dict[str, object] | None = None
    if character.base_character_id is not None:
        async with _reference_node_session(session) as ref_session:
            base = await fandoms_repo.get_fandom_character(ref_session, character.base_character_id)
            base_profile = base.profile if base is not None else None
    view = fandom_service.merge_character_view(
        base_profile=base_profile, overrides=character.overrides
    )
    return EffectiveCharacterRead(
        base=view.base, overrides=view.overrides, effective=view.effective
    )


@story_router.get(
    "/{story_id}/characters",
    response_model=Page[StoryCharacterRead],
    summary="Lista los personajes (adaptaciones y originales) de una Historia",
)
async def list_story_characters_endpoint(
    story_id: uuid.UUID,
    session: ControlSessionDep,
    pagination: PaginationDep,
    kind: str | None = None,
    status: str | None = None,
    q: str | None = None,
) -> Page[StoryCharacterRead]:
    async with _story_node_session(session, story_id) as node_session:
        characters, total = await fandoms_repo.list_story_characters(
            node_session,
            story_id,
            kind=kind,
            status=status,
            query=q,
            limit=pagination.limit,
            offset=pagination.offset,
        )
    return Page[StoryCharacterRead](
        items=[StoryCharacterRead.model_validate(c) for c in characters],
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
    )


@story_router.post(
    "/{story_id}/characters",
    response_model=StoryCharacterRead,
    summary="Crea un personaje en la Historia (adaptación u original)",
)
async def create_story_character_endpoint(
    story_id: uuid.UUID, payload: CreateStoryCharacterInput, session: ControlSessionDep
) -> StoryCharacterRead:
    if payload.base_character_id is not None:
        async with _reference_node_session(session) as ref_session:
            await _load_fandom_character(ref_session, payload.base_character_id)

    async with _story_node_session(session, story_id) as node_session:
        character = StoryCharacter(
            id=new_uuid(),
            story_id=story_id,
            base_character_id=payload.base_character_id,
            name=payload.name,
            kind="adaptation" if payload.base_character_id is not None else "original",
            profile=payload.profile,
            overrides=payload.overrides,
            notes=payload.notes,
            origin=payload.origin,
        )
        await fandoms_repo.add_story_character(node_session, character)
        await node_session.commit()
        await node_session.refresh(character)
        result = StoryCharacterRead.model_validate(character)
    result.view = await _build_character_view(session, character)
    return result


async def _load_story_character(
    node_session: AsyncSession, story_id: uuid.UUID, character_id: uuid.UUID
) -> StoryCharacter:
    character = await fandoms_repo.get_story_character(node_session, story_id, character_id)
    if character is None:
        raise NotFoundError(
            "El personaje indicado no existe", details={"character_id": str(character_id)}
        )
    return character


@story_router.get(
    "/{story_id}/characters/{character_id}",
    response_model=StoryCharacterRead,
    summary="Consulta un personaje de la Historia (ficha base + overrides)",
)
async def get_story_character_endpoint(
    story_id: uuid.UUID, character_id: uuid.UUID, session: ControlSessionDep
) -> StoryCharacterRead:
    async with _story_node_session(session, story_id) as node_session:
        character = await _load_story_character(node_session, story_id, character_id)
        result = StoryCharacterRead.model_validate(character)
    result.view = await _build_character_view(session, character)
    return result


@story_router.patch(
    "/{story_id}/characters/{character_id}",
    response_model=StoryCharacterRead,
    summary="Corrige un personaje de la Historia (nunca toca la ficha base)",
)
async def update_story_character_endpoint(
    story_id: uuid.UUID,
    character_id: uuid.UUID,
    payload: UpdateStoryCharacterInput,
    session: ControlSessionDep,
) -> StoryCharacterRead:
    async with _story_node_session(session, story_id) as node_session:
        character = await _load_story_character(node_session, story_id, character_id)
        data = payload.model_dump(exclude_unset=True)
        for field_name, value in data.items():
            setattr(character, field_name, value)
        await node_session.commit()
        await node_session.refresh(character)
        result = StoryCharacterRead.model_validate(character)
    result.view = await _build_character_view(session, character)
    return result


@story_router.post(
    "/{story_id}/characters/{character_id}/archive",
    response_model=StoryCharacterRead,
    summary="Archiva un personaje de la Historia",
)
async def archive_story_character_endpoint(
    story_id: uuid.UUID,
    character_id: uuid.UUID,
    session: ControlSessionDep,
    confirm: ConfirmationDep,
) -> StoryCharacterRead:
    async with _story_node_session(session, story_id) as node_session:
        character = await _load_story_character(node_session, story_id, character_id)
        character.status = "archived"
        character.archived_at = utc_now()
        await node_session.commit()
        await node_session.refresh(character)
        return StoryCharacterRead.model_validate(character)


@story_router.post(
    "/{story_id}/characters/{character_id}/discard",
    response_model=StoryCharacterRead,
    summary="Descarta una sugerencia o inferencia de IA (no un dato confirmado)",
)
async def discard_story_character_suggestion_endpoint(
    story_id: uuid.UUID,
    character_id: uuid.UUID,
    payload: DiscardSuggestionInput,
    session: ControlSessionDep,
) -> StoryCharacterRead:
    del payload  # El motivo no tiene dónde registrarse: StoryCharacter no tiene `history`.
    async with _story_node_session(session, story_id) as node_session:
        character = await _load_story_character(node_session, story_id, character_id)
        if character.origin not in ("ai_suggested", "ai_inferred"):
            raise ValidationError(
                "Solo se pueden descartar sugerencias o inferencias de IA, no datos confirmados",
                details={"origin": character.origin},
            )
        character.status = "archived"
        character.archived_at = utc_now()
        await node_session.commit()
        await node_session.refresh(character)
        return StoryCharacterRead.model_validate(character)


@story_router.post(
    "/{story_id}/characters/{character_id}/promote-to-fandom",
    response_model=StoryCharacterRead,
    summary="Incorpora al fandom un personaje original de esta Historia",
)
async def promote_story_character_endpoint(
    story_id: uuid.UUID,
    character_id: uuid.UUID,
    payload: PromoteStoryCharacterInput,
    session: ControlSessionDep,
) -> StoryCharacterRead:
    """Crea la ficha base en el nodo de referencia y enlaza la adaptación.

    Son dos escrituras en dos nodos distintos (el de referencia de fandoms y
    el de esta Historia), no una única transacción (``modelo-datos.md``
    §5.3.1: no se asume que una transacción abarque varias instancias
    PostgreSQL independientes). Se crea primero la ficha base porque, si el
    segundo paso fallara, queda una ficha huérfana pero inofensiva en el
    fandom en vez de una Historia con un enlace roto.
    """
    async with _story_node_session(session, story_id) as node_session:
        character = await _load_story_character(node_session, story_id, character_id)
        if character.kind != "original" or character.base_character_id is not None:
            raise ValidationError(
                "Solo se pueden incorporar al fandom personajes originales sin ficha base"
            )

    async with _reference_node_session(session) as ref_session:
        fandom = await _load_fandom(ref_session, payload.fandom_id)
        base_character = FandomCharacter(
            id=new_uuid(),
            fandom_id=fandom.id,
            name=character.name,
            profile=character.profile,
            notes=character.notes,
            origin="user_confirmed",
        )
        await fandoms_repo.add_fandom_character(ref_session, base_character)
        await ref_session.commit()
        await ref_session.refresh(base_character)

    async with _story_node_session(session, story_id) as node_session:
        character = await _load_story_character(node_session, story_id, character_id)
        character.base_character_id = base_character.id
        character.kind = "adaptation"
        await node_session.commit()
        await node_session.refresh(character)
        result = StoryCharacterRead.model_validate(character)
    result.view = await _build_character_view(session, character)
    return result


# ---------------------------------------------------------------------------
# Relaciones dentro de una Historia
# ---------------------------------------------------------------------------


@story_router.get(
    "/{story_id}/relationships",
    response_model=list[StoryRelationshipRead],
    summary="Lista las relaciones entre personajes de una Historia",
)
async def list_story_relationships_endpoint(
    story_id: uuid.UUID, session: ControlSessionDep, character_id: uuid.UUID | None = None
) -> list[StoryRelationshipRead]:
    async with _story_node_session(session, story_id) as node_session:
        relationships = await fandoms_repo.list_story_relationships(
            node_session, story_id, character_id=character_id
        )
        return [StoryRelationshipRead.model_validate(r) for r in relationships]


@story_router.post(
    "/{story_id}/relationships",
    response_model=StoryRelationshipRead,
    summary="Crea una relación entre dos personajes de la Historia",
)
async def create_story_relationship_endpoint(
    story_id: uuid.UUID, payload: CreateStoryRelationshipInput, session: ControlSessionDep
) -> StoryRelationshipRead:
    async with _story_node_session(session, story_id) as node_session:
        await _load_story_character(node_session, story_id, payload.from_character_id)
        await _load_story_character(node_session, story_id, payload.to_character_id)
        relationship = StoryRelationship(
            id=new_uuid(),
            story_id=story_id,
            from_character_id=payload.from_character_id,
            to_character_id=payload.to_character_id,
            kind=payload.kind,
            perspective=payload.perspective,
            confirmation_state=payload.confirmation_state,
            notes=payload.notes,
        )
        await fandoms_repo.add_story_relationship(node_session, relationship)
        await node_session.commit()
        await node_session.refresh(relationship)
        return StoryRelationshipRead.model_validate(relationship)


@story_router.patch(
    "/{story_id}/relationships/{relationship_id}",
    response_model=StoryRelationshipRead,
    summary="Corrige una relación, admite perspectivas asimétricas y evolución",
)
async def update_story_relationship_endpoint(
    story_id: uuid.UUID,
    relationship_id: uuid.UUID,
    payload: UpdateStoryRelationshipInput,
    session: ControlSessionDep,
) -> StoryRelationshipRead:
    async with _story_node_session(session, story_id) as node_session:
        relationship = await fandoms_repo.get_story_relationship(
            node_session, story_id, relationship_id
        )
        if relationship is None:
            raise NotFoundError(
                "La relación indicada no existe", details={"relationship_id": str(relationship_id)}
            )
        data = payload.model_dump(exclude_unset=True, exclude={"add_evolution_event"})
        for field_name, value in data.items():
            setattr(relationship, field_name, value)
        if payload.add_evolution_event:
            relationship.evolution = [
                *relationship.evolution,
                {"at": utc_now().isoformat(), "description": payload.add_evolution_event},
            ]
        await node_session.commit()
        await node_session.refresh(relationship)
        return StoryRelationshipRead.model_validate(relationship)


__all__ = ["router", "story_router"]
