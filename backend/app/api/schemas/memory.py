"""Esquemas del dominio de memoria narrativa (Fase 4, ``roadmap.md`` §4)."""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, Field

from app.api.schemas.common import OrmModel
from app.shared.types import PersistenceInfo, UtcDatetime

MemoryScope = Literal["story", "conversation"]
MemoryStatus = Literal[
    "canon_confirmed",
    "stable",
    "temporary",
    "contextual",
    "hypothesis",
    "pending_approval",
    "discarded",
]
MemoryAuthor = Literal["user", "ai", "import"]
MemoryEntryType = Literal[
    "rule", "character", "relationship", "event", "fact", "instruction", "note", "other"
]


class MemoryEntryRead(OrmModel):
    """Representación pública de una entrada de memoria."""

    id: uuid.UUID
    story_id: uuid.UUID
    conversation_id: uuid.UUID | None = None
    scope: MemoryScope
    entry_type: MemoryEntryType
    status: MemoryStatus
    content: str
    source: str | None = None
    author: MemoryAuthor
    approved: bool
    approved_at: UtcDatetime | None = None
    classification_notes: list[str] = Field(default_factory=list)
    related_entry_ids: list[str] = Field(default_factory=list)
    history: list[dict[str, object]] = Field(default_factory=list)
    created_at: UtcDatetime
    updated_at: UtcDatetime


class CreateMemoryEntryInput(BaseModel):
    """Cuerpo para crear una entrada de memoria de Historia o de conversación.

    ``requested_status`` es solo una preferencia: la clasificación híbrida
    (``memory_service``) decide si se incorpora directamente o si pasa a
    ``pending_approval`` (RF-04.3).
    """

    content: str = Field(min_length=1)
    entry_type: MemoryEntryType = "note"
    requested_status: MemoryStatus | None = None
    author: MemoryAuthor = "user"
    source: str | None = None


class ClassificationRead(BaseModel):
    """Explica por qué una entrada se incorporó directamente o requirió revisión."""

    decision: Literal["auto_apply", "propose"]
    reasons: list[str]
    contradictions: list[uuid.UUID] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class CreateMemoryEntryResponse(BaseModel):
    """Respuesta de creación de una entrada de memoria."""

    entry: MemoryEntryRead
    classification: ClassificationRead
    persistence: PersistenceInfo


class UpdateMemoryEntryInput(BaseModel):
    """Cuerpo de corrección manual de una entrada ya existente.

    No permite saltarse el flujo de aprobación: una entrada en
    ``pending_approval`` solo cambia de estado mediante ``approve``/``reject``.
    """

    content: str | None = Field(default=None, min_length=1)
    entry_type: MemoryEntryType | None = None
    status: Literal[
        "canon_confirmed", "stable", "temporary", "contextual", "hypothesis", "discarded"
    ] | None = None


class ApproveMemoryEntryInput(BaseModel):
    """Cuerpo de `POST /memory/{entry_id}/approve`."""

    content: str | None = None
    status: Literal["canon_confirmed", "stable", "temporary", "contextual"] | None = None


class RejectMemoryEntryInput(BaseModel):
    """Cuerpo de `POST /memory/{entry_id}/reject`."""

    reason: str | None = None


class PromoteMemoryEntryInput(BaseModel):
    """Cuerpo de `POST /memory/{entry_id}/promote`: nota de conversación a Historia."""

    status: Literal["canon_confirmed", "stable"] = "stable"


class ConversationSummaryRead(BaseModel):
    """Resumen vigente de una conversación y su versión."""

    conversation_id: uuid.UUID
    summary: str | None = None
    summary_version: int
    summarized_through_sequence: int
    summary_updated_at: UtcDatetime | None = None


class RegenerateSummaryInput(BaseModel):
    """Cuerpo de `POST /conversations/{conversation_id}/summary/regenerate`."""

    model_id: uuid.UUID | None = None


class UpdateSummaryInput(BaseModel):
    """Cuerpo de `PATCH /conversations/{conversation_id}/summary` (Fase 4.4).

    Permite inspeccionar y corregir manualmente el texto del resumen vigente
    (p. ej. tras detectar una imprecisión introducida por la generación
    automática). No reemplaza la regeneración por IA ni avanza
    ``summarized_through_sequence``: el historial original de mensajes sigue
    siendo la fuente de verdad (``modelo-datos.md`` §4, RF-03.2).
    """

    summary: str = Field(min_length=1, max_length=20000)


__all__ = [
    "ApproveMemoryEntryInput",
    "ClassificationRead",
    "ConversationSummaryRead",
    "CreateMemoryEntryInput",
    "CreateMemoryEntryResponse",
    "MemoryAuthor",
    "MemoryEntryRead",
    "MemoryEntryType",
    "MemoryScope",
    "MemoryStatus",
    "PromoteMemoryEntryInput",
    "RegenerateSummaryInput",
    "RejectMemoryEntryInput",
    "UpdateMemoryEntryInput",
    "UpdateSummaryInput",
]
