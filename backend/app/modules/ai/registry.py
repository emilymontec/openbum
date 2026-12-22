"""Registro de conexiones con proveedores de IA y de sus modelos.

Gestiona el ciclo de vida de ``model_connections`` y ``model_registry``: alta con
cifrado de credencial (ADR-0005), edición, consentimiento de transferencia
remota (RF-08.5), comprobación de conexión y descubrimiento de modelos. Es
infraestructura: no conoce Historias ni memoria narrativa.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import DuplicateResourceError, NotFoundError, ValidationError
from app.core.security.crypto import get_cipher
from app.database.control_db.models import ModelConnection, ModelRegistryEntry
from app.database.repositories import control as control_repo
from app.modules.ai.adapters import build_adapter, supported_providers
from app.modules.ai.gateway import build_adapter_config
from app.modules.ai.types import ModelInfo, ProviderProbe
from app.shared.utils import utc_now

_CREATE_FIELDS = (
    "name",
    "provider",
    "base_url",
    "is_local",
    "enabled",
    "default_params",
)
_UPDATABLE_FIELDS = _CREATE_FIELDS
_MODEL_UPDATABLE_FIELDS = ("display_name", "context_window", "capabilities", "enabled")

_SORT_FIELDS: dict[str, Any] = {
    "name": ModelConnection.name,
    "created_at": ModelConnection.created_at,
    "updated_at": ModelConnection.updated_at,
}


@dataclass(slots=True)
class ProbeOutcome:
    """Resultado de comprobar una conexión y sincronizar sus modelos."""

    connection: ModelConnection
    probe: ProviderProbe
    synced_models: int = 0


@dataclass(slots=True)
class GatewayModel:
    """Modelo seleccionable con su conexión de origen."""

    entry: ModelRegistryEntry
    connection: ModelConnection
    extra: dict[str, Any] = field(default_factory=dict)


def encrypt_api_key(value: str) -> str:
    """Cifra una credencial de proveedor (AES-256-GCM)."""
    return get_cipher().encrypt(value)


def decrypt_api_key(token: str) -> str:
    """Descifra una credencial de proveedor (solo en memoria)."""
    return get_cipher().decrypt(token)


def connection_has_key(connection: ModelConnection) -> bool:
    """Indica si la conexión tiene credencial almacenada, sin revelarla."""
    return bool(connection.api_key_encrypted)


def _validate_provider(provider: str) -> str:
    if provider not in supported_providers():
        raise ValidationError(
            "Proveedor de IA no soportado",
            details={"provider": provider, "supported": supported_providers()},
        )
    return provider


# ---------------------------------------------------------------------------
# Conexiones
# ---------------------------------------------------------------------------


async def create_connection(
    session: AsyncSession,
    *,
    payload: Mapping[str, Any],
    api_key: str | None,
    idempotency_key: str,
) -> ModelConnection:
    """Registra una conexión. Idempotente por ``Idempotency-Key``."""
    existing = await session.execute(
        select(ModelConnection).where(ModelConnection.idempotency_key == idempotency_key)
    )
    reused = existing.scalar_one_or_none()
    if reused is not None:
        return reused

    name = str(payload["name"])
    duplicate = await session.execute(
        select(ModelConnection).where(func.lower(ModelConnection.name) == name.lower())
    )
    if duplicate.scalar_one_or_none() is not None:
        raise DuplicateResourceError(
            "Ya existe una conexión con ese nombre", details={"name": name}
        )

    connection = ModelConnection(idempotency_key=idempotency_key)
    connection.name = name
    connection.provider = _validate_provider(str(payload.get("provider") or "openai_compatible"))
    connection.base_url = str(payload["base_url"]).strip()
    connection.is_local = bool(payload.get("is_local", False))
    connection.enabled = bool(payload.get("enabled", True))
    connection.default_params = dict(payload.get("default_params") or {})
    connection.api_key_encrypted = encrypt_api_key(api_key) if api_key else None
    session.add(connection)
    await session.flush()
    await control_repo.record_audit(
        session,
        action="model_connection.create",
        entity_type="model_connection",
        entity_id=connection.id,
        meta={
            "name": connection.name,
            "provider": connection.provider,
            "is_local": connection.is_local,
        },
    )
    await session.commit()
    return connection


async def list_connections(
    session: AsyncSession,
    *,
    is_local: bool | None = None,
    enabled: bool | None = None,
    limit: int = 50,
    offset: int = 0,
    sort: str | None = None,
) -> tuple[list[ModelConnection], int]:
    """Lista las conexiones con filtros opcionales."""
    statement = select(ModelConnection)
    if is_local is not None:
        statement = statement.where(ModelConnection.is_local.is_(is_local))
    if enabled is not None:
        statement = statement.where(ModelConnection.enabled.is_(enabled))

    count_result = await session.execute(select(func.count()).select_from(statement.subquery()))
    total = int(count_result.scalar_one())

    column: Any = ModelConnection.name
    sort_value = sort or ""
    descending = sort_value.startswith("-")
    field_name = sort_value[1:] if descending else sort_value
    if field_name in _SORT_FIELDS:
        column = _SORT_FIELDS[field_name]
    statement = statement.order_by(column.desc() if descending else column.asc())
    result = await session.execute(statement.limit(limit).offset(offset))
    return list(result.scalars().all()), total


async def get_connection(session: AsyncSession, connection_id: uuid.UUID) -> ModelConnection:
    """Conexión por identificador o ``NotFoundError``."""
    connection = await session.get(ModelConnection, connection_id)
    if connection is None:
        raise NotFoundError(
            "La conexión indicada no existe", details={"connection_id": str(connection_id)}
        )
    return connection


async def update_connection(
    session: AsyncSession,
    connection_id: uuid.UUID,
    *,
    payload: Mapping[str, Any],
    api_key: str | None = None,
    clear_api_key: bool = False,
) -> ModelConnection:
    """Edita una conexión. ``api_key`` es opcional; si se omite, se conserva."""
    connection = await get_connection(session, connection_id)
    if "name" in payload and payload["name"] is not None:
        name = str(payload["name"])
        duplicate = await session.execute(
            select(ModelConnection).where(
                func.lower(ModelConnection.name) == name.lower(),
                ModelConnection.id != connection.id,
            )
        )
        if duplicate.scalar_one_or_none() is not None:
            raise DuplicateResourceError(
                "Ya existe una conexión con ese nombre", details={"name": name}
            )
    for field_name in _UPDATABLE_FIELDS:
        if field_name not in payload or payload[field_name] is None:
            continue
        value = payload[field_name]
        if field_name == "provider":
            value = _validate_provider(str(value))
        elif field_name == "base_url":
            value = str(value).strip()
        elif field_name == "default_params":
            value = dict(value or {})
        setattr(connection, field_name, value)

    if clear_api_key:
        connection.api_key_encrypted = None
    elif api_key:
        connection.api_key_encrypted = encrypt_api_key(api_key)

    connection.updated_at = utc_now()
    await control_repo.record_audit(
        session,
        action="model_connection.update",
        entity_type="model_connection",
        entity_id=connection.id,
        meta={"fields": sorted(set(payload) | ({"api_key"} if api_key else set()))},
    )
    await session.commit()
    return connection


async def delete_connection(session: AsyncSession, connection_id: uuid.UUID) -> None:
    """Elimina una conexión y, en cascada, sus modelos registrados."""
    connection = await get_connection(session, connection_id)
    await session.delete(connection)
    await session.commit()


async def set_remote_consent(
    session: AsyncSession, connection_id: uuid.UUID, granted: bool
) -> ModelConnection:
    """Otorga o revoca el consentimiento de envío a un proveedor (RF-08.5)."""
    connection = await get_connection(session, connection_id)
    if connection.is_local and granted:
        raise ValidationError(
            "Una conexión local no requiere consentimiento de transferencia",
            details={"connection_id": str(connection_id)},
        )
    connection.remote_consent_granted = granted
    connection.updated_at = utc_now()
    await control_repo.record_audit(
        session,
        action="model_connection.consent",
        entity_type="model_connection",
        entity_id=connection.id,
        meta={"granted": granted},
    )
    await session.commit()
    return connection


# ---------------------------------------------------------------------------
# Comprobación y descubrimiento de modelos
# ---------------------------------------------------------------------------


async def probe_connection(session: AsyncSession, connection_id: uuid.UUID) -> ProbeOutcome:
    """Comprueba conectividad, descubre modelos y actualiza el registro."""
    connection = await get_connection(session, connection_id)
    adapter = build_adapter(build_adapter_config(connection))
    probe = await adapter.probe()

    if not probe.ok:
        await _mark_connection_models(session, connection.id, status="offline")
        await control_repo.record_audit(
            session,
            action="model_connection.probe",
            entity_type="model_connection",
            entity_id=connection.id,
            meta={"ok": False, "error_code": probe.error_code},
        )
        await session.commit()
        return ProbeOutcome(connection=connection, probe=probe)

    synced = await _sync_models(session, connection.id, probe.models)
    await control_repo.record_audit(
        session,
        action="model_connection.probe",
        entity_type="model_connection",
        entity_id=connection.id,
        meta={"ok": True, "models": synced},
    )
    await session.commit()
    return ProbeOutcome(connection=connection, probe=probe, synced_models=synced)


async def _sync_models(
    session: AsyncSession, connection_id: uuid.UUID, models: list[ModelInfo]
) -> int:
    """Inserta o actualiza los modelos descubiertos y marca como fuera de línea los ausentes."""
    result = await session.execute(
        select(ModelRegistryEntry).where(ModelRegistryEntry.connection_id == connection_id)
    )
    existing = {entry.model_name: entry for entry in result.scalars().all()}
    now = utc_now()
    discovered = set()
    for info in models:
        discovered.add(info.name)
        entry = existing.get(info.name)
        if entry is None:
            entry = ModelRegistryEntry(
                connection_id=connection_id,
                model_name=info.name,
                display_name=info.display_name,
            )
            session.add(entry)
        if info.context_window is not None:
            entry.context_window = info.context_window
        if info.capabilities:
            entry.capabilities = dict(info.capabilities)
        entry.last_status = "online"
        entry.last_seen_at = now
        entry.updated_at = now
    for name, entry in existing.items():
        if name not in discovered:
            entry.last_status = "offline"
            entry.updated_at = now
    await session.flush()
    return len(models)


async def _mark_connection_models(
    session: AsyncSession, connection_id: uuid.UUID, *, status: str
) -> None:
    """Marca el estado de todos los modelos de una conexión."""
    result = await session.execute(
        select(ModelRegistryEntry).where(ModelRegistryEntry.connection_id == connection_id)
    )
    now = utc_now()
    for entry in result.scalars().all():
        entry.last_status = status
        entry.updated_at = now
    await session.flush()


# ---------------------------------------------------------------------------
# Modelos registrados
# ---------------------------------------------------------------------------


async def list_models(
    session: AsyncSession,
    *,
    connection_id: uuid.UUID | None = None,
    enabled: bool | None = None,
    is_local: bool | None = None,
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[GatewayModel], int]:
    """Lista modelos registrados con su conexión de origen."""
    statement = select(ModelRegistryEntry, ModelConnection).join(
        ModelConnection, ModelRegistryEntry.connection_id == ModelConnection.id
    )
    if connection_id is not None:
        statement = statement.where(ModelRegistryEntry.connection_id == connection_id)
    if enabled is not None:
        statement = statement.where(ModelRegistryEntry.enabled.is_(enabled))
    if is_local is not None:
        statement = statement.where(ModelConnection.is_local.is_(is_local))

    count_result = await session.execute(select(func.count()).select_from(statement.subquery()))
    total = int(count_result.scalar_one())

    statement = statement.order_by(
        ModelConnection.name.asc(), ModelRegistryEntry.model_name.asc()
    )
    result = await session.execute(statement.limit(limit).offset(offset))
    items = [GatewayModel(entry=row[0], connection=row[1]) for row in result.all()]
    return items, total


async def get_model(session: AsyncSession, model_id: uuid.UUID) -> ModelRegistryEntry:
    """Modelo registrado por identificador o ``NotFoundError``."""
    entry = await session.get(ModelRegistryEntry, model_id)
    if entry is None:
        raise NotFoundError(
            "El modelo indicado no existe", details={"model_id": str(model_id)}
        )
    return entry


async def update_model(
    session: AsyncSession,
    model_id: uuid.UUID,
    *,
    payload: Mapping[str, Any],
) -> ModelRegistryEntry:
    """Edita metadatos de un modelo (nombre visible, contexto, capacidades, estado)."""
    entry = await get_model(session, model_id)
    for field_name in _MODEL_UPDATABLE_FIELDS:
        if field_name not in payload or payload[field_name] is None:
            continue
        value = payload[field_name]
        if field_name == "capabilities":
            value = dict(value or {})
        setattr(entry, field_name, value)
    entry.updated_at = utc_now()
    await session.commit()
    return entry


async def enabled_models(session: AsyncSession) -> list[GatewayModel]:
    """Modelos activos de conexiones activas (candidatos a selección)."""
    statement = (
        select(ModelRegistryEntry, ModelConnection)
        .join(ModelConnection, ModelRegistryEntry.connection_id == ModelConnection.id)
        .where(
            ModelRegistryEntry.enabled.is_(True),
            ModelConnection.enabled.is_(True),
        )
    )
    result = await session.execute(statement)
    return [GatewayModel(entry=row[0], connection=row[1]) for row in result.all()]
