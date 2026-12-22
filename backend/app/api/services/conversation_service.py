"""Servicios de conversaciones y mensajes.

Construyen las representaciones públicas a partir de los modelos del nodo. El
contenido narrativo vive en el Storage Node; la Control Database no lo conoce.
"""

from __future__ import annotations

from typing import cast

from app.api.schemas.conversation import (
    ConversationActivityItem,
    ConversationRead,
    ConversationStatus,
    MessageRead,
    MessageRole,
    MessageState,
)
from app.database.nodes.models import Conversation, Message


def conversation_read(
    conversation: Conversation, message_count: int = 0
) -> ConversationRead:
    """Representación pública de una conversación."""
    return ConversationRead(
        id=conversation.id,
        story_id=conversation.story_id,
        title=conversation.title,
        purpose=conversation.purpose,
        status=cast(ConversationStatus, conversation.status),
        summary=conversation.summary,
        summary_version=conversation.summary_version,
        message_count=message_count,
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
        last_activity_at=conversation.last_activity_at,
    )


def message_read(message: Message) -> MessageRead:
    """Representación pública de un mensaje (metadatos sin secretos)."""
    return MessageRead(
        id=message.id,
        conversation_id=message.conversation_id,
        story_id=message.story_id,
        role=cast(MessageRole, message.role),
        content=message.content,
        state=cast(MessageState, message.state),
        model_name=message.model_name,
        metadata=dict(message.message_metadata or {}),
        sequence=message.sequence,
        created_at=message.created_at,
        updated_at=message.updated_at,
    )


def activity_item(
    conversation: Conversation, message_count: int
) -> ConversationActivityItem:
    """Entrada de actividad reciente para una conversación."""
    return ConversationActivityItem(
        conversation_id=conversation.id,
        conversation_title=conversation.title,
        status=cast(ConversationStatus, conversation.status),
        message_count=message_count,
        last_activity_at=conversation.last_activity_at,
    )


__all__ = ["activity_item", "conversation_read", "message_read"]
