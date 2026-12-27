"""Endpoints de conversaciones, mensajes y actividad (contrato §9).

Las rutas se anidan bajo la Historia (``/stories/{story_id}/...``): el contenido
narrativo vive en el Storage Node correspondiente y el Storage Router necesita la
Historia para resolver el nodo. Todas las operaciones tocan **un único nodo**, de
modo que no requieren saga (ADR-0008) y confirman la persistencia en la respuesta.
"""

from __future__ import annotations

import contextlib
import uuid
from collections.abc import AsyncIterator

from fastapi import APIRouter, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import (
    AccountGuard,
    ConfirmationDep,
    ControlSessionDep,
    PaginationDep,
)
from app.api.schemas.common import Page
from app.api.schemas.conversation import (
    ConversationActivityItem,
    ConversationRead,
    ConversationUpdateResponse,
    CreateConversationInput,
    CreateConversationResponse,
    CreateMessageInput,
    CreateMessageResponse,
    MessageRead,
    UpdateConversationInput,
    UpdateMessageInput,
    UpdateMessageResponse,
)
from app.api.services import conversation_service
from app.core.exceptions import NotFoundError
from app.database import router as storage_router
from app.database.control_db.models import StorageNode
from app.database.nodes.models import Conversation, Message
from app.database.repositories import conversations as conversations_repo
from app.shared.types import PersistenceInfo
from app.shared.utils import utc_now

router = APIRouter(prefix="/stories", tags=["conversaciones"], dependencies=[AccountGuard])

_ARCHIVED = "archived"
_ACTIVE = "active"


@contextlib.asynccontextmanager
async def _story_node_session(
    session: AsyncSession, story_id: uuid.UUID
) -> AsyncIterator[tuple[StorageNode, AsyncSession]]:
    """Resuelve el nodo de una Historia y abre su sesión narrativa."""
    node, connection = await storage_router.resolve_story_connection(session, story_id)
    async with storage_router.open_node_session(connection) as node_session:
        yield node, node_session


async def _load_conversation(
    node_session: AsyncSession, story_id: uuid.UUID, conversation_id: uuid.UUID
) -> Conversation:
    """Carga una conversación de la Historia o falla con 404."""
    conversation = await conversations_repo.get_conversation(
        node_session, story_id, conversation_id
    )
    if conversation is None:
        raise NotFoundError(
            "La conversación indicada no existe",
            details={"conversation_id": str(conversation_id)},
        )
    return conversation


# ---------------------------------------------------------------------------
# Conversaciones
# ---------------------------------------------------------------------------


@router.get(
    "/{story_id}/conversations",
    response_model=Page[ConversationRead],
    summary="Lista las conversaciones de una Historia",
)
async def list_conversations_endpoint(
    story_id: uuid.UUID,
    session: ControlSessionDep,
    pagination: PaginationDep,
    status_filter: str | None = None,
    q: str | None = None,
    sort: str | None = "-last_activity_at",
) -> Page[ConversationRead]:
    """Lista las conversaciones con filtros y recuento de mensajes."""
    async with _story_node_session(session, story_id) as (_node, node_session):
        conversations, total = await conversations_repo.list_conversations(
            node_session,
            story_id,
            status=status_filter,
            query=q,
            limit=pagination.limit,
            offset=pagination.offset,
            sort=sort,
        )
        counts = await conversations_repo.count_messages_by_conversations(
            node_session, [conversation.id for conversation in conversations]
        )
        items = [
            conversation_service.conversation_read(conversation, counts.get(conversation.id, 0))
            for conversation in conversations
        ]
    return Page[ConversationRead](
        items=items, total=total, limit=pagination.limit, offset=pagination.offset
    )


@router.post(
    "/{story_id}/conversations",
    response_model=CreateConversationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Crea una conversación",
)
async def create_conversation_endpoint(
    story_id: uuid.UUID,
    payload: CreateConversationInput,
    session: ControlSessionDep,
) -> CreateConversationResponse:
    """Crea una conversación dentro de la Historia."""
    async with _story_node_session(session, story_id) as (node, node_session):
        conversation = Conversation(
            story_id=story_id,
            title=payload.title,
            purpose=payload.purpose,
            status=_ACTIVE,
        )
        await conversations_repo.add_conversation(node_session, conversation)
        await node_session.commit()
        await node_session.refresh(conversation)
        read = conversation_service.conversation_read(conversation)
    return CreateConversationResponse(
        conversation=read, persistence=PersistenceInfo(confirmed=True, node_id=node.id)
    )


