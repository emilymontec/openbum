"""Esquemas de la API de copias de seguridad y exportación (Fase 10.3/10.4)."""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, Field

from app.api.schemas.common import OrmModel
from app.shared.types import UtcDatetime

BackupScopeLiteral = Literal["full", "story"]
BackupStatusLiteral = Literal["pending", "running", "completed", "failed"]


class BackupRead(OrmModel):
    """Metadatos públicos de una copia. Nunca incluye el contenido ni la clave."""

    id: uuid.UUID
    scope: BackupScopeLiteral
    status: BackupStatusLiteral
    story_ids: list[str] = Field(default_factory=list)
    encrypted: bool
    checksum_alg: str
    payload_sha256: str | None = None
    size_bytes: int
    file_count: int
    format_version: int
    app_version: str | None = None
    schema_revision: str | None = None
    error_message: str | None = None
    retention_keep: int | None = None
    created_at: UtcDatetime
    completed_at: UtcDatetime | None = None


class CreateBackupInput(BaseModel):
    """Cuerpo de `POST /backups`."""

    scope: BackupScopeLiteral = "story"
    story_ids: list[uuid.UUID] = Field(default_factory=list)
    retention: int | None = Field(default=None, ge=0)
    include_readable: bool = True


class BackupManifestRead(BaseModel):
    """Manifiesto de una copia devuelto por la verificación."""

    backup_format_version: int
    app_version: str
    scope: str
    story_ids: list[str]
    schema_revision: str | None = None
    created_at: str
    file_count: int
    total_bytes: int
    payload_sha256: str
    checksum_alg: str
    encrypted: bool


class BackupVerificationRead(BaseModel):
    """Resultado de verificar la integridad de una copia."""

    ok: bool
    reason: str | None = None
    manifest: BackupManifestRead | None = None


class BackupRestoreResult(BaseModel):
    """Resultado de restaurar una copia."""

    restored_story_ids: list[str]
    skipped_story_ids: list[str]
    file_count: int


class BackupSettingsRead(BaseModel):
    """Política de copias automáticas."""

    auto_enabled: bool
    interval_hours: int
    retention: int
    scope: BackupScopeLiteral
    last_run_at: UtcDatetime | None = None


class BackupSettingsUpdate(BaseModel):
    """Cuerpo de `PUT /backups/settings` (actualización parcial)."""

    auto_enabled: bool | None = None
    interval_hours: int | None = Field(default=None, ge=1, le=24 * 30)
    retention: int | None = Field(default=None, ge=0, le=365)
    scope: BackupScopeLiteral | None = None


__all__ = [
    "BackupManifestRead",
    "BackupRead",
    "BackupRestoreResult",
    "BackupScopeLiteral",
    "BackupSettingsRead",
    "BackupSettingsUpdate",
    "BackupStatusLiteral",
    "BackupVerificationRead",
    "CreateBackupInput",
]
