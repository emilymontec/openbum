"""AI Gateway: capa única de comunicación con modelos de IA (Fase 3).

Ningún módulo funcional llama directamente a un SDK de proveedor: todos usan
:class:`AiGateway`. El Gateway normaliza solicitudes, respuestas y errores,
gestiona streaming, cancelación, límites de contexto, timeout y reintentos
controlados, y registra el proveedor y el modelo utilizados (RF-08.1, RF-08.2,
RF-08.3).

Antes de enviar contenido a un proveedor **remoto** verifica que las conexiones
remotas estén permitidas y que el usuario haya otorgado consentimiento explícito
(``remote_consent_granted``, RF-08.5). El contenido narrativo nunca se persiste
aquí: el Gateway es infraestructura y solo transporta los mensajes que le entrega
la capa de aplicación.
"""

from __future__ import annotations

import asyncio
import logging
import math
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any

from app.core.config import Settings, get_settings
from app.core.exceptions import (
    AppError,
    ErrorCode,
    ModelAuthError,
    ModelRequestError,
    ModelTimeoutError,
    ModelUnavailableError,
    RemoteConsentRequiredError,
    RemoteDisabledError,
    ValidationError,
)
from app.core.security.crypto import get_cipher
from app.database.control_db.models import ModelConnection
from app.modules.ai.adapters import ProviderAdapter, build_adapter
from app.modules.ai.errors import AdapterError
from app.modules.ai.types import (
    AdapterConfig,
    ChatChunk,
    ChatMessage,
    ChatRequest,
    ChatResult,
)

logger = logging.getLogger(__name__)

#: Aproximación de caracteres por token para estimar el consumo de contexto.
_CHARS_PER_TOKEN = 4
#: Sobrecoste aproximado de tokens por mensaje (rol y delimitadores).
_PER_MESSAGE_TOKENS = 4

#: Traducción de códigos de error de adaptador a errores de aplicación.
_ERROR_MAP: dict[ErrorCode, type[AppError]] = {
    ErrorCode.MODEL_UNAVAILABLE: ModelUnavailableError,
    ErrorCode.MODEL_TIMEOUT: ModelTimeoutError,
    ErrorCode.MODEL_AUTH_ERROR: ModelAuthError,
    ErrorCode.MODEL_REQUEST_FAILED: ModelRequestError,
}


def estimate_tokens(messages: list[ChatMessage]) -> int:
    """Estima los tokens de un diálogo sin depender del proveedor.

    Es una aproximación deliberadamente conservadora: se usa para no exceder la
    ventana de contexto del modelo, nunca para facturar.
    """
    characters = sum(len(message.content) for message in messages)
    return math.ceil(characters / _CHARS_PER_TOKEN) + _PER_MESSAGE_TOKENS * len(messages)


def build_adapter_config(
    connection: ModelConnection, *, timeout: float | None = None
) -> AdapterConfig:
    """Construye la configuración del adaptador de una conexión.

    Descifra la credencial **solo en memoria** y nunca la registra: el token
    descifrado vive el tiempo de la solicitud (RF-08.4, ADR-0005).
    """
    settings = get_settings()
    api_key: str | None = None
    if connection.api_key_encrypted:
        api_key = get_cipher().decrypt(connection.api_key_encrypted)
    return AdapterConfig(
        provider=connection.provider,
        base_url=connection.base_url,
        api_key=api_key,
        is_local=connection.is_local,
        timeout=timeout or settings.ai_request_timeout,
    )


@dataclass(slots=True)
class ResolvedModel:
    """Modelo seleccionado con su conexión y metadatos verificados.

    Solo refleja lo que el proveedor confirmó (RF-08.3): si no se conoce la
    ventana de contexto, ``context_window`` es ``None`` y se aplica el valor por
    defecto de configuración.
    """

    model_id: uuid.UUID
    model_name: str
    display_name: str | None
    connection_id: uuid.UUID
    provider: str
    is_local: bool
    enabled: bool
    context_window: int | None
    capabilities: dict[str, Any]
    connection: ModelConnection = field(repr=False)

    @classmethod
    def from_records(cls, entry: Any, connection: ModelConnection) -> ResolvedModel:
        """Construye el modelo resuelto a partir del registro y su conexión."""
        return cls(
            model_id=entry.id,
            model_name=entry.model_name,
            display_name=entry.display_name or entry.model_name,
            connection_id=connection.id,
            provider=connection.provider,
            is_local=connection.is_local,
            enabled=bool(entry.enabled) and bool(connection.enabled),
            context_window=entry.context_window,
            capabilities=dict(entry.capabilities or {}),
            connection=connection,
        )

    @property
    def context_limit(self) -> int:
        """Ventana de contexto efectiva del modelo."""
        return self.context_window or get_settings().ai_default_context_window

    @property
    def requires_consent(self) -> bool:
        """Indica si el modelo es remoto y aún no tiene consentimiento."""
        return not self.is_local and not self.connection.remote_consent_granted

    def describe(self) -> dict[str, Any]:
        """Metadatos públicos del modelo, sin credenciales."""
        return {
            "id": str(self.model_id),
            "model_name": self.model_name,
            "display_name": self.display_name,
            "provider": self.provider,
            "is_local": self.is_local,
        }


