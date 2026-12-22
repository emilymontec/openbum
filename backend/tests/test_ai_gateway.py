"""Pruebas del AI Gateway y los adaptadores (Fase 3).

Son pruebas unitarias puras: no requieren base de datos ni red. Verifican la
normalización de errores, el consentimiento de transferencia remota, los límites
de contexto, el recorte del historial y el análisis de las respuestas de los
proveedores.
"""

from __future__ import annotations

import uuid

import pytest
from app.api.services.ai_service import build_messages
from app.core.config import Settings
from app.core.exceptions import (
    ModelRequestError,
    ModelUnavailableError,
    RemoteConsentRequiredError,
    RemoteDisabledError,
    ValidationError,
)
from app.core.security.crypto import get_cipher
from app.database.control_db.models import ModelConnection, ModelRegistryEntry
from app.modules.ai import gateway as gateway_module
from app.modules.ai.adapters.ollama import OllamaAdapter
from app.modules.ai.adapters.openai_compatible import OpenAICompatibleAdapter
from app.modules.ai.errors import AdapterConnectionError, AdapterRequestError
from app.modules.ai.gateway import (
    AiGateway,
    ResolvedModel,
    build_adapter_config,
    estimate_tokens,
)
from app.modules.ai.types import AdapterConfig, ChatMessage


def _connection(
    *,
    is_local: bool = False,
    consent: bool = False,
    provider: str = "openai_compatible",
    enabled: bool = True,
) -> ModelConnection:
    """Conexión de prueba (sin base de datos)."""
    return ModelConnection(
        name=f"conn-{uuid.uuid4().hex[:8]}",
        provider=provider,
        base_url="http://127.0.0.1:11434",
        is_local=is_local,
        enabled=enabled,
        remote_consent_granted=consent,
    )


def _entry(*, context_window: int | None = None, enabled: bool = True) -> ModelRegistryEntry:
    """Modelo registrado de prueba (sin base de datos)."""
    return ModelRegistryEntry(
        connection_id=uuid.uuid4(),
        model_name="llama3",
        display_name="Llama 3",
        context_window=context_window,
        enabled=enabled,
    )


def _resolved(connection: ModelConnection, entry: ModelRegistryEntry) -> ResolvedModel:
    return ResolvedModel.from_records(entry, connection)


# ---------------------------------------------------------------------------
# Configuración del adaptador y estimación de contexto
# ---------------------------------------------------------------------------


def test_build_adapter_config_descifra_la_clave() -> None:
    """La credencial se descifra solo en memoria y viaja en la configuración."""
    connection = _connection()
    connection.api_key_encrypted = get_cipher().encrypt("sk-secreto")
    config = build_adapter_config(connection)
    assert config.api_key == "sk-secreto"
    assert config.provider == "openai_compatible"
    assert config.base_url == "http://127.0.0.1:11434"
    assert config.is_local is False


def test_estimate_tokens_crece_con_el_contenido() -> None:
    """Más contenido implica una estimación mayor de tokens."""
    corto = estimate_tokens([ChatMessage(role="user", content="hola")])
    largo = estimate_tokens([ChatMessage(role="user", content="hola" * 500)])
    assert largo > corto


# ---------------------------------------------------------------------------
# Privacidad de las conexiones (consentimiento remoto)
# ---------------------------------------------------------------------------


def test_modelo_local_no_exige_consentimiento() -> None:
    """Un modelo local nunca requiere autorización de transferencia."""
    model = _resolved(_connection(is_local=True), _entry())
    AiGateway(Settings()).ensure_ready(model)


def test_modelo_remoto_sin_consentimiento_es_rechazado() -> None:
    """Un modelo remoto sin consentimiento exige autorización explícita."""
    model = _resolved(_connection(is_local=False, consent=False), _entry())
    with pytest.raises(RemoteConsentRequiredError):
        AiGateway(Settings()).ensure_ready(model)


def test_modelo_remoto_con_consentimiento_es_aceptado() -> None:
    """Con consentimiento y conexiones remotas permitidas, no hay error."""
    model = _resolved(_connection(is_local=False, consent=True), _entry())
    AiGateway(Settings(ai_allow_remote=True)).ensure_ready(model)
    assert model.requires_consent is False


def test_conexiones_remotas_desactivadas() -> None:
    """Desactivar las conexiones remotas bloquea aun con consentimiento."""
    model = _resolved(_connection(is_local=False, consent=True), _entry())
    with pytest.raises(RemoteDisabledError):
        AiGateway(Settings(ai_allow_remote=False)).ensure_ready(model)


# ---------------------------------------------------------------------------
# Límites de contexto
# ---------------------------------------------------------------------------


async def test_contexto_excedido_es_rechazado() -> None:
    """Una solicitud que no cabe en la ventana del modelo se rechaza."""
    model = _resolved(_connection(is_local=True), _entry(context_window=100))
    gateway = AiGateway(Settings(ai_default_max_tokens=1024))
    with pytest.raises(ValidationError):
        await gateway.chat(model, [ChatMessage(role="user", content="hola" * 200)])


