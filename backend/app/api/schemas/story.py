"""Esquemas del dominio de Historias (contrato §6)."""

from __future__ import annotations

import uuid

from pydantic import BaseModel, Field

from app.api.schemas.common import OrmModel
from app.api.schemas.routing import StoryAssignmentRead
from app.shared.types import PersistenceInfo, UtcDatetime


class StoryRead(OrmModel):
    """Representación pública de una Historia.

    ``node_id`` se resuelve a partir de la asignación de almacenamiento y no es
    una columna del esquema narrativo.
    """

    id: uuid.UUID
    title: str
    description: str | None = None
    language: str = "es"
    status: str = "active"
    version: int = 1
    created_at: UtcDatetime
    updated_at: UtcDatetime
    archived_at: UtcDatetime | None = None
    node_id: uuid.UUID | None = None


class CreateStoryInput(BaseModel):
    """Cuerpo de `POST /stories`."""

    title: str = Field(min_length=1, max_length=500)
    description: str | None = None
    language: str = Field(default="es", min_length=2, max_length=16)
    node_id: uuid.UUID | None = None


class UpdateStoryInput(BaseModel):
    """Cuerpo de `PATCH /stories/{story_id}` (concurrencia optimista, ADR-0017)."""

    title: str | None = Field(default=None, min_length=1, max_length=500)
    description: str | None = None
    language: str | None = Field(default=None, min_length=2, max_length=16)
    version: int = Field(ge=1)


class CreateStoryResponse(BaseModel):
    """Respuesta de `POST /stories`: incluye el bloque de persistencia."""

    story: StoryRead
    assignment: StoryAssignmentRead
    persistence: PersistenceInfo


class StoryUpdateResponse(StoryRead):
    """Respuesta de `PATCH /stories/{story_id}`."""

    persistence: PersistenceInfo | None = None


class StorySettingsRead(OrmModel):
    """Configuración del AU de una Historia (``story_settings``)."""

    story_id: uuid.UUID
    general_instructions: dict[str, object] = Field(default_factory=dict)
    writing_preferences: dict[str, object] = Field(default_factory=dict)
    ai_config: dict[str, object] = Field(default_factory=dict)
    updated_at: UtcDatetime


class UpdateStorySettingsInput(BaseModel):
    """Cuerpo de `PATCH /stories/{story_id}/settings` (actualización parcial)."""

    general_instructions: dict[str, object] | None = None
    writing_preferences: dict[str, object] | None = None
    ai_config: dict[str, object] | None = None


class StorySettingsUpdateResponse(StorySettingsRead):
    """Respuesta de edición de la configuración de una Historia."""

    persistence: PersistenceInfo | None = None


class ActiveStoryRead(BaseModel):
    """Historia activa de la aplicación (o ``None`` si no se ha definido)."""

    active_story_id: uuid.UUID | None = None


class SetActiveStoryInput(BaseModel):
    """Cuerpo de `PUT /stories/active`."""

    story_id: uuid.UUID | None = None


__all__ = [
    "ActiveStoryRead",
    "CreateStoryInput",
    "CreateStoryResponse",
    "SetActiveStoryInput",
    "StoryRead",
    "StorySettingsRead",
    "StorySettingsUpdateResponse",
    "StoryUpdateResponse",
    "UpdateStoryInput",
    "UpdateStorySettingsInput",
]
