"""Esquemas de fandoms, personajes base, adaptaciones y relaciones (Fase 5)."""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, Field

from app.api.schemas.common import OrmModel
from app.shared.types import UtcDatetime

CharacterOrigin = Literal[
    "user_input", "import", "extracted", "ai_suggested", "ai_inferred", "user_confirmed"
]
ConfirmationState = Literal["canon", "interpretation", "fanon"]
FandomStatus = Literal["active", "archived", "merged"]
CharacterKind = Literal["adaptation", "original"]

# --- Fandoms -----------------------------------------------------------------


class FandomRead(OrmModel):
    id: uuid.UUID
    name: str
    description: str | None = None
    notes: str | None = None
    status: FandomStatus
    merged_into_id: uuid.UUID | None = None
    created_at: UtcDatetime
    updated_at: UtcDatetime
    archived_at: UtcDatetime | None = None


class CreateFandomInput(BaseModel):
    name: str = Field(min_length=1)
    description: str | None = None
    notes: str | None = None


class UpdateFandomInput(BaseModel):
    name: str | None = Field(default=None, min_length=1)
    description: str | None = None
    notes: str | None = None


class FandomSourceRead(OrmModel):
    id: uuid.UUID
    fandom_id: uuid.UUID
    source_type: str
    location: str | None = None
    notes: str | None = None
    created_at: UtcDatetime


class CreateFandomSourceInput(BaseModel):
    source_type: str = Field(default="other")
    location: str | None = None
    notes: str | None = None


class DuplicateCandidateRead(BaseModel):
    entry_id: uuid.UUID
    name: str
    similarity: float


class CreateFandomResponse(BaseModel):
    """Respuesta de `POST /fandoms`: incluye posibles duplicados (RF-05.1)."""

    fandom: FandomRead
    duplicate_candidates: list[DuplicateCandidateRead] = Field(default_factory=list)


class MergeFandomInput(BaseModel):
    """Cuerpo de `POST /fandoms/{fandom_id}/merge`.

    Fusiona ``duplicate_id`` dentro del fandom de la ruta: sus fichas,
    relaciones y fuentes se reasignan al fandom primario y el duplicado queda
    archivado con ``status="merged"`` (operación revisable, nunca un borrado
    silencioso — mismo criterio que la fusión de personajes).
    """

    duplicate_id: uuid.UUID


class StoryUsingFandomRead(BaseModel):
    """Una Historia que usa este fandom (RF-05.1, consulta cruzada entre nodos)."""

    story_id: uuid.UUID
    story_title: str
    story_fandom_id: uuid.UUID
    linked_at: UtcDatetime


class DiscardSuggestionInput(BaseModel):
    """Cuerpo de `POST .../discard`: descarta una sugerencia/inferencia de IA.

    Distinta de archivar (RF-05.2): solo admite personajes cuyo `origin` sea
    `ai_suggested` o `ai_inferred` — nunca un dato confirmado por el usuario —
    y dejar constancia expresa de que se descartó por ser incorrecta, no por
    quedar fuera de uso.
    """

    reason: str | None = None


class MergeFandomCharacterInput(BaseModel):
    """Cuerpo de `POST /fandoms/characters/{character_id}/merge`.

    Fusiona ``duplicate_id`` dentro de ``character_id``: el duplicado queda
    archivado con ``status="merged"`` y enlazado (operación revisable, nunca
    un borrado silencioso).
    """

    duplicate_id: uuid.UUID


# --- Personajes base de fandom ------------------------------------------------


class FandomCharacterRead(OrmModel):
    id: uuid.UUID
    fandom_id: uuid.UUID
    name: str
    aliases: list[str] = Field(default_factory=list)
    profile: dict[str, object] = Field(default_factory=dict)
    notes: str | None = None
    origin: CharacterOrigin
    status: FandomStatus
    merged_into_id: uuid.UUID | None = None
    history: list[dict[str, object]] = Field(default_factory=list)
    created_at: UtcDatetime
    updated_at: UtcDatetime
    archived_at: UtcDatetime | None = None


class CreateFandomCharacterInput(BaseModel):
    name: str = Field(min_length=1)
    aliases: list[str] = Field(default_factory=list)
    profile: dict[str, object] = Field(default_factory=dict)
    notes: str | None = None
    origin: CharacterOrigin = "user_input"


class CreateFandomCharacterResponse(BaseModel):
    character: FandomCharacterRead
    duplicate_candidates: list[DuplicateCandidateRead] = Field(default_factory=list)


class UpdateFandomCharacterInput(BaseModel):
    name: str | None = Field(default=None, min_length=1)
    aliases: list[str] | None = None
    profile: dict[str, object] | None = None
    notes: str | None = None
    origin: CharacterOrigin | None = None


class FandomRelationshipRead(OrmModel):
    id: uuid.UUID
    fandom_id: uuid.UUID
    from_character_id: uuid.UUID
    to_character_id: uuid.UUID
    kind: str
    confirmation_state: ConfirmationState
    notes: str | None = None
    evolution: list[dict[str, object]] = Field(default_factory=list)
    created_at: UtcDatetime
    updated_at: UtcDatetime