def test_build_messages_recorta_el_historial() -> None:
    """El historial antiguo se descarta para caber en el contexto."""
    history = [("user", "x" * 400), ("assistant", "y" * 400), ("user", "z" * 400)]
    messages = build_messages(
        system_prompt="Eres un asistente.",
        history=history,
        user_content="mensaje nuevo",
        context_limit=400,
        max_tokens=200,
    )
    assert messages[0].role == "system"
    assert messages[-1].role == "user"
    assert messages[-1].content == "mensaje nuevo"
    # El historial completo no cabe: solo se conserva el mensaje más reciente.
    assert len(messages) == 3
    assert messages[-2].content == "z" * 400


def test_build_messages_conserva_historial_que_cabe() -> None:
    """Si todo cabe, se envía el historial completo más el mensaje nuevo."""
    history = [("user", "hola"), ("assistant", "buenas")]
    messages = build_messages(
        system_prompt=None,
        history=history,
        user_content="¿seguimos?",
        context_limit=8192,
        max_tokens=512,
    )
    assert [message.role for message in messages] == ["user", "assistant", "user"]


# ---------------------------------------------------------------------------
# Normalización de errores y reintentos
# ---------------------------------------------------------------------------


class _FakeAdapter:
    """Adaptador de prueba que falla con un error concreto."""

    def __init__(self, error: Exception) -> None:
        self._error = error
        self.calls = 0

    async def chat(self, request: object) -> object:
        self.calls += 1
        raise self._error

    async def stream(self, request: object):  # pragma: no cover - no usado
        raise self._error

    async def list_models(self) -> list[object]:  # pragma: no cover - no usado
        return []


async def test_error_transitorio_se_normaliza_a_no_disponible(monkeypatch) -> None:
    """Un fallo de conexión del proveedor se traduce a MODEL_UNAVAILABLE."""
    fake = _FakeAdapter(AdapterConnectionError("sin conexión"))
    monkeypatch.setattr(gateway_module, "build_adapter", lambda config: fake)
    model = _resolved(_connection(is_local=True), _entry())
    gateway = AiGateway(Settings(ai_max_retries=1, ai_retry_base_delay=0.0))
    with pytest.raises(ModelUnavailableError):
        await gateway.chat(model, [ChatMessage(role="user", content="hola")])
    assert fake.calls == 2  # un intento inicial y un reintento


async def test_error_no_transitorio_no_se_reintenta(monkeypatch) -> None:
    """Un error de solicitud no se reintenta y se traduce a MODEL_REQUEST_FAILED."""
    fake = _FakeAdapter(AdapterRequestError("petición inválida"))
    monkeypatch.setattr(gateway_module, "build_adapter", lambda config: fake)
    model = _resolved(_connection(is_local=True), _entry())
    gateway = AiGateway(Settings(ai_max_retries=3, ai_retry_base_delay=0.0))
    with pytest.raises(ModelRequestError):
        await gateway.chat(model, [ChatMessage(role="user", content="hola")])
    assert fake.calls == 1


# ---------------------------------------------------------------------------
# Análisis de respuestas de los adaptadores
# ---------------------------------------------------------------------------


def test_openai_parsea_linea_de_streaming() -> None:
    """El adaptador OpenAI normaliza los deltas SSE."""
    adapter = OpenAICompatibleAdapter(AdapterConfig("openai_compatible", "http://x", None, False))
    chunk = adapter._parse_stream_line('data: {"choices":[{"delta":{"content":"hola"}}]}')
    assert chunk is not None
    assert chunk.delta == "hola"
    done = adapter._parse_stream_line("data: [DONE]")
    assert done is not None and done.done is True


def test_openai_parsea_respuesta_completa() -> None:
    """El adaptador OpenAI normaliza una respuesta completa."""
    adapter = OpenAICompatibleAdapter(AdapterConfig("openai_compatible", "http://x", None, False))
    result = adapter._parse_result(
        {
            "model": "gpt-x",
            "choices": [{"message": {"content": "respuesta"}, "finish_reason": "stop"}],
            "usage": {"total_tokens": 7},
        },
        "pedido",
    )
    assert result.content == "respuesta"
    assert result.model == "gpt-x"
    assert result.finish_reason == "stop"
    assert result.usage is not None and result.usage.total_tokens == 7


def test_ollama_parsea_linea_ndjson() -> None:
    """El adaptador de Ollama normaliza el NDJSON de streaming."""
    adapter = OllamaAdapter(AdapterConfig("ollama", "http://x", None, True))
    chunk = adapter._parse_stream_line('{"message":{"content":"hola"},"done":false}')
    assert chunk is not None and chunk.delta == "hola"
    done = adapter._parse_stream_line('{"done":true,"done_reason":"stop"}')
    assert done is not None and done.done is True and done.finish_reason == "stop"
