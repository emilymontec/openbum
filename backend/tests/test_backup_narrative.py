"""Pruebas unitarias de la serialización narrativa (Fase 10.3/10.4).

La conversión fila ORM → diccionario → fila ORM es genérica y no necesita
PostgreSQL: se apoya solo en la introspección del mapeo. Aquí se comprueba el
contrato del que dependen tanto las copias de seguridad como la exportación.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

import pytest
from app.core.exceptions import ValidationError
from app.database.nodes.models import Story
from app.modules.backups import narrative

_CREATED = datetime(2024, 1, 2, 3, 4, 5, tzinfo=UTC)


def _story() -> Story:
    return Story(
        id=uuid.uuid4(),
        title="Historia de prueba",
        description="Descripción",
        status="active",
        language="es",
        version=3,
        created_at=_CREATED,
        updated_at=_CREATED,
    )


def test_story_tables_serializa_la_raiz_primero() -> None:
    """La raíz debe ir primero para respetar las claves foráneas al restaurar."""
    assert narrative.STORY_TABLES[0] == ("story", Story, "story.json")
    nombres = [nombre for nombre, _modelo, _archivo in narrative.STORY_TABLES]
    assert nombres[0] == "story"
    assert "messages" in nombres and "attachments" in nombres


def test_serialize_row_convierte_uuid_y_fechas() -> None:
    story = _story()
    data = narrative.serialize_row(story)
    assert data["id"] == str(story.id)
    assert data["created_at"] == "2024-01-02T03:04:05Z"
    assert data["title"] == "Historia de prueba"
    assert data["description"] == "Descripción"


def test_round_trip_restaura_tipos_orm() -> None:
    story = _story()
    kwargs = narrative.deserialize_row(Story, narrative.serialize_row(story))
    assert kwargs["id"] == story.id
    assert kwargs["created_at"] == _CREATED
    assert kwargs["title"] == "Historia de prueba"
    assert kwargs["version"] == 3


def test_deserialize_row_ignora_claves_desconocidas() -> None:
    data = narrative.serialize_row(_story())
    data["campo_inexistente"] = "valor"
    kwargs = narrative.deserialize_row(Story, data)
    assert "campo_inexistente" not in kwargs


def test_deserialize_row_rechaza_uuid_invalido() -> None:
    with pytest.raises(ValidationError):
        narrative.deserialize_row(
            Story, {"id": "no-es-un-uuid", "title": "T", "created_at": None, "updated_at": None}
        )


def test_deserialize_row_rechaza_fecha_invalida() -> None:
    with pytest.raises(ValidationError):
        narrative.deserialize_row(
            Story,
            {"id": str(uuid.uuid4()), "title": "T", "created_at": "ayer", "updated_at": None},
        )
