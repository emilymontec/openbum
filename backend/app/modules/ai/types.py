"""Tipos neutros del AI Gateway.

Independientes de cualquier proveedor: adaptar un proveedor nuevo es implementar
un ``ProviderAdapter`` que produzca y consuma estos tipos, sin tocar el resto de
la aplicación (NFR-10).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

#: Autor de un mensaje en el diálogo enviado al modelo.
ChatRole = Literal["system", "user", "assistant"]


@dataclass(frozen=True, slots=True)
class ChatMessage:
    """Mensaje del diálogo enviado al modelo."""

    role: ChatRole
    content: str


@dataclass(frozen=True, slots=True)
class AdapterConfig:
    """Configuración resuelta de una conexión para construir su adaptador.

    ``api_key`` se descifra solo en memoria y nunca se registra en logs.
    """

    provider: str
    base_url: str
    api_key: str | None
    is_local: bool
    timeout: float = 120.0


@dataclass(frozen=True, slots=True)
class ChatRequest:
    """Solicitud normalizada a un modelo."""

    model: str
    messages: list[ChatMessage]
    temperature: float | None = None
    max_tokens: int | None = None
    stream: bool = False
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ChatUsage:
    """Consumo de tokens reportado por el proveedor, si lo conoce."""

    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None


@dataclass(slots=True)
class ChatResult:
    """Respuesta normalizada completa de un modelo."""

    content: str
    model: str
    provider: str
    finish_reason: str | None = None
    usage: ChatUsage | None = None


@dataclass(frozen=True, slots=True)
class ChatChunk:
    """Fragmento de una respuesta en streaming."""

    delta: str
    done: bool = False
    finish_reason: str | None = None


@dataclass(frozen=True, slots=True)
class ModelInfo:
    """Modelo ofrecido por un proveedor, según lo que este confirma."""

    name: str
    display_name: str | None = None
    context_window: int | None = None
    capabilities: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class ProviderProbe:
    """Resultado de comprobar conectividad y descubrir modelos de una conexión."""

    ok: bool
    latency_ms: int | None = None
    error_code: str | None = None
    error_message: str | None = None
    models: list[ModelInfo] = field(default_factory=list)


__all__ = [
    "AdapterConfig",
    "ChatChunk",
    "ChatMessage",
    "ChatRequest",
    "ChatResult",
    "ChatRole",
    "ChatUsage",
    "ModelInfo",
    "ProviderProbe",
]
