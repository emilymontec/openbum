"""Endpoints de copias de seguridad y exportación (Fase 10.3 y 10.4).

Las copias se crean, verifican, restauran y eliminan; la configuración de la
copia automática se consulta y edita. La exportación personal de una Historia
devuelve un ZIP legible (JSON estructurado + Markdown de memoria y fichas).
"""

from __future__ import annotations

import io
import uuid
import zipfile

from fastapi import APIRouter, Query
from fastapi.responses import Response

from app.api.dependencies import (
    AccountGuard,
    ConfirmationDep,
    ControlSessionDep,
    IdempotencyKeyDep,
    PaginationDep,
)
from app.api.schemas.backups import (
    BackupManifestRead,
    BackupRead,
    BackupRestoreResult,
    BackupSettingsRead,
    BackupSettingsUpdate,
    BackupVerificationRead,
    CreateBackupInput,
)
from app.api.schemas.common import Page
from app.api.services import backup_service
from app.database import router as storage_router
from app.database.repositories import backups as backups_repo
from app.modules.backups import narrative, readable

router = APIRouter(prefix="/backups", tags=["copias de seguridad"], dependencies=[AccountGuard])
export_router = APIRouter(
    prefix="/stories/{story_id}", tags=["exportación"], dependencies=[AccountGuard]
)


@router.get("/settings", response_model=BackupSettingsRead, summary="Política de copias")
async def get_backup_settings(session: ControlSessionDep) -> BackupSettingsRead:
    """Devuelve la política de copias automáticas."""
    return BackupSettingsRead.model_validate(await backup_service.get_public_settings(session))


@router.put("/settings", response_model=BackupSettingsRead, summary="Actualiza la política")
async def update_backup_settings(
    payload: BackupSettingsUpdate, session: ControlSessionDep
) -> BackupSettingsRead:
    """Actualiza la política de copias automáticas."""
    view = await backup_service.update_settings(
        session,
        auto_enabled=payload.auto_enabled,
        interval_hours=payload.interval_hours,
        retention=payload.retention,
        scope=payload.scope,
    )
    await session.commit()
    return BackupSettingsRead.model_validate(view)


@router.post(
    "/run-scheduled",
    response_model=BackupRead | None,
    summary="Ejecuta la copia automática si toca",
)
async def run_scheduled_backup(session: ControlSessionDep) -> BackupRead | None:
    """Punto de entrada para el disparador externo (cron/CI) de copias automáticas."""
    backup = await backup_service.run_scheduled_backup(session)
    if backup is None:
        await session.commit()
        return None
    await session.commit()
    await session.refresh(backup)
    return BackupRead.model_validate(backup)


@router.post("", response_model=BackupRead, summary="Crea una copia de seguridad")
async def create_backup_endpoint(
    payload: CreateBackupInput,
    session: ControlSessionDep,
    idempotency_key: IdempotencyKeyDep,
) -> BackupRead:
    """Crea una copia (de una Historia o completa), la cifra y la verifica."""
    backup = await backup_service.create_backup(
        session,
        scope=payload.scope,
        story_ids=payload.story_ids,
        retention=payload.retention,
        include_readable=payload.include_readable,
    )
    await session.commit()
    await session.refresh(backup)
    return BackupRead.model_validate(backup)


@router.get("", response_model=Page[BackupRead], summary="Lista las copias de seguridad")
async def list_backups_endpoint(
    session: ControlSessionDep,
    pagination: PaginationDep,
    scope: str | None = Query(default=None),
    status: str | None = Query(default=None),
) -> Page[BackupRead]:
    """Lista las copias más recientes primero."""
    items, total = await backups_repo.list_backups(
        session,
        scope=scope,
        status=status,
        limit=pagination.limit,
        offset=pagination.offset,
    )
    return Page[BackupRead](
        items=[BackupRead.model_validate(item) for item in items],
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
    )


@router.get("/{backup_id}", response_model=BackupRead, summary="Detalle de una copia")
async def get_backup_endpoint(backup_id: uuid.UUID, session: ControlSessionDep) -> BackupRead:
    """Devuelve los metadatos de una copia."""
    backup = await backup_service.get_backup(session, backup_id)
    return BackupRead.model_validate(backup)


@router.post(
    "/{backup_id}/verify",
    response_model=BackupVerificationRead,
    summary="Verifica la integridad de una copia",
)
async def verify_backup_endpoint(
    backup_id: uuid.UUID, session: ControlSessionDep
) -> BackupVerificationRead:
    """Verifica el artefacto de una copia y devuelve su manifiesto."""
    result = await backup_service.verify_backup(session, backup_id)
    manifest = None
    if result.manifest is not None:
        manifest = BackupManifestRead.model_validate(result.manifest.to_dict())
    return BackupVerificationRead(ok=result.ok, reason=result.reason, manifest=manifest)


@router.post(
    "/{backup_id}/restore",
    response_model=BackupRestoreResult,
    summary="Restaura una copia",
)
async def restore_backup_endpoint(
    backup_id: uuid.UUID,
    session: ControlSessionDep,
    _confirmed: ConfirmationDep,
) -> BackupRestoreResult:
    """Restaura una copia en una instalación limpia (no sobrescribe datos)."""
    result = await backup_service.restore_backup(session, backup_id)
    await session.commit()
    return BackupRestoreResult.model_validate(result)


@router.delete(
    "/{backup_id}",
    status_code=204,
    summary="Elimina una copia",
)
async def delete_backup_endpoint(
    backup_id: uuid.UUID,
    session: ControlSessionDep,
    _confirmed: ConfirmationDep,
) -> Response:
    """Elimina una copia y su artefacto."""
    await backup_service.delete_backup(session, backup_id)
    await session.commit()
    return Response(status_code=204)


@export_router.get(
    "/export",
    summary="Exporta una Historia en formato legible (ZIP)",
)
async def export_story_endpoint(
    story_id: uuid.UUID,
    session: ControlSessionDep,
    include_blobs: bool = Query(default=False),
) -> Response:
    """Exporta el contenido de una Historia en un ZIP (JSON + Markdown legible)."""
    _node, connection = await storage_router.resolve_story_connection(session, story_id)
    async with storage_router.open_node_session(connection) as node_session:
        files = await narrative.export_story(node_session, story_id)
        files.update(await readable.export_story_readable(node_session, story_id))

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as bundle:
        for path in sorted(files):
            if not include_blobs and path.startswith(narrative.BLOB_PREFIX):
                continue
            bundle.writestr(path, files[path])
    payload = buffer.getvalue()
    return Response(
        content=payload,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="historia-{story_id}.zip"',
        },
    )


__all__ = ["export_router", "router"]
