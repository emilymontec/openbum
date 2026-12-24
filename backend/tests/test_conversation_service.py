"""Pruebas unitarias de los servicios de conversaciones y mensajes (Fase 11.1).

Verifican las representaciones públicas y que los metadatos se copian (sin
compartir el diccionario del ORM). No requieren base de datos.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from app.api.services.conversation_service import (
    activity_item,
    conversation_read,
    message_read,
)
from app.database.nodes.models import Conversation, Message

_NOW = datetime(2026, 2, 3, 4, 5, 6, tzinfo=UTC)


def _conversation(**overrides: object) -> Conversation:
    values: dict[str, object] = {
        "id": uuid.uuid4(),
        "story_id": uuid.uuid4(),
        "title": "Chat 1",
        "purpose": "Escribir la escena 3",
        "status": "active",
        "summary": "Resumen previo",
        "summary_version": 2,
        "created_at": _NOW,
        "updated_at": _NOW,
        "last_activity_at": _NOW,
    }
    values.update(overrides)
    return Conversation(**values)


def _message(**overrides: object) -> Message:
    values: dict[str, object] = {
        "id": uuid.uuid4(),
        "conversation_id": uuid.uuid4(),
        "story_id": uuid.uuid4(),
        "role": "assistant",
        "content": "Texto del mensaje",
        "state": "completed",
        "model_name": "llama3",
        "message_metadata": {"provider": "ollama"},
        "sequence": 4,
        "created_at": _NOW,
        "updated_at": _NOW,
    }
    values.update(overrides)
    return Message(**values)


def test_conversation_read_mapea_los_campos() -> None:
    conversation = _conversation()
    view = conversation_read(conversation, message_count=7)
    assert view.id == conversation.id
    assert view.story_id == conversation.story_id
    assert view.summary == "Resumen previo"
    assert view.summary_version == 2
    assert view.message_count == 7


def test_message_read_copia_los_metadatos() -> None:
    message = _message()
    view = message_read(message)
    assert view.role == "assistant"
    assert view.state == "completed"
    assert view.model_name == "llama3"
    assert view.metadata == {"provider": "ollama"}
    view.metadata["provider"] = "cambiado"
    assert message.message_metadata["provider"] == "ollama"


def test_activity_item_resume_la_actividad() -> None:
    conversation = _conversation()
    item = activity_item(conversation, message_count=3)
    assert item.conversation_id == conversation.id
    assert item.conversation_title == "Chat 1"
    assert item.status == "active"
    assert item.message_count == 3
    assert item.last_activity_at == _NOW
