"""Esquemas del dominio de conversaciones y mensajes (contrato §9)."""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, Field

from app.api.schemas.common import OrmModel
from app.shared.types import PersistenceInfo, UtcDatetime

#: Estado de una conversación.
ConversationStatus = Literal["active", "archived"]
#: Autor de un mensaje.
MessageRole = Literal["user", "assistant", "system"]
#: Ciclo de vida de un mensaje (RF-03.3).
MessageState = Literal["pending", "generating", "completed", "error", "cancelled"]


class ConversationRead(OrmModel):
    """Representación pública de una conversación."""

    id: uuid.UUID
    story_id: uuid.UUID
    title: str
    purpose: str | None = None
    status: ConversationStatus = "active"
    summary: str | None = None
    summary_version: int = 0
    message_count: int = 0
    created_at: UtcDatetime
    updated_at: UtcDatetime
    last_activity_at: UtcDatetime


class CreateConversationInput(BaseModel):
    """Cuerpo de `POST /stories/{story_id}/conversations`."""

    title: str = Field(min_length=1, max_length=500)
    purpose: str | None = None


class UpdateConversationInput(BaseModel):
    """Cuerpo de `PATCH /stories/{story_id}/conversations/{conversation_id}`."""

    title: str | None = Field(default=None, min_length=1, max_length=500)
    purpose: str | None = None


class CreateConversationResponse(BaseModel):
    """Respuesta de creación de conversación, con bloque de persistencia."""

    conversation: ConversationRead
    persistence: PersistenceInfo


class ConversationUpdateResponse(ConversationRead):
    """Respuesta de edición de conversación."""

    persistence: PersistenceInfo | None = None


class MessageRead(BaseModel):
    """Representación pública de un mensaje.

    ``metadata`` conserva metadatos técnicos (por ejemplo, proveedor o modelo)
    **sin secretos** (RF-03.3).
    """

    id: uuid.UUID
    conversation_id: uuid.UUID
    story_id: uuid.UUID
    role: MessageRole
    content: str
    state: MessageState
    model_name: str | None = None
    metadata: dict[str, object] = Field(default_factory=dict)
    sequence: int
    created_at: UtcDatetime
    updated_at: UtcDatetime


class CreateMessageInput(BaseModel):
    """Cuerpo de `POST /stories/{story_id}/conversations/{conversation_id}/messages`.

    Un mensaje de la IA puede nacer en estado ``pending`` o ``generating`` para
    reflejar la generación progresiva; el usuario suele crear mensajes
    ``completed``.
    """

    role: MessageRole = "user"
    content: str = ""
    state: MessageState = "completed"
    model_name: str | None = None
    metadata: dict[str, object] = Field(default_factory=dict)


class UpdateMessageInput(BaseModel):
    """Cuerpo de
    `PATCH /stories/{story_id}/conversations/{conversation_id}/messages/{message_id}`."""

    content: str | None = None
    state: MessageState | None = None
    model_name: str | None = None
    metadata: dict[str, object] | None = None


class CreateMessageResponse(BaseModel):
    """Respuesta de creación de mensaje, con bloque de persistencia."""

    message: MessageRead
    persistence: PersistenceInfo


class UpdateMessageResponse(MessageRead):
    """Respuesta de edición de mensaje."""

    persistence: PersistenceInfo | None = None


class ConversationActivityItem(BaseModel):
    """Entrada de actividad reciente de una Historia."""

    conversation_id: uuid.UUID
    conversation_title: str
    status: ConversationStatus
    message_count: int
    last_activity_at: UtcDatetime


__all__ = [
    "ConversationActivityItem",
    "ConversationRead",
    "ConversationStatus",
    "ConversationUpdateResponse",
    "CreateConversationInput",
    "CreateConversationResponse",
    "CreateMessageInput",
    "CreateMessageResponse",
    "MessageRead",
    "MessageRole",
    "MessageState",
    "UpdateConversationInput",
    "UpdateMessageInput",
    "UpdateMessageResponse",
]