class CreateFandomRelationshipInput(BaseModel):
    from_character_id: uuid.UUID
    to_character_id: uuid.UUID
    kind: str = "other"
    confirmation_state: ConfirmationState = "canon"
    notes: str | None = None


# --- Asociación de fandoms a una Historia ------------------------------------


class StoryFandomRead(OrmModel):
    id: uuid.UUID
    story_id: uuid.UUID
    fandom_id: uuid.UUID
    local_notes: dict[str, object] = Field(default_factory=dict)
    created_at: UtcDatetime
    fandom: FandomRead | None = None


class LinkFandomInput(BaseModel):
    fandom_id: uuid.UUID
    local_notes: dict[str, object] = Field(default_factory=dict)


# --- Personajes y relaciones dentro de una Historia --------------------------


class EffectiveCharacterRead(BaseModel):
    """Vista combinada (solo lectura) de ficha base + overrides de la Historia."""

    base: dict[str, object] | None = None
    overrides: dict[str, object] = Field(default_factory=dict)
    effective: dict[str, object] = Field(default_factory=dict)


class StoryCharacterRead(OrmModel):
    id: uuid.UUID
    story_id: uuid.UUID
    base_character_id: uuid.UUID | None = None
    name: str
    kind: CharacterKind
    profile: dict[str, object] = Field(default_factory=dict)
    overrides: dict[str, object] = Field(default_factory=dict)
    notes: str | None = None
    origin: CharacterOrigin
    status: FandomStatus
    created_at: UtcDatetime
    updated_at: UtcDatetime
    archived_at: UtcDatetime | None = None
    view: EffectiveCharacterRead | None = None


class CreateStoryCharacterInput(BaseModel):
    name: str = Field(min_length=1)
    base_character_id: uuid.UUID | None = None
    profile: dict[str, object] = Field(default_factory=dict)
    overrides: dict[str, object] = Field(default_factory=dict)
    notes: str | None = None
    origin: CharacterOrigin = "user_input"


class PromoteStoryCharacterInput(BaseModel):
    """Cuerpo de `POST .../characters/{character_id}/promote-to-fandom` (RF-05.4).

    Incorpora al repositorio de fandom un personaje originalmente exclusivo de
    esta Historia (`kind="original"`): crea su ficha base en el fandom
    indicado y la enlaza desde la adaptación (`base_character_id`). Es una
    decisión explícita del usuario; nunca ocurre automáticamente.
    """

    fandom_id: uuid.UUID


class UpdateStoryCharacterInput(BaseModel):
    """Corrige una adaptación. Nunca toca la ficha base: solo ``overrides`` y
    los campos propios (``profile``, ``notes``) de la Historia."""

    name: str | None = Field(default=None, min_length=1)
    profile: dict[str, object] | None = None
    overrides: dict[str, object] | None = None
    notes: str | None = None


class StoryRelationshipRead(OrmModel):
    id: uuid.UUID
    story_id: uuid.UUID
    from_character_id: uuid.UUID
    to_character_id: uuid.UUID
    kind: str
    perspective: dict[str, object] = Field(default_factory=dict)
    confirmation_state: ConfirmationState
    notes: str | None = None
    evolution: list[dict[str, object]] = Field(default_factory=list)
    created_at: UtcDatetime
    updated_at: UtcDatetime


class CreateStoryRelationshipInput(BaseModel):
    from_character_id: uuid.UUID
    to_character_id: uuid.UUID
    kind: str = "other"
    perspective: dict[str, object] = Field(default_factory=dict)
    confirmation_state: ConfirmationState = "canon"
    notes: str | None = None


class UpdateStoryRelationshipInput(BaseModel):
    kind: str | None = None
    perspective: dict[str, object] | None = None
    confirmation_state: ConfirmationState | None = None
    notes: str | None = None
    add_evolution_event: str | None = Field(
        default=None, description="Si se indica, se añade como nuevo evento de evolución."
    )


class ReferenceNodeRead(BaseModel):
    """Nodo de referencia de fandoms vigente (ADR-0011)."""

    node_id: uuid.UUID
    node_name: str


class SetReferenceNodeInput(BaseModel):
    node_id: uuid.UUID


__all__ = [
    "CharacterKind",
    "CharacterOrigin",
    "ConfirmationState",
    "CreateFandomCharacterInput",
    "CreateFandomCharacterResponse",
    "CreateFandomInput",
    "CreateFandomRelationshipInput",
    "CreateFandomResponse",
    "CreateFandomSourceInput",
    "CreateStoryCharacterInput",
    "CreateStoryRelationshipInput",
    "DiscardSuggestionInput",
    "DuplicateCandidateRead",
    "EffectiveCharacterRead",
    "FandomCharacterRead",
    "FandomRead",
    "FandomRelationshipRead",
    "FandomSourceRead",
    "FandomStatus",
    "LinkFandomInput",
    "MergeFandomCharacterInput",
    "MergeFandomInput",
    "PromoteStoryCharacterInput",
    "ReferenceNodeRead",
    "SetReferenceNodeInput",
    "StoryCharacterRead",
    "StoryFandomRead",
    "StoryRelationshipRead",
    "StoryUsingFandomRead",
    "UpdateFandomCharacterInput",
    "UpdateFandomInput",
    "UpdateStoryCharacterInput",
    "UpdateStoryRelationshipInput",
]