@router.get(
    "/{story_id}/conversations/{conversation_id}",
    response_model=ConversationRead,
    summary="Consulta una conversación",
)
async def get_conversation_endpoint(
    story_id: uuid.UUID, conversation_id: uuid.UUID, session: ControlSessionDep
) -> ConversationRead:
    """Devuelve una conversación con el recuento de sus mensajes."""
    async with _story_node_session(session, story_id) as (_node, node_session):
        conversation = await _load_conversation(node_session, story_id, conversation_id)
        count = await conversations_repo.count_messages(node_session, conversation_id)
        return conversation_service.conversation_read(conversation, count)


@router.patch(
    "/{story_id}/conversations/{conversation_id}",
    response_model=ConversationUpdateResponse,
    summary="Edita una conversación",
)
async def update_conversation_endpoint(
    story_id: uuid.UUID,
    conversation_id: uuid.UUID,
    payload: UpdateConversationInput,
    session: ControlSessionDep,
) -> ConversationUpdateResponse:
    """Cambia el título o el propósito de una conversación."""
    data = payload.model_dump(exclude_unset=True)
    async with _story_node_session(session, story_id) as (node, node_session):
        conversation = await _load_conversation(node_session, story_id, conversation_id)
        if data.get("title") is not None:
            conversation.title = data["title"]
        if "purpose" in data:
            conversation.purpose = data["purpose"]
        conversation.updated_at = utc_now()
        await node_session.commit()
        await node_session.refresh(conversation)
        count = await conversations_repo.count_messages(node_session, conversation_id)
        read = conversation_service.conversation_read(conversation, count)
    return ConversationUpdateResponse(
        **read.model_dump(), persistence=PersistenceInfo(confirmed=True, node_id=node.id)
    )


async def _set_conversation_status(
    session: AsyncSession,
    story_id: uuid.UUID,
    conversation_id: uuid.UUID,
    *,
    status_value: str,
) -> ConversationRead:
    """Cambia el estado de una conversación (archivar / restaurar)."""
    async with _story_node_session(session, story_id) as (_node, node_session):
        conversation = await _load_conversation(node_session, story_id, conversation_id)
        conversation.status = status_value
        conversation.updated_at = utc_now()
        await node_session.commit()
        await node_session.refresh(conversation)
        count = await conversations_repo.count_messages(node_session, conversation_id)
        return conversation_service.conversation_read(conversation, count)


@router.post(
    "/{story_id}/conversations/{conversation_id}/archive",
    response_model=ConversationRead,
    summary="Archiva una conversación",
)
async def archive_conversation_endpoint(
    story_id: uuid.UUID, conversation_id: uuid.UUID, session: ControlSessionDep
) -> ConversationRead:
    """Archiva una conversación (reversible; el historial se conserva)."""
    return await _set_conversation_status(
        session, story_id, conversation_id, status_value=_ARCHIVED
    )


@router.post(
    "/{story_id}/conversations/{conversation_id}/restore",
    response_model=ConversationRead,
    summary="Restaura una conversación",
)
async def restore_conversation_endpoint(
    story_id: uuid.UUID, conversation_id: uuid.UUID, session: ControlSessionDep
) -> ConversationRead:
    """Restaura una conversación archivada."""
    return await _set_conversation_status(
        session, story_id, conversation_id, status_value=_ACTIVE
    )


@router.delete(
    "/{story_id}/conversations/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Elimina una conversación",
)
async def delete_conversation_endpoint(
    story_id: uuid.UUID,
    conversation_id: uuid.UUID,
    session: ControlSessionDep,
    _: ConfirmationDep,
) -> Response:
    """Elimina una conversación y, en cascada, todos sus mensajes."""
    async with _story_node_session(session, story_id) as (_node, node_session):
        conversation = await _load_conversation(node_session, story_id, conversation_id)
        await conversations_repo.delete_conversation(node_session, conversation)
        await node_session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# Mensajes
# ---------------------------------------------------------------------------


@router.get(
    "/{story_id}/conversations/{conversation_id}/messages",
    response_model=Page[MessageRead],
    summary="Lista los mensajes de una conversación",
)
async def list_messages_endpoint(
    story_id: uuid.UUID,
    conversation_id: uuid.UUID,
    session: ControlSessionDep,
    pagination: PaginationDep,
    order: str = "asc",
) -> Page[MessageRead]:
    """Historial completo en orden estable por ``sequence``."""
    async with _story_node_session(session, story_id) as (_node, node_session):
        await _load_conversation(node_session, story_id, conversation_id)
        messages, total = await conversations_repo.list_messages(
            node_session,
            story_id,
            conversation_id,
            limit=pagination.limit,
            offset=pagination.offset,
            ascending=order != "desc",
        )
        items = [conversation_service.message_read(message) for message in messages]
    return Page[MessageRead](
        items=items, total=total, limit=pagination.limit, offset=pagination.offset
    )


