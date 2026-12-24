"""Esquemas de la API de adjuntos (Fase 9)."""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, Field

from app.api.schemas.common import OrmModel
from app.shared.types import UtcDatetime

AttachmentFormatLiteral = Literal[
    "txt", "markdown", "pdf", "docx", "rtf", "epub", "image", "other"
]
AttachmentStatusLiteral = Literal[
    "uploaded", "processing", "processed", "failed", "needs_reprocessing"
]


class AttachmentRead(OrmModel):
    """Representación pública de un adjunto. Nunca incluye los bytes originales."""

    id: uuid.UUID
    story_id: uuid.UUID | None = None
    fandom_id: uuid.UUID | None = None
    conversation_id: uuid.UUID | None = None
    filename: str
    declared_mime_type: str | None = None
    format: AttachmentFormatLiteral
    size_bytes: int
    sha256: str
    status: AttachmentStatusLiteral
    error_message: str | None = None
    extension_mismatch: bool
    version: int
    created_at: UtcDatetime
    updated_at: UtcDatetime


class AttachmentChunkRead(OrmModel):
    """Un fragmento indexado del texto extraído de un adjunto."""

    id: uuid.UUID
    attachment_id: uuid.UUID
    chunk_index: int
    content: str
    char_start: int
    char_end: int
    page_number: int | None = None


class AttachmentSearchHit(BaseModel):
    """Resultado de `GET .../attachments/search`: el fragmento y su adjunto."""

    attachment: AttachmentRead
    chunk: AttachmentChunkRead


class AttachmentsAiConsentRead(BaseModel):
    """Estado de la autorización para enviar fragmentos de adjuntos a un proveedor de IA."""

    story_id: uuid.UUID
    attachments_ai_consent: bool


class AttachmentsAiConsentUpdate(BaseModel):
    """Cuerpo de `PUT /stories/{story_id}/attachments/ai-consent` (sección 9.2)."""

    attachments_ai_consent: bool = Field(
        description=(
            "Autoriza (o revoca) que el Context Builder incluya fragmentos de los "
            "adjuntos de esta Historia al enviar contenido a un proveedor de IA remoto."
        )
    )


__all__ = [
    "AttachmentChunkRead",
    "AttachmentFormatLiteral",
    "AttachmentRead",
    "AttachmentSearchHit",
    "AttachmentStatusLiteral",
    "AttachmentsAiConsentRead",
    "AttachmentsAiConsentUpdate",
]
