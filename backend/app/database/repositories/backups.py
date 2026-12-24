"""Repositorio de copias de seguridad (Control Database, Fase 10.3).

Solo gestiona metadatos: el artefacto (bytes) vive en el almacén de copias. El
repositorio nunca decide ubicaciones ni cifra: eso corresponde al servicio.
"""

from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.control_db.models import Backup, BackupSettings
from app.shared.utils import utc_now

#: Estados terminales de una copia ya finalizada.
COMPLETED = "completed"
FAILED = "failed"


async def add_backup(session: AsyncSession, backup: Backup) -> Backup:
    """Inserta el registro de una copia."""
    session.add(backup)
    await session.flush()
    return backup


async def get_backup(session: AsyncSession, backup_id: uuid.UUID) -> Backup | None:
    """Copia por identificador."""
    return await session.get(Backup, backup_id)


async def list_backups(
    session: AsyncSession,
    *,
    scope: str | None = None,
    status: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[Backup], int]:
    """Lista copias (más recientes primero) con su total."""
    filters = []
    if scope is not None:
        filters.append(Backup.scope == scope)
    if status is not None:
        filters.append(Backup.status == status)

    statement = select(Backup)
    counter = select(func.count()).select_from(Backup)
    for condition in filters:
        statement = statement.where(condition)
        counter = counter.where(condition)
    statement = statement.order_by(Backup.created_at.desc()).limit(limit).offset(offset)

    result = await session.execute(statement)
    total = await session.scalar(counter)
    return list(result.scalars().all()), int(total or 0)


async def list_completed_for_retention(session: AsyncSession, *, scope: str) -> list[Backup]:
    """Copias completadas de un alcance, más antiguas primero (para retención)."""
    result = await session.execute(
        select(Backup)
        .where(Backup.scope == scope, Backup.status == COMPLETED)
        .order_by(Backup.created_at.asc())
    )
    return list(result.scalars().all())


async def mark_completed(
    session: AsyncSession,
    backup: Backup,
    *,
    storage_key: str,
    payload_sha256: str,
    size_bytes: int,
    file_count: int,
) -> Backup:
    """Marca una copia como completada con sus metadatos de integridad."""
    backup.status = COMPLETED
    backup.storage_key = storage_key
    backup.payload_sha256 = payload_sha256
    backup.size_bytes = size_bytes
    backup.file_count = file_count
    backup.completed_at = utc_now()
    await session.flush()
    return backup


async def mark_failed(session: AsyncSession, backup: Backup, *, reason: str) -> Backup:
    """Marca una copia como fallida con un motivo redactado."""
    backup.status = FAILED
    backup.error_message = reason[:500]
    backup.completed_at = utc_now()
    await session.flush()
    return backup


async def delete_backup(session: AsyncSession, backup: Backup) -> None:
    """Elimina el registro de una copia."""
    await session.delete(backup)
    await session.flush()


async def get_or_create_settings(session: AsyncSession) -> BackupSettings:
    """Devuelve la política de copias (creando la fila única si no existe)."""
    result = await session.execute(select(BackupSettings).limit(1))
    settings = result.scalar_one_or_none()
    if settings is not None:
        return settings
    settings = BackupSettings()
    session.add(settings)
    await session.flush()
    return settings


__all__ = [
    "COMPLETED",
    "FAILED",
    "add_backup",
    "delete_backup",
    "get_backup",
    "get_or_create_settings",
    "list_backups",
    "list_completed_for_retention",
    "mark_completed",
    "mark_failed",
]
