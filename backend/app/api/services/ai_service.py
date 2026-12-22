"""Servicio del dominio de IA.

Traduce registros de infraestructura (Control Database) a sus representaciones
públicas, resuelve el modelo que atenderá una solicitud y construye el diálogo
que se enviará al proveedor respetando la ventana de contexto. No conoce el
formato de ningún proveedor: delega siempre en el AI Gateway.
"""

from __future__ import annotations

import uuid
from typing import cast

from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas.ai import (
    ChatModelInfo,
    ChatUsageRead,
    ConnectionProbeResult,
    ConnectionStatus,
    ModelConnectionRead,
    ModelRead,
    ProbeModelInfo,
)
from app.core.exceptions import ModelNotConfiguredError, ModelUnavailableError
from app.database.control_db.models import ModelConnection
from app.modules.ai.gateway import ResolvedModel, estimate_tokens
from app.modules.ai.registry import GatewayModel, ProbeOutcome, get_connection, get_model
from app.modules.ai.registry import enabled_models as registry_enabled_models
from app.modules.ai.types import ChatMessage, ChatRole, ChatUsage

#: Roles que se envían como historial de la conversación.
_SENDABLE_ROLES: frozenset[str] = frozenset({"user", "assistant"})


def connection_read(connection: ModelConnection) -> ModelConnectionRead:
    """Representación pública de una conexión, sin credenciales."""
    return ModelConnectionRead(
        id=connection.id,
        name=connection.name,
        provider=connection.provider,
        base_url=connection.base_url,
        is_local=connection.is_local,
        enabled=connection.enabled,
        remote_consent_granted=connection.remote_consent_granted,
        has_api_key=bool(connection.api_key_encrypted),
        default_params=dict(connection.default_params or {}),
        created_at=connection.created_at,
        updated_at=connection.updated_at,
    )


def model_read(model: GatewayModel) -> ModelRead:
    """Representación pública de un modelo con datos de su conexión."""
    entry = model.entry
    connection = model.connection
    return ModelRead(
        id=entry.id,
        connection_id=connection.id,
        connection_name=connection.name,
        provider=connection.provider,
        model_name=entry.model_name,
        display_name=entry.display_name,
        is_local=connection.is_local,
        context_window=entry.context_window,
        capabilities=dict(entry.capabilities or {}),
        enabled=entry.enabled,
        last_status=cast(ConnectionStatus, entry.last_status),
        last_seen_at=entry.last_seen_at,
        requires_consent=not connection.is_local and not connection.remote_consent_granted,
        created_at=entry.created_at,
        updated_at=entry.updated_at,
    )


def probe_result(outcome: ProbeOutcome) -> ConnectionProbeResult:
    """Representación pública del resultado de comprobar una conexión."""
    probe = outcome.probe
    return ConnectionProbeResult(
        ok=probe.ok,
        latency_ms=probe.latency_ms,
        error_code=probe.error_code,
        error_message=probe.error_message,
        models=[
            ProbeModelInfo(
                name=info.name,
                display_name=info.display_name,
                context_window=info.context_window,
                capabilities=dict(info.capabilities),
            )
            for info in probe.models
        ],
        synced_models=outcome.synced_models,
    )


def chat_model_info(model: ResolvedModel) -> ChatModelInfo:
    """Proveedor y modelo que atienden una respuesta."""
    return ChatModelInfo(
        id=model.model_id,
        model_name=model.model_name,
        display_name=model.display_name,
        provider=model.provider,
        is_local=model.is_local,
    )


def chat_usage(usage: ChatUsage | None) -> ChatUsageRead | None:
    """Representación pública del consumo de tokens."""
    if usage is None:
        return None
    return ChatUsageRead(
        prompt_tokens=usage.prompt_tokens,
        completion_tokens=usage.completion_tokens,
        total_tokens=usage.total_tokens,
    )


async def resolve_model(
    session: AsyncSession, model_id: uuid.UUID | None
) -> ResolvedModel:
    """Resuelve el modelo que atenderá la solicitud.

    Sin ``model_id`` usa el primer modelo activo de una conexión activa; con él,
    valida que el modelo y su conexión sigan habilitados.
    """
    if model_id is None:
        candidates = await registry_enabled_models(session)
        if not candidates:
            raise ModelNotConfiguredError(
                "No hay ningún modelo de IA activo configurado. Registra una conexión "
                "y activa al menos un modelo."
            )
        selected = candidates[0]
    else:
        entry = await get_model(session, model_id)
        connection = await get_connection(session, entry.connection_id)
        selected = GatewayModel(entry=entry, connection=connection)

    if not selected.entry.enabled:
        raise ModelUnavailableError(
            "El modelo indicado está desactivado",
            details={"model_id": str(selected.entry.id)},
        )
    if not selected.connection.enabled:
        raise ModelUnavailableError(
            "La conexión del modelo indicado está desactivada",
            details={"connection_id": str(selected.connection.id)},
        )
    return ResolvedModel.from_records(selected.entry, selected.connection)


def build_messages(
    *,
    system_prompt: str | None,
    history: list[tuple[str, str]],
    user_content: str,
    context_limit: int,
    max_tokens: int,
) -> list[ChatMessage]:
    """Construye el diálogo a enviar, recortando el historial a la ventana.

    Se conserva el mensaje más reciente y se descartan los más antiguos hasta que
    el diálogo quepa en el contexto disponible. Así **nunca se envía la Historia
    completa**: solo la conversación pertinente (RF-08.5).
    """
    head: list[ChatMessage] = []
    if system_prompt and system_prompt.strip():
        head.append(ChatMessage(role="system", content=system_prompt.strip()))
    tail = [ChatMessage(role="user", content=user_content)]

    budget = context_limit - max_tokens - estimate_tokens(head + tail)
    selected: list[ChatMessage] = []
    for role, content in reversed(history):
        if role not in _SENDABLE_ROLES or not content:
            continue
        candidate = ChatMessage(role=cast(ChatRole, role), content=content)
        cost = estimate_tokens([candidate])
        if budget - cost < 0:
            break
        budget -= cost
        selected.append(candidate)
    selected.reverse()
    return head + selected + tail


def history_from_messages(messages: list[object]) -> list[tuple[str, str]]:
    """Extrae los pares ``(rol, contenido)`` de los mensajes persistedos.

    Solo incluye mensajes completados de usuario o IA; los estados intermedios
    (``generating``, ``error``, ``cancelled``) se omiten.
    """
    history: list[tuple[str, str]] = []
    for message in messages:
        role = getattr(message, "role", None)
        state = getattr(message, "state", None)
        content = getattr(message, "content", "") or ""
        if state == "completed" and role in _SENDABLE_ROLES and content:
            history.append((str(role), str(content)))
    return history


def message_metadata(
    model: ResolvedModel, usage: ChatUsage | None
) -> dict[str, object]:
    """Metadatos técnicos del mensaje del asistente (sin secretos)."""
    metadata: dict[str, object] = {
        "provider": model.provider,
        "model_id": str(model.model_id),
        "is_local": model.is_local,
    }
    if usage is not None:
        metadata["usage"] = {
            "prompt_tokens": usage.prompt_tokens,
            "completion_tokens": usage.completion_tokens,
            "total_tokens": usage.total_tokens,
        }
    return metadata


__all__ = [
    "build_messages",
    "chat_model_info",
    "chat_usage",
    "connection_read",
    "history_from_messages",
    "message_metadata",
    "model_read",
    "probe_result",
    "resolve_model",
]
