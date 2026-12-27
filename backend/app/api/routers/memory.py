"""Endpoints de memoria narrativa y resúmenes de conversación (Fase 4).

Anidados bajo la Historia (``/stories/{story_id}/...``), igual que
conversaciones y mensajes: el contenido vive en el Storage Node de la
Historia y toda operación toca un único nodo (ADR-0008).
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
from app.api.schemas.memory import (
    ApproveMemoryEntryInput,
    ClassificationRead,
    ConversationSummaryRead,
    CreateMemoryEntryInput,
    CreateMemoryEntryResponse,
    MemoryEntryRead,
    PromoteMemoryEntryInput,
    RegenerateSummaryInput,
    RejectMemoryEntryInput,
    UpdateMemoryEntryInput,
    UpdateSummaryInput,
)
from app.api.services import ai_service, memory_service, summary_service
from app.core.exceptions import InvalidStateTransitionError, NotFoundError, ValidationError
from app.database import router as storage_router
from app.database.control_db.models import StorageNode
from app.database.nodes.models import MemoryEntry
from app.database.repositories import conversations as conversations_repo
from app.database.repositories import memory as memory_repo
from app.modules.ai.gateway import get_gateway
from app.shared.types import PersistenceInfo
from app.shared.utils import new_uuid, utc_now

router = APIRouter(prefix="/stories", tags=["memoria"], dependencies=[AccountGuard])


@contextlib.asynccontextmanager
async def _story_node_session(
    session: AsyncSession, story_id: uuid.UUID
) -> AsyncIterator[tuple[StorageNode, AsyncSession]]:
    node, connection = await storage_router.resolve_story_connection(session, story_id)
    async with storage_router.open_node_session(connection) as node_session:
        yield node, node_session


def _entry_read(entry: MemoryEntry) -> MemoryEntryRead:
    return MemoryEntryRead.model_validate(entry)


async def _load_entry(
    node_session: AsyncSession, story_id: uuid.UUID, entry_id: uuid.UUID
) -> MemoryEntry:
    entry = await memory_repo.get_entry(node_session, story_id, entry_id)
    if entry is None:
        raise NotFoundError(
            "La entrada de memoria indicada no existe", details={"entry_id": str(entry_id)}
        )
    return entry


async def _create_entry(
    node_session: AsyncSession,
    *,
    node: StorageNode,
    story_id: uuid.UUID,
    conversation_id: uuid.UUID | None,
    scope: str,
    payload: CreateMemoryEntryInput,
) -> CreateMemoryEntryResponse:
    if scope == "conversation" and conversation_id is not None:
        conversation = await conversations_repo.get_conversation(
            node_session, story_id, conversation_id
        )
        if conversation is None:
            raise NotFoundError(
                "La conversación indicada no existe",
                details={"conversation_id": str(conversation_id)},
            )

    existing_confirmed = await memory_repo.list_confirmed_subjects(
        node_session, story_id, scope=scope, conversation_id=conversation_id
    )
    entry, classification = memory_service.build_entry_from_content(
        story_id=story_id,
        conversation_id=conversation_id,
        scope=scope,  # type: ignore[arg-type]
        content=payload.content,
        entry_type=payload.entry_type,
        author=payload.author,
        source=payload.source,
        requested_status=payload.requested_status,
        existing_confirmed=existing_confirmed,
    )
    await memory_repo.add_entry(node_session, entry)
    await node_session.commit()
    await node_session.refresh(entry)

    return CreateMemoryEntryResponse(
        entry=_entry_read(entry),
        classification=ClassificationRead(
            decision=classification.decision,
            reasons=classification.reasons,
            contradictions=[c.entry_id for c in classification.contradictions],
            notes=classification.notes,
        ),
        persistence=PersistenceInfo(confirmed=True, node_id=node.id),
    )


# ---------------------------------------------------------------------------
# Memoria de Historia (compartida)
# ---------------------------------------------------------------------------


@router.get(
    "/{story_id}/memory",
    response_model=Page[MemoryEntryRead],
    summary="Lista la memoria de una Historia",
)
async def list_memory_endpoint(
    story_id: uuid.UUID,
    session: ControlSessionDep,
    pagination: PaginationDep,
    scope: str | None = None,
    conversation_id: uuid.UUID | None = None,
    entry_type: str | None = None,
    status: str | None = None,
    q: str | None = None,
) -> Page[MemoryEntryRead]:
    """Memoria filtrable por alcance, conversación, tipo, estado o texto."""
    async with _story_node_session(session, story_id) as (_node, node_session):
        entries, total = await memory_repo.list_entries(
            node_session,
            story_id,
            scope=scope,
            conversation_id=conversation_id,
            entry_type=entry_type,
            status=status,
            query=q,
            limit=pagination.limit,
            offset=pagination.offset,
        )
    return Page[MemoryEntryRead](
        items=[_entry_read(entry) for entry in entries],
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
    )


@router.post(
    "/{story_id}/memory",
    response_model=CreateMemoryEntryResponse,
    summary="Crea una entrada de memoria compartida de Historia",
)
async def create_story_memory_endpoint(
    story_id: uuid.UUID, payload: CreateMemoryEntryInput, session: ControlSessionDep
) -> CreateMemoryEntryResponse:
    async with _story_node_session(session, story_id) as (node, node_session):
        return await _create_entry(
            node_session,
            node=node,
            story_id=story_id,
            conversation_id=None,
            scope="story",
            payload=payload,
        )


@router.post(
    "/{story_id}/conversations/{conversation_id}/memory",
    response_model=CreateMemoryEntryResponse,
    summary="Crea una entrada de memoria de una conversación",
)
async def create_conversation_memory_endpoint(
    story_id: uuid.UUID,
    conversation_id: uuid.UUID,
    payload: CreateMemoryEntryInput,
    session: ControlSessionDep,
) -> CreateMemoryEntryResponse:
    async with _story_node_session(session, story_id) as (node, node_session):
        return await _create_entry(
            node_session,
            node=node,
            story_id=story_id,
            conversation_id=conversation_id,
            scope="conversation",
            payload=payload,
        )


@router.get(
    "/{story_id}/memory/{entry_id}",
    response_model=MemoryEntryRead,
    summary="Consulta una entrada de memoria",
)
async def get_memory_entry_endpoint(
    story_id: uuid.UUID, entry_id: uuid.UUID, session: ControlSessionDep
) -> MemoryEntryRead:
    async with _story_node_session(session, story_id) as (_node, node_session):
        entry = await _load_entry(node_session, story_id, entry_id)
        return _entry_read(entry)


@router.patch(
    "/{story_id}/memory/{entry_id}",
    response_model=MemoryEntryRead,
    summary="Corrige una entrada de memoria existente",
)
async def update_memory_entry_endpoint(
    story_id: uuid.UUID,
    entry_id: uuid.UUID,
    payload: UpdateMemoryEntryInput,
    session: ControlSessionDep,
) -> MemoryEntryRead:
    """Corrige contenido o estado. No sustituye el flujo de aprobación."""
    async with _story_node_session(session, story_id) as (_node, node_session):
        entry = await _load_entry(node_session, story_id, entry_id)
        if entry.status == "pending_approval":
            raise InvalidStateTransitionError(
                "La entrada está pendiente de aprobación: usa approve o reject",
                details={"entry_id": str(entry_id)},
            )
        data = payload.model_dump(exclude_unset=True)
        if data:
            memory_service.apply_history(
                entry, memory_service.history_snapshot(entry, change="correction", by="user")
            )
        if "content" in data and data["content"] is not None:
            entry.content = data["content"]
        if "entry_type" in data and data["entry_type"] is not None:
            entry.entry_type = data["entry_type"]
        if "status" in data and data["status"] is not None:
            entry.status = data["status"]
        await node_session.commit()
        await node_session.refresh(entry)
        return _entry_read(entry)


@router.delete(
    "/{story_id}/memory/{entry_id}",
    response_model=MemoryEntryRead,
    summary="Descarta una entrada de memoria (no se elimina en silencio)",
)
async def discard_memory_entry_endpoint(
    story_id: uuid.UUID, entry_id: uuid.UUID, session: ControlSessionDep, confirm: ConfirmationDep
) -> MemoryEntryRead:
    """Marca la entrada como ``discarded``: conserva el registro y su historial."""
    async with _story_node_session(session, story_id) as (_node, node_session):
        entry = await _load_entry(node_session, story_id, entry_id)
        memory_service.apply_history(
            entry, memory_service.history_snapshot(entry, change="discard", by="user")
        )
        entry.status = "discarded"
        await node_session.commit()
        await node_session.refresh(entry)
        return _entry_read(entry)


@router.post(
    "/{story_id}/memory/{entry_id}/approve",
    response_model=MemoryEntryRead,
    summary="Aprueba una propuesta de memoria pendiente",
)
async def approve_memory_entry_endpoint(
    story_id: uuid.UUID,
    entry_id: uuid.UUID,
    payload: ApproveMemoryEntryInput,
    session: ControlSessionDep,
) -> MemoryEntryRead:
    async with _story_node_session(session, story_id) as (_node, node_session):
        entry = await _load_entry(node_session, story_id, entry_id)
        if entry.status != "pending_approval":
            raise InvalidStateTransitionError(
                "Solo una entrada pendiente de aprobación puede aprobarse",
                details={"entry_id": str(entry_id), "status": entry.status},
            )
        memory_service.apply_history(
            entry, memory_service.history_snapshot(entry, change="approve", by="user")
        )
        if payload.content:
            entry.content = payload.content
        entry.status = payload.status or ("stable" if entry.scope == "story" else "contextual")
        entry.approved = True
        entry.approved_at = utc_now()
        await node_session.commit()
        await node_session.refresh(entry)
        return _entry_read(entry)


@router.post(
    "/{story_id}/memory/{entry_id}/reject",
    response_model=MemoryEntryRead,
    summary="Rechaza una propuesta de memoria pendiente",
)
async def reject_memory_entry_endpoint(
    story_id: uuid.UUID,
    entry_id: uuid.UUID,
    payload: RejectMemoryEntryInput,
    session: ControlSessionDep,
) -> MemoryEntryRead:
    async with _story_node_session(session, story_id) as (_node, node_session):
        entry = await _load_entry(node_session, story_id, entry_id)
        if entry.status != "pending_approval":
            raise InvalidStateTransitionError(
                "Solo una entrada pendiente de aprobación puede rechazarse",
                details={"entry_id": str(entry_id), "status": entry.status},
            )
        memory_service.apply_history(
            entry,
            memory_service.history_snapshot(entry, change=payload.reason or "reject", by="user"),
        )
        entry.status = "discarded"
        await node_session.commit()
        await node_session.refresh(entry)
        return _entry_read(entry)


@router.post(
    "/{story_id}/memory/{entry_id}/promote",
    response_model=CreateMemoryEntryResponse,
    summary="Propone promover una nota de conversación a memoria de Historia",
)
async def promote_memory_entry_endpoint(
    story_id: uuid.UUID,
    entry_id: uuid.UUID,
    payload: PromoteMemoryEntryInput,
    session: ControlSessionDep,
) -> CreateMemoryEntryResponse:
    """Crea una propuesta de Historia a partir de una nota de conversación.

    La nota original se conserva intacta: la promoción nunca la borra ni la
    mueve en silencio (RF-04.2, RF-04.6). Siempre exige aprobación, aunque el
    contenido fuera de bajo riesgo: cambiar el alcance a toda la Historia es un
    cambio importante.
    """
    async with _story_node_session(session, story_id) as (node, node_session):
        source = await _load_entry(node_session, story_id, entry_id)
        if source.scope != "conversation":
            raise ValidationError(
                "Solo una entrada de memoria de conversación puede promoverse",
                details={"entry_id": str(entry_id), "scope": source.scope},
            )
        proposal = MemoryEntry(
            id=new_uuid(),
            story_id=story_id,
            conversation_id=None,
            scope="story",
            entry_type=source.entry_type,
            status="pending_approval",
            content=source.content,
            source=f"promoted_from:{source.id}",
            author="user",
            approved=False,
            related_entry_ids=[str(source.id)],
            classification_notes=[
                f"Propuesta de promover la nota de conversación {source.id} a memoria "
                "compartida de Historia; requiere aprobación explícita.",
                f"Estado sugerido al aprobar: {payload.status}.",
            ],
        )
        await memory_repo.add_entry(node_session, proposal)
        await node_session.commit()
        await node_session.refresh(proposal)
        return CreateMemoryEntryResponse(
            entry=_entry_read(proposal),
            classification=ClassificationRead(
                decision="propose",
                reasons=["La promoción de conversación a Historia siempre requiere aprobación."],
                notes=[],
            ),
            persistence=PersistenceInfo(confirmed=True, node_id=node.id),
        )


# ---------------------------------------------------------------------------
# Resumen automático de conversación
# ---------------------------------------------------------------------------


@router.get(
    "/{story_id}/conversations/{conversation_id}/summary",
    response_model=ConversationSummaryRead,
    summary="Consulta el resumen vigente de una conversación",
)
async def get_conversation_summary_endpoint(
    story_id: uuid.UUID, conversation_id: uuid.UUID, session: ControlSessionDep
) -> ConversationSummaryRead:
    async with _story_node_session(session, story_id) as (_node, node_session):
        conversation = await conversations_repo.get_conversation(
            node_session, story_id, conversation_id
        )
        if conversation is None:
            raise NotFoundError(
                "La conversación indicada no existe",
                details={"conversation_id": str(conversation_id)},
            )
        return ConversationSummaryRead(
            conversation_id=conversation.id,
            summary=conversation.summary,
            summary_version=conversation.summary_version,
            summarized_through_sequence=conversation.summarized_through_sequence,
            summary_updated_at=conversation.summary_updated_at,
        )


@router.patch(
    "/{story_id}/conversations/{conversation_id}/summary",
    response_model=ConversationSummaryRead,
    summary="Corrige manualmente el texto del resumen vigente",
)
async def update_conversation_summary_endpoint(
    story_id: uuid.UUID,
    conversation_id: uuid.UUID,
    payload: UpdateSummaryInput,
    session: ControlSessionDep,
) -> ConversationSummaryRead:
    """Permite inspeccionar y corregir el resumen generado automáticamente.

    No vuelve a procesar mensajes ni avanza ``summarized_through_sequence``
    (eso sigue siendo responsabilidad exclusiva de la regeneración
    automática/bajo demanda); solo corrige la redacción del texto vigente.
    """
    async with _story_node_session(session, story_id) as (_node, node_session):
        conversation = await conversations_repo.get_conversation(
            node_session, story_id, conversation_id
        )
        if conversation is None:
            raise NotFoundError(
                "La conversación indicada no existe",
                details={"conversation_id": str(conversation_id)},
            )
        summary_service.apply_manual_correction(conversation, summary=payload.summary)
        await node_session.commit()
        await node_session.refresh(conversation)
        return ConversationSummaryRead(
            conversation_id=conversation.id,
            summary=conversation.summary,
            summary_version=conversation.summary_version,
            summarized_through_sequence=conversation.summarized_through_sequence,
            summary_updated_at=conversation.summary_updated_at,
        )


@router.post(
    "/{story_id}/conversations/{conversation_id}/summary/regenerate",
    response_model=ConversationSummaryRead,
    summary="Regenera el resumen de una conversación bajo demanda",
)
async def regenerate_conversation_summary_endpoint(
    story_id: uuid.UUID,
    conversation_id: uuid.UUID,
    payload: RegenerateSummaryInput,
    session: ControlSessionDep,
) -> ConversationSummaryRead:
    model = await ai_service.resolve_model(session, payload.model_id)
    gateway = get_gateway()
    gateway.ensure_ready(model)

    async with _story_node_session(session, story_id) as (_node, node_session):
        conversation = await conversations_repo.get_conversation(
            node_session, story_id, conversation_id
        )
        if conversation is None:
            raise NotFoundError(
                "La conversación indicada no existe",
                details={"conversation_id": str(conversation_id)},
            )
        messages, _total = await conversations_repo.list_messages(
            node_session, story_id, conversation_id, limit=500, ascending=True
        )
        through = conversation.summarized_through_sequence
        new_messages = [m for m in messages if m.sequence > through]
        if not new_messages:
            return ConversationSummaryRead(
                conversation_id=conversation.id,
                summary=conversation.summary,
                summary_version=conversation.summary_version,
                summarized_through_sequence=conversation.summarized_through_sequence,
                summary_updated_at=conversation.summary_updated_at,
            )
        summary_text = await summary_service.generate_summary(
            gateway, model, previous_summary=conversation.summary, new_messages=new_messages
        )
        through = new_messages[-1].sequence
        summary_service.apply_summary(conversation, summary=summary_text, through_sequence=through)
        await node_session.commit()
        await node_session.refresh(conversation)
        return ConversationSummaryRead(
            conversation_id=conversation.id,
            summary=conversation.summary,
            summary_version=conversation.summary_version,
            summarized_through_sequence=conversation.summarized_through_sequence,
            summary_updated_at=conversation.summary_updated_at,
        )


__all__ = ["router"]
