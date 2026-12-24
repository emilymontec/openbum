"""Servicio de copias de seguridad (Fase 10.3).

Orquesta el ciclo completo: recopila los datos narrativos del Storage Node (o
de todas las Historias), los empaqueta y cifra con el formato de
``app.modules.backups``, los guarda en el almacén de copias, verifica su
integridad y aplica la política de retención. La restauración reconstruye los
datos en una instalación limpia.

Los bytes nunca viven en la Control Database: aquí solo se manejan artefactos y
sus metadatos. No se registra contenido narrativo en logs.
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import inspect as sa_inspect
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app import __version__
from app.core.config import get_settings
from app.core.exceptions import NotFoundError, ValidationError
from app.database import router as storage_router
from app.database.control_db.models import (
    AiWritingProfile,
    AppSetting,
    Backup,
    BackupSettings,
    PromptTemplate,
    RoutingConfig,
    StoryAssignment,
    StoryCatalogEntry,
)
from app.database.repositories import backups as backups_repo
from app.database.repositories import control as control_repo
from app.modules.backups import archive, narrative, readable
from app.modules.backups.archive import SCOPE_FULL, SCOPE_STORY
from app.modules.backups.store import BackupNotFoundError, get_backup_store

STORY_PREFIX = "stories/"
CONTROL_PREFIX = "control/"
#: Revisión de esquema del nodo que produce/consume este formato (última migración).
NODE_SCHEMA_REVISION = "node_0006"
#: Tablas de configuración no secreta incluidas en una copia completa.
_CONTROL_TABLES = (RoutingConfig, AppSetting, AiWritingProfile, PromptTemplate)


def _prefix(files: dict[str, bytes], prefix: str) -> dict[str, bytes]:
    return {f"{prefix}{path}": content for path, content in files.items()}


def _backup_key(scope: str, backup_id: uuid.UUID) -> str:
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    return f"{scope}/{stamp}-{backup_id}.obk"


async def _gather_story_files(
    connection: storage_router.NodeConnection, story_id: uuid.UUID, *, include_readable: bool
) -> dict[str, bytes]:
    async with storage_router.open_node_session(connection) as node_session:
        files = await narrative.export_story(node_session, story_id)
        if include_readable:
            files.update(await readable.export_story_readable(node_session, story_id))
    return files


async def _gather_control_files(session: AsyncSession) -> dict[str, bytes]:
    """Serializa la configuración no secreta (nunca credenciales de modelos)."""
    files: dict[str, bytes] = {}
    for model in _CONTROL_TABLES:
        result = await session.execute(select(model))
        rows = [narrative.serialize_row(row) for row in result.scalars().all()]
        files[f"{CONTROL_PREFIX}{model.__tablename__}.json"] = json.dumps(
            rows, ensure_ascii=False, sort_keys=True, indent=2
        ).encode("utf-8")
    return files


async def _gather_files(
    session: AsyncSession,
    *,
    scope: str,
    story_ids: list[uuid.UUID],
    include_readable: bool,
) -> tuple[dict[str, bytes], list[uuid.UUID]]:
    """Recopila los archivos de una copia y las Historias incluidas."""
    files: dict[str, bytes] = {}
    included: list[uuid.UUID] = []

    if scope == SCOPE_STORY:
        if len(story_ids) != 1:
            raise ValidationError(
                "Una copia de una Historia requiere exactamente un identificador",
                details={"story_ids": [str(s) for s in story_ids]},
            )
        story_id = story_ids[0]
        _node, connection = await storage_router.resolve_story_connection(session, story_id)
        story_files = await _gather_story_files(
            connection, story_id, include_readable=include_readable
        )
        files.update(_prefix(story_files, f"{STORY_PREFIX}{story_id}/"))
        included.append(story_id)
        return files, included

    # Alcance completo: todas las Historias del catálogo + configuración no secreta.
    entries, _total = await control_repo.list_catalog_entries(session, limit=10_000, offset=0)
    assignments = await control_repo.list_assignments_by_stories(
        session, [entry.story_id for entry in entries]
    )
    by_node: dict[uuid.UUID, list[uuid.UUID]] = {}
    for entry in entries:
        assignment = assignments.get(entry.story_id)
        if assignment is not None:
            by_node.setdefault(assignment.node_id, []).append(entry.story_id)

    for node_id, ids in by_node.items():
        try:
            _node, connection = await storage_router.resolve_node_connection_by_id(session, node_id)
        except Exception:
            # Un nodo caído no aborta toda la copia: se omite y queda en el manifiesto.
            continue
        for story_id in ids:
            try:
                story_files = await _gather_story_files(
                    connection, story_id, include_readable=include_readable
                )
            except Exception:
                # Una Historia ilegible se omite; el resto de la copia continúa.
                continue
            files.update(_prefix(story_files, f"{STORY_PREFIX}{story_id}/"))
            included.append(story_id)

    files.update(await _gather_control_files(session))
    return files, included


async def create_backup(
    session: AsyncSession,
    *,
    scope: str,
    story_ids: list[uuid.UUID] | None = None,
    retention: int | None = None,
    include_readable: bool = True,
) -> Backup:
    """Crea, cifra, guarda y verifica una copia de seguridad."""
    settings = get_settings()
    if scope not in (SCOPE_FULL, SCOPE_STORY):
        raise ValidationError(
            "Alcance de copia no soportado",
            details={"scope": scope, "permitidos": [SCOPE_FULL, SCOPE_STORY]},
        )
    if scope == SCOPE_STORY and not story_ids:
        raise ValidationError(
            "Una copia de una Historia requiere indicar su identificador",
            details={"campo": "story_ids"},
        )

    backup = Backup(
        scope=scope,
        status="running",
        story_ids=[str(s) for s in (story_ids or [])],
        encrypted=settings.backups_encrypt,
        checksum_alg=archive.CHECKSUM_ALG,
        format_version=archive.BACKUP_FORMAT_VERSION,
        app_version=__version__,
        schema_revision=NODE_SCHEMA_REVISION,
        retention_keep=retention,
    )
    await backups_repo.add_backup(session, backup)

    try:
        files, included = await _gather_files(
            session,
            scope=scope,
            story_ids=list(story_ids or []),
            include_readable=include_readable,
        )
        manifest = archive.build_manifest(
            files,
            app_version=__version__,
            scope=scope,
            story_ids=[str(s) for s in included],
            schema_revision=NODE_SCHEMA_REVISION,
            encrypted=settings.backups_encrypt,
        )
        sealed = archive.seal_backup(
            archive.pack_backup(files, manifest), encrypt=settings.backups_encrypt
        )
        key = _backup_key(scope, backup.id)
        store = get_backup_store()
        size = store.put(key, sealed)

        verification = archive.verify_backup(store.get(key))
        if not verification.ok:
            raise ValidationError(
                "La copia recién creada no supera la verificación de integridad",
                details={"motivo": verification.reason},
            )

        backup.story_ids = manifest.story_ids
        await backups_repo.mark_completed(
            session,
            backup,
            storage_key=key,
            payload_sha256=manifest.payload_sha256,
            size_bytes=size,
            file_count=manifest.file_count,
        )
    except Exception as exc:
        await backups_repo.mark_failed(session, backup, reason=str(exc))
        await control_repo.record_audit(
            session,
            action="backup.create_failed",
            entity_type="backup",
            entity_id=backup.id,
            meta={"scope": scope},
        )
        raise

    await _apply_retention(session, retention=retention)
    await control_repo.record_audit(
        session,
        action="backup.create",
        entity_type="backup",
        entity_id=backup.id,
        meta={"scope": scope, "stories": len(backup.story_ids), "encrypted": backup.encrypted},
    )
    return backup


async def _apply_retention(session: AsyncSession, *, retention: int | None) -> list[uuid.UUID]:
    """Conserva las copias más recientes y elimina las sobrantes (artefacto + fila)."""
    settings = get_settings()
    keep = retention if retention is not None else settings.backups_retention_default
    if keep is None or keep <= 0:
        return []

    completed, _total = await backups_repo.list_backups(
        session, status=backups_repo.COMPLETED, limit=10_000
    )
    store = get_backup_store()
    removed: list[uuid.UUID] = []
    for backup in completed[keep:]:
        if backup.storage_key:
            store.delete(backup.storage_key)
        await backups_repo.delete_backup(session, backup)
        removed.append(backup.id)
    return removed


async def get_backup(session: AsyncSession, backup_id: uuid.UUID) -> Backup:
    """Devuelve una copia o falla con 404."""
    backup = await backups_repo.get_backup(session, backup_id)
    if backup is None:
        raise NotFoundError("La copia indicada no existe", details={"backup_id": str(backup_id)})
    return backup


def _read_artifact(backup: Backup) -> bytes:
    if not backup.storage_key:
        raise NotFoundError(
            "La copia no tiene artefacto asociado",
            details={"backup_id": str(backup.id), "estado": backup.status},
        )
    try:
        return get_backup_store().get(backup.storage_key)
    except BackupNotFoundError as exc:
        raise NotFoundError(
            "El artefacto de la copia no se encontró en el almacén",
            details={"backup_id": str(backup.id)},
        ) from exc


async def verify_backup(session: AsyncSession, backup_id: uuid.UUID) -> archive.BackupVerification:
    """Verifica la integridad del artefacto de una copia."""
    backup = await get_backup(session, backup_id)
    return archive.verify_backup(_read_artifact(backup))


async def delete_backup(session: AsyncSession, backup_id: uuid.UUID) -> None:
    """Elimina una copia (artefacto y metadatos)."""
    backup = await get_backup(session, backup_id)
    if backup.storage_key:
        get_backup_store().delete(backup.storage_key)
    await backups_repo.delete_backup(session, backup)
    await control_repo.record_audit(
        session, action="backup.delete", entity_type="backup", entity_id=backup_id
    )


async def restore_backup(session: AsyncSession, backup_id: uuid.UUID) -> dict[str, object]:
    """Restaura una copia en una instalación limpia.

    Para cada Historia de la copia: si ya existe en el destino, la omite (no se
    sobrescribe); si no, le asigna un nodo disponible, crea su entrada de
    catálogo/asignación e importa su contenido. También restaura la
    configuración no secreta del alcance completo.
    """
    backup = await get_backup(session, backup_id)
    artifact = _read_artifact(backup)
    verification = archive.verify_backup(artifact)
    if not verification.ok or verification.manifest is None:
        raise ValidationError(
            "La copia no supera la verificación; no se restaura",
            details={"motivo": verification.reason},
        )

    archive_bytes = archive.open_backup(artifact, encrypted=verification.manifest.encrypted)
    manifest, files = archive.unpack_backup(archive_bytes)

    story_ids = sorted(
        {
            path[len(STORY_PREFIX) :].split("/", 1)[0]
            for path in files
            if path.startswith(STORY_PREFIX)
        }
    )
    restored: list[str] = []
    skipped: list[str] = []

    for raw_id in story_ids:
        try:
            story_id = uuid.UUID(raw_id)
        except ValueError:
            continue
        if await control_repo.get_assignment(session, story_id) is not None:
            skipped.append(raw_id)
            continue
        subtree = {
            path[len(f"{STORY_PREFIX}{raw_id}/") :]: content
            for path, content in files.items()
            if path.startswith(f"{STORY_PREFIX}{raw_id}/")
        }
        node, _decision = await storage_router.select_node_for_story(
            session, policy="capacity_balanced"
        )
        connection = await storage_router.build_connection(node)
        async with storage_router.open_node_session(connection) as node_session:
            await narrative.import_story(node_session, story_id, subtree)
            await node_session.commit()

        await control_repo.add_catalog_entry(
            session,
            StoryCatalogEntry(
                story_id=story_id,
                title=_title_of(subtree) or "Historia restaurada",
                status="active",
                language=_language_of(subtree),
                word_count=0,
            ),
        )
        await control_repo.add_assignment(
            session,
            StoryAssignment(
                story_id=story_id,
                node_id=node.id,
                placement_policy="restore",
                placement_reason="Restauración desde copia de seguridad",
            ),
        )
        node.stories_count += 1
        restored.append(raw_id)

    if manifest.scope == SCOPE_FULL:
        await _restore_control(session, files)

    await control_repo.record_audit(
        session,
        action="backup.restore",
        entity_type="backup",
        entity_id=backup_id,
        meta={"restored": len(restored), "skipped": len(skipped)},
    )
    return {
        "restored_story_ids": restored,
        "skipped_story_ids": skipped,
        "file_count": manifest.file_count,
    }


def _story_field(subtree: dict[str, bytes], field: str) -> object | None:
    raw = subtree.get("story.json")
    if raw is None:
        return None
    data: dict[str, object] = json.loads(raw.decode("utf-8"))
    return data.get(field)


def _title_of(subtree: dict[str, bytes]) -> str | None:
    value = _story_field(subtree, "title")
    return str(value) if value else None


def _language_of(subtree: dict[str, bytes]) -> str:
    value = _story_field(subtree, "language")
    return str(value) if value else "es"


async def _restore_control(session: AsyncSession, files: dict[str, bytes]) -> None:
    """Restaura la configuración no secreta incluida en una copia completa."""
    for model in _CONTROL_TABLES:
        raw = files.get(f"{CONTROL_PREFIX}{model.__tablename__}.json")
        if raw is None:
            continue
        for row in json.loads(raw.decode("utf-8")):
            kwargs = narrative.deserialize_row(model, row)
            if await _control_row_exists(session, model, kwargs):
                continue
            session.add(model(**kwargs))
    await session.flush()


async def _control_row_exists(
    session: AsyncSession, model: type[Any], kwargs: dict[str, object]
) -> bool:
    primary_key = list(sa_inspect(model).primary_key)
    if len(primary_key) != 1:
        return False
    key = primary_key[0].key
    if kwargs.get(key) is None:
        return False
    existing: object | None = await session.get(model, kwargs[key])
    return existing is not None


def _settings_view(settings: BackupSettings) -> dict[str, object]:
    return {
        "auto_enabled": settings.auto_enabled,
        "interval_hours": settings.interval_hours,
        "retention": settings.retention,
        "scope": settings.scope,
        "last_run_at": settings.last_run_at,
    }


async def get_public_settings(session: AsyncSession) -> dict[str, object]:
    """Política de copias automáticas visible para el cliente."""
    settings = await backups_repo.get_or_create_settings(session)
    return _settings_view(settings)


async def update_settings(
    session: AsyncSession,
    *,
    auto_enabled: bool | None = None,
    interval_hours: int | None = None,
    retention: int | None = None,
    scope: str | None = None,
) -> dict[str, object]:
    """Actualiza la política de copias automáticas."""
    if scope is not None and scope not in (SCOPE_FULL, SCOPE_STORY):
        raise ValidationError(
            "Alcance de copia no soportado",
            details={"scope": scope, "permitidos": [SCOPE_FULL, SCOPE_STORY]},
        )
    settings = await backups_repo.get_or_create_settings(session)
    if auto_enabled is not None:
        settings.auto_enabled = auto_enabled
    if interval_hours is not None:
        settings.interval_hours = max(1, interval_hours)
    if retention is not None:
        settings.retention = max(0, retention)
    if scope is not None:
        settings.scope = scope
    await session.flush()
    await control_repo.record_audit(session, action="backup.settings_update", entity_type="backup")
    return _settings_view(settings)


async def run_scheduled_backup(session: AsyncSession) -> Backup | None:
    """Ejecuta la copia automática según la política configurada.

    Lo invoca un cron/CI externo (la aplicación no incorpora planificador): si la
    política está deshabilitada o aún no toca por intervalo, no hace nada.
    """
    settings = await backups_repo.get_or_create_settings(session)
    if not settings.auto_enabled:
        return None
    now = datetime.now(UTC)
    if settings.last_run_at is not None:
        elapsed = (now - settings.last_run_at).total_seconds()
        if elapsed < settings.interval_hours * 3600:
            return None

    backup = await create_backup(session, scope=settings.scope, retention=settings.retention)
    settings.last_run_at = now
    await session.flush()
    return backup


__all__ = [
    "NODE_SCHEMA_REVISION",
    "SCOPE_FULL",
    "SCOPE_STORY",
    "create_backup",
    "delete_backup",
    "get_backup",
    "get_public_settings",
    "restore_backup",
    "run_scheduled_backup",
    "update_settings",
    "verify_backup",
]
