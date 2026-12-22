"""AI Gateway: capa única de comunicación con modelos de IA (Fase 3).

Ningún módulo funcional llama directamente a un SDK de proveedor: todos usan
:class:`AiGateway`. El Gateway normaliza solicitudes, respuestas y errores,
gestiona streaming, cancelación, límites de contexto, timeout y reintentos, y
registra el proveedor y el modelo utilizados (RF-08.1, RF-08.2, RF-08.3).
"""

from __future__ import annotations

from app.modules.ai.gateway import AiGateway, ResolvedModel, get_gateway
from app.modules.ai.types import (
    AdapterConfig,
    ChatChunk,
    ChatMessage,
    ChatRequest,
    ChatResult,
    ChatUsage,
    ModelInfo,
    ProviderProbe,
)

__all__ = [
    "AdapterConfig",
    "AiGateway",
    "ChatChunk",
    "ChatMessage",
    "ChatRequest",
    "ChatResult",
    "ChatUsage",
    "ModelInfo",
    "ProviderProbe",
    "ResolvedModel",
    "get_gateway",
]
