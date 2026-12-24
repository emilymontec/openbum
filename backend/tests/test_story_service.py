"""Pruebas unitarias de los servicios de lectura de Historias (Fase 11.1).

Verifican la hidratación de representaciones públicas y, sobre todo, la reserva
por catálogo cuando el nodo no es accesible: en ese caso no se expone contenido
ni detalles de conexión. No requieren base de datos.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from app.api.services.story_service import (
    assignment_read,
    catalog_read,
    story_read,
    story_settings_read,
)
from app.database.control_db.models import StoryAssignment, StoryCatalogEntry
from app.database.nodes.models import Story, StorySettings

_NOW = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)


def _story(**overrides: object) -> Story:
    values: dict[str, object] = {
        "id": uuid.uuid4(),
        "title": "Mi AU",
        "description": "Una historia",
        "language": "es",
        "status": "active",
        "version": 3,
        "created_at": _NOW,
        "updated_at": _NOW,
        "archived_at": None,
    }
    values.update(overrides)
    return Story(**values)


def _catalog(**overrides: object) -> StoryCatalogEntry:
    values: dict[str, object] = {
        "story_id": uuid.uuid4(),
        "title": "Mi AU",
        "status": "active",
        "language": "es",
        "created_at": _NOW,
        "updated_at": _NOW,
    }
    values.update(overrides)
    return StoryCatalogEntry(**values)


def _assignment(story_id: uuid.UUID, node_id: uuid.UUID) -> StoryAssignment:
    return StoryAssignment(
        story_id=story_id,
        node_id=node_id,
        placement_policy="automatic",
        placement_reason="mejor nodo disponible",
        assigned_at=_NOW,
        updated_at=_NOW,
    )


def test_story_read_mapea_los_campos_y_el_nodo() -> None:
    story = _story()
    node_id = uuid.uuid4()
    view = story_read(story, node_id)
    assert view.id == story.id
    assert view.title == "Mi AU"
    assert view.version == 3
    assert view.node_id == node_id
    assert view.archived_at is None


def test_catalog_read_sin_asignacion_no_expone_nodo_ni_contenido() -> None:
    entry = _catalog()
    view = catalog_read(entry, None)
    assert view.id == entry.story_id
    assert view.version == 1
    assert view.description is None
    assert view.node_id is None


def test_catalog_read_con_asignacion_expone_el_nodo() -> None:
    node_id = uuid.uuid4()
    entry = _catalog()
    view = catalog_read(entry, _assignment(entry.story_id, node_id))
    assert view.node_id == node_id


def test_assignment_read_formatea_las_fechas_en_utc() -> None:
    view = assignment_read(_assignment(uuid.uuid4(), uuid.uuid4()))
    assert view.placement_policy == "automatic"
    assert view.assigned_at.endswith("Z")


def test_story_settings_read_copia_los_diccionarios() -> None:
    """La vista no comparte el diccionario con el ORM (evita mutaciones cruzadas)."""
    original = {"general_instructions": {"tone": "sombrío"}}
    settings = StorySettings(
        story_id=uuid.uuid4(),
        general_instructions=original["general_instructions"],
        writing_preferences={},
        ai_config={},
        updated_at=_NOW,
    )
    view = story_settings_read(settings)
    view.general_instructions["tone"] = "cambiado"
    assert settings.general_instructions["tone"] == "sombrío"