class AiGateway:
    """Orquesta solicitudes a modelos: normaliza, reintenta y traduce errores."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()

    # -- Validaciones previas ---------------------------------------------
    def ensure_ready(self, model: ResolvedModel) -> None:
        """Valida que el modelo pueda usarse antes de enviar nada.

        Comprueba el permiso de conexiones remotas y el consentimiento del
        usuario, para que la capa de aplicación no persista trabajo que después
        no podrá enviarse (RF-08.5).
        """
        self._check_remote_allowed(model)

    def _check_remote_allowed(self, model: ResolvedModel) -> None:
        """Impide enviar a un proveedor remoto sin permiso ni consentimiento."""
        if model.is_local:
            return
        if not self._settings.ai_allow_remote:
            raise RemoteDisabledError(
                "Las conexiones a proveedores remotos están desactivadas",
                details={"provider": model.provider},
            )
        if not model.connection.remote_consent_granted:
            raise RemoteConsentRequiredError(
                "Se requiere autorización explícita antes de enviar contenido a un "
                "proveedor remoto",
                details={
                    "connection_id": str(model.connection_id),
                    "provider": model.provider,
                },
            )

    def _build_request(
        self,
        model: ResolvedModel,
        messages: list[ChatMessage],
        *,
        temperature: float | None,
        max_tokens: int | None,
        stream: bool,
        extra: dict[str, Any] | None,
    ) -> ChatRequest:
        resolved_max = max_tokens or self._settings.ai_default_max_tokens
        self._enforce_context(model, messages, resolved_max)
        return ChatRequest(
            model=model.model_name,
            messages=list(messages),
            temperature=temperature,
            max_tokens=resolved_max,
            stream=stream,
            extra=dict(extra or {}),
        )

    @staticmethod
    def _enforce_context(
        model: ResolvedModel, messages: list[ChatMessage], max_tokens: int
    ) -> None:
        """Rechaza solicitudes que no caben en la ventana del modelo."""
        limit = model.context_limit
        used = estimate_tokens(messages)
        if used + max_tokens > limit:
            raise ValidationError(
                "El contexto seleccionado supera la ventana del modelo",
                details={
                    "context_window": limit,
                    "estimated_prompt_tokens": used,
                    "max_tokens": max_tokens,
                },
            )

    def _adapter(self, model: ResolvedModel) -> ProviderAdapter:
        config = build_adapter_config(
            model.connection, timeout=self._settings.ai_request_timeout
        )
        return build_adapter(config)

    # -- Operaciones -------------------------------------------------------
    async def chat(
        self,
        model: ResolvedModel,
        messages: list[ChatMessage],
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
        extra: dict[str, Any] | None = None,
    ) -> ChatResult:
        """Genera una respuesta completa normalizada."""
        self._check_remote_allowed(model)
        request = self._build_request(
            model,
            messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=False,
            extra=extra,
        )
        return await self._run_with_retries(model, request)

    async def stream(
        self,
        model: ResolvedModel,
        messages: list[ChatMessage],
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
        extra: dict[str, Any] | None = None,
    ) -> AsyncIterator[ChatChunk]:
        """Genera la respuesta como flujo de fragmentos normalizados.

        La cancelación se propaga sin capturarla: si el cliente cierra la
        conexión, ``CancelledError`` cierra el flujo del proveedor.
        """
        self._check_remote_allowed(model)
        request = self._build_request(
            model,
            messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=True,
            extra=extra,
        )
        adapter = self._adapter(model)
        logger.info(
            "ai.stream provider=%s model=%s local=%s",
            model.provider,
            model.model_name,
            model.is_local,
        )
        try:
            async for chunk in adapter.stream(request):
                yield chunk
        except AdapterError as exc:
            raise self._normalize(exc) from exc

    async def _run_with_retries(self, model: ResolvedModel, request: ChatRequest) -> ChatResult:
        """Ejecuta la solicitud reintentando solo los errores transitorios."""
        adapter = self._adapter(model)
        attempts = max(1, self._settings.ai_max_retries + 1)
        delay = self._settings.ai_retry_base_delay
        logger.info(
            "ai.chat provider=%s model=%s local=%s",
            model.provider,
            model.model_name,
            model.is_local,
        )
        for attempt in range(1, attempts + 1):
            try:
                return await adapter.chat(request)
            except AdapterError as exc:
                if exc.transient and attempt < attempts:
                    logger.warning(
                        "ai.retry provider=%s model=%s attempt=%d code=%s",
                        model.provider,
                        model.model_name,
                        attempt,
                        exc.code.value,
                    )
                    await asyncio.sleep(delay)
                    delay *= 2
                    continue
                raise self._normalize(exc) from exc
        raise ModelRequestError(
            "No se pudo completar la solicitud al modelo",
            details={"provider": model.provider},
        )

    @staticmethod
    def _normalize(exc: AdapterError) -> AppError:
        """Traduce un error de adaptador al error de aplicación equivalente."""
        error_cls = _ERROR_MAP.get(exc.code, ModelRequestError)
        return error_cls(exc.message, details=exc.details)


def get_gateway() -> AiGateway:
    """Devuelve un Gateway con la configuración vigente."""
    return AiGateway(get_settings())


__all__ = [
    "AiGateway",
    "ResolvedModel",
    "build_adapter_config",
    "estimate_tokens",
    "get_gateway",
]
