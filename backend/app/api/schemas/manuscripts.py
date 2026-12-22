"""Esquemas del editor narrativo: libros, capítulos, escenas y versiones (Fase 6)."""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, Field

from app.api.schemas.common import OrmModel
from app.shared.types import UtcDatetime

ManuscriptStatus = Literal["active", "archived"]
VersionType = Literal["auto", "manual", "restore"]
DiffOp = Literal["equal", "insert", "delete"]

# --- Libros --------------------------------------------------------------------


class BookRead(OrmModel):
    id: uuid.UUID
    story_id: uuid.UUID
    title: str
    position: int
    status: ManuscriptStatus
    created_at: UtcDatetime
    updated_at: UtcDatetime
    archived_at: UtcDatetime | None = None


class CreateBookInput(BaseModel):
    title: str = Field(min_length=1)
    position: int = 0


class UpdateBookInput(BaseModel):
    title: str | None = Field(default=None, min_length=1)
    position: int | None = None


# --- Capítulos -------------------------------------------------------------------


class ChapterRead(OrmModel):
    id: uuid.UUID
    story_id: uuid.UUID
    book_id: uuid.UUID | None = None
    title: str
    position: int
    status: ManuscriptStatus
    created_at: UtcDatetime
    updated_at: UtcDatetime
    archived_at: UtcDatetime | None = None


class CreateChapterInput(BaseModel):
    title: str = Field(min_length=1)
    book_id: uuid.UUID | None = None
    position: int = 0


class UpdateChapterInput(BaseModel):
    title: str | None = Field(default=None, min_length=1)
    book_id: uuid.UUID | None = None
    position: int | None = None


# --- Escenas ---------------------------------------------------------------------


class SceneRead(OrmModel):
    id: uuid.UUID
    story_id: uuid.UUID
    chapter_id: uuid.UUID
    title: str
    content: str
    position: int
    word_count: int
    notes: str | None = None
    source_conversation_id: uuid.UUID | None = None
    status: ManuscriptStatus
    version: int
    created_at: UtcDatetime
    updated_at: UtcDatetime
    archived_at: UtcDatetime | None = None


class CreateSceneInput(BaseModel):
    title: str = Field(min_length=1)
    content: str = ""
    position: int = 0
    notes: str | None = None
    source_conversation_id: uuid.UUID | None = None


class UpdateSceneMetaInput(BaseModel):
    """Corrige metadatos de la escena: nunca toca ``content`` (ver
    :class:`SaveSceneContentInput`, que exige control de concurrencia)."""

    title: str | None = Field(default=None, min_length=1)
    position: int | None = None
    notes: str | None = None


class SaveSceneContentInput(BaseModel):
    """Autoguardado o guardado manual del contenido (ADR-0017).

    ``version`` debe ser la última vista por el cliente; si no coincide con
    la versión vigente en el servidor, la escritura se rechaza con
    ``409 VERSION_CONFLICT`` en vez de sobrescribir un cambio más reciente.
    """

    content: str
    version: int
    checkpoint: bool = Field(
        default=False,
        description="Si es true, fuerza un punto de control manual aunque no se "
        "cumplan los umbrales del autoguardado (contrato §6.8).",
    )
    label: str | None = None


class SaveSceneContentResponse(BaseModel):
    scene: SceneRead
    checkpoint_created: bool
    version_id: uuid.UUID | None = None


# --- Versiones ---------------------------------------------------------------------


class TextVersionRead(OrmModel):
    id: uuid.UUID
    story_id: uuid.UUID
    scene_id: uuid.UUID
    checksum: str
    version_type: VersionType
    label: str | None = None
    parent_version_id: uuid.UUID | None = None
    created_at: UtcDatetime


class TextVersionDetailRead(TextVersionRead):
    """Igual que :class:`TextVersionRead`, con el contenido completo."""

    content: str


class RestoreVersionInput(BaseModel):
    label: str | None = None


class DiffLineRead(BaseModel):
    op: DiffOp
    text: str


class CompareVersionsResponse(BaseModel):
    from_version_id: uuid.UUID
    to_version_id: uuid.UUID
    lines: list[DiffLineRead]


class ManuscriptExportResponse(BaseModel):
    story_id: uuid.UUID
    filename: str
    content: str


class SceneSearchHit(BaseModel):
    """Resultado de buscar dentro del manuscrito (RF-06.2)."""

    scene: SceneRead
    excerpt: str


__all__ = [
    "BookRead",
    "ChapterRead",
    "CompareVersionsResponse",
    "CreateBookInput",
    "CreateChapterInput",
    "CreateSceneInput",
    "DiffLineRead",
    "DiffOp",
    "ManuscriptExportResponse",
    "ManuscriptStatus",
    "RestoreVersionInput",
    "SaveSceneContentInput",
    "SaveSceneContentResponse",
    "SceneRead",
    "SceneSearchHit",
    "TextVersionDetailRead",
    "TextVersionRead",
    "UpdateBookInput",
    "UpdateChapterInput",
    "UpdateSceneMetaInput",
    "VersionType",
]