@router.post(
    "/{story_id}/conversations/{conversation_id}/messages",
    response_model=CreateMessageResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Crea un mensaje",
)
async def create_message_endpoint(
    story_id: uuid.UUID,
    conversation_id: uuid.UUID,
    payload: CreateMessageInput,
    session: ControlSessionDep,
) -> CreateMessageResponse:
    """Añade un mensaje y actualiza la última actividad de la conversación.

    El mensaje recibe el siguiente ``sequence`` de la conversación, de modo que el
    orden permanece estable aunque se inserten en paralelo.
    """
    async with _story_node_session(session, story_id) as (node, node_session):
        conversation = await _load_conversation(node_session, story_id, conversation_id)
        sequence = await conversations_repo.next_message_sequence(node_session, conversation_id)
        message = Message(
            conversation_id=conversation_id,
            story_id=story_id,
            role=payload.role,
            content=payload.content,
            state=payload.state,
            model_name=payload.model_name,
            message_metadata=dict(payload.metadata),
            sequence=sequence,
        )
        await conversations_repo.add_message(node_session, message)
        now = utc_now()
        conversation.last_activity_at = now
        conversation.updated_at = now
        await node_session.commit()
        await node_session.refresh(message)
        read = conversation_service.message_read(message)
    return CreateMessageResponse(
        message=read, persistence=PersistenceInfo(confirmed=True, node_id=node.id)
    )


@router.patch(
    "/{story_id}/conversations/{conversation_id}/messages/{message_id}",
    response_model=UpdateMessageResponse,
    summary="Edita un mensaje",
)
async def update_message_endpoint(
    story_id: uuid.UUID,
    conversation_id: uuid.UUID,
    message_id: uuid.UUID,
    payload: UpdateMessageInput,
    session: ControlSessionDep,
) -> UpdateMessageResponse:
    """Actualiza contenido, estado o metadatos de un mensaje.

    Actualizar el estado permite reflejar la generación progresiva (``generating``),
    los errores (``error``) y la cancelación (``cancelled``).
    """
    data = payload.model_dump(exclude_unset=True)
    async with _story_node_session(session, story_id) as (node, node_session):
        await _load_conversation(node_session, story_id, conversation_id)
        message = await conversations_repo.get_message(node_session, story_id, message_id)
        if message is None or message.conversation_id != conversation_id:
            raise NotFoundError(
                "El mensaje indicado no existe",
                details={"message_id": str(message_id)},
            )
        if data.get("content") is not None:
            message.content = data["content"]
        if data.get("state") is not None:
            message.state = data["state"]
        if "model_name" in data:
            message.model_name = data["model_name"]
        if data.get("metadata") is not None:
            message.message_metadata = data["metadata"]
        message.updated_at = utc_now()
        await node_session.commit()
        await node_session.refresh(message)
        read = conversation_service.message_read(message)
    return UpdateMessageResponse(
        **read.model_dump(), persistence=PersistenceInfo(confirmed=True, node_id=node.id)
    )


@router.delete(
    "/{story_id}/conversations/{conversation_id}/messages/{message_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Elimina un mensaje",
)
async def delete_message_endpoint(
    story_id: uuid.UUID,
    conversation_id: uuid.UUID,
    message_id: uuid.UUID,
    session: ControlSessionDep,
    _: ConfirmationDep,
) -> Response:
    """Elimina un mensaje concreto de la conversación."""
    async with _story_node_session(session, story_id) as (_node, node_session):
        await _load_conversation(node_session, story_id, conversation_id)
        message = await conversations_repo.get_message(node_session, story_id, message_id)
        if message is None or message.conversation_id != conversation_id:
            raise NotFoundError(
                "El mensaje indicado no existe",
                details={"message_id": str(message_id)},
            )
        await conversations_repo.delete_message(node_session, message)
        await node_session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# Actividad reciente
# ---------------------------------------------------------------------------


@router.get(
    "/{story_id}/activity",
    response_model=Page[ConversationActivityItem],
    summary="Actividad reciente de una Historia",
)
async def story_activity_endpoint(
    story_id: uuid.UUID, session: ControlSessionDep, pagination: PaginationDep
) -> Page[ConversationActivityItem]:
    """Conversaciones ordenadas por última actividad (más recientes primero)."""
    async with _story_node_session(session, story_id) as (_node, node_session):
        conversations, total = await conversations_repo.list_conversations(
            node_session,
            story_id,
            limit=pagination.limit,
            offset=pagination.offset,
            sort="-last_activity_at",
        )
        counts = await conversations_repo.count_messages_by_conversations(
            node_session, [conversation.id for conversation in conversations]
        )
        items = [
            conversation_service.activity_item(conversation, counts.get(conversation.id, 0))
            for conversation in conversations
        ]
    return Page[ConversationActivityItem](
        items=items, total=total, limit=pagination.limit, offset=pagination.offset
    )


__all__ = ["router"]
