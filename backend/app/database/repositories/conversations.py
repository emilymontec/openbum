"""Repositorio del esquema narrativo: conversaciones y mensajes.

Las funciones reciben una sesión de nodo ya abierta por el Storage Router y
**siempre** filtran por ``story_id``: es la raíz de aislamiento narrativo
(``modelo-datos.md`` §1). Ninguna consulta puede devolver datos de otra Historia.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.nodes.models import Conversation, Message

_CONVERSATION_SORT: dict[str, Any] = {
    "created_at": Conversation.created_at,
    "updated_at": Conversation.updated_at,
    "last_activity_at": Conversation.last_activity_at,
    "title": Conversation.title,
    "status": Conversation.status,
}


# ---------------------------------------------------------------------------
# Conversaciones
# ---------------------------------------------------------------------------


async def add_conversation(
    session: AsyncSession, conversation: Conversation
) -> Conversation:
    """Inserta una conversación en el nodo."""
    session.add(conversation)
    await session.flush()
    return conversation


async def get_conversation(
    session: AsyncSession, story_id: uuid.UUID, conversation_id: uuid.UUID
) -> Conversation | None:
    """Conversación por identificador, acotada a su Historia."""
    result = await session.execute(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.story_id == story_id,
        )
    )
    return result.scalar_one_or_none()


async def list_conversations(
    session: AsyncSession,
    story_id: uuid.UUID,
    *,
    status: str | None = None,
    query: str | None = None,
    limit: int = 50,
    offset: int = 0,
    sort: str | None = None,
) -> tuple[list[Conversation], int]:
    """Lista las conversaciones de una Historia (cronológicas por defecto)."""
    statement = select(Conversation).where(Conversation.story_id == story_id)
    if status is not None:
        statement = statement.where(Conversation.status == status)
    if query:
        statement = statement.where(Conversation.title.ilike(f"%{query}%"))

    count_result = await session.execute(
        select(func.count()).select_from(statement.subquery())
    )
    total = int(count_result.scalar_one())

    column: Any = Conversation.created_at
    descending = bool(sort and sort.startswith("-"))
    if sort:
        field = sort[1:] if descending else sort
        resolved = _CONVERSATION_SORT.get(field)
        if resolved is not None:
            column = resolved
    statement = statement.order_by(column.desc() if descending else column.asc())

    result = await session.execute(statement.limit(limit).offset(offset))
    return list(result.scalars().all()), total


async def count_conversations(session: AsyncSession, story_id: uuid.UUID) -> int:
    """Número de conversaciones de una Historia."""
    result = await session.execute(
        select(func.count()).select_from(Conversation).where(Conversation.story_id == story_id)
    )
    return int(result.scalar_one())


async def delete_conversation(session: AsyncSession, conversation: Conversation) -> None:
    """Elimina una conversación (los mensajes caen en cascada)."""
    await session.delete(conversation)


# ---------------------------------------------------------------------------
# Mensajes
# ---------------------------------------------------------------------------


async def add_message(session: AsyncSession, message: Message) -> Message:
    """Inserta un mensaje en el nodo."""
    session.add(message)
    await session.flush()
    return message


async def get_message(
    session: AsyncSession, story_id: uuid.UUID, message_id: uuid.UUID
) -> Message | None:
    """Mensaje por identificador, acotado a su Historia."""
    result = await session.execute(
        select(Message).where(Message.id == message_id, Message.story_id == story_id)
    )
    return result.scalar_one_or_none()


async def list_messages(
    session: AsyncSession,
    story_id: uuid.UUID,
    conversation_id: uuid.UUID,
    *,
    limit: int = 200,
    offset: int = 0,
    ascending: bool = True,
) -> tuple[list[Message], int]:
    """Historial de una conversación en orden estable por ``sequence``."""
    base = select(Message).where(
        Message.story_id == story_id, Message.conversation_id == conversation_id
    )
    count_result = await session.execute(select(func.count()).select_from(base.subquery()))
    total = int(count_result.scalar_one())

    order = Message.sequence.asc() if ascending else Message.sequence.desc()
    result = await session.execute(base.order_by(order).limit(limit).offset(offset))
    return list(result.scalars().all()), total


async def next_message_sequence(session: AsyncSession, conversation_id: uuid.UUID) -> int:
    """Siguiente ``sequence`` de la conversación (orden estable, sin huecos)."""
    result = await session.execute(
        select(func.coalesce(func.max(Message.sequence), 0)).where(
            Message.conversation_id == conversation_id
        )
    )
    return int(result.scalar_one()) + 1


async def count_messages(session: AsyncSession, conversation_id: uuid.UUID) -> int:
    """Número de mensajes de una conversación."""
    result = await session.execute(
        select(func.count()).select_from(Message).where(Message.conversation_id == conversation_id)
    )
    return int(result.scalar_one())


async def count_messages_by_conversations(
    session: AsyncSession, conversation_ids: list[uuid.UUID]
) -> dict[uuid.UUID, int]:
    """Recuento de mensajes por conversación (para hidratar listados)."""
    if not conversation_ids:
        return {}
    result = await session.execute(
        select(Message.conversation_id, func.count())
        .where(Message.conversation_id.in_(conversation_ids))
        .group_by(Message.conversation_id)
    )
    return {row[0]: int(row[1]) for row in result.all()}


async def delete_message(session: AsyncSession, message: Message) -> None:
    """Elimina un mensaje."""
    await session.delete(message)


__all__ = [
    "add_conversation",
    "add_message",
    "count_conversations",
    "count_messages",
    "count_messages_by_conversations",
    "delete_conversation",
    "delete_message",
    "get_conversation",
    "get_message",
    "list_conversations",
    "list_messages",
    "next_message_sequence",
]
