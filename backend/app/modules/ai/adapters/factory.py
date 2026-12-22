"""Fábrica de adaptadores: traduce el nombre de proveedor a su implementación."""

from __future__ import annotations

from collections.abc import Callable

from app.core.exceptions import ValidationError
from app.modules.ai.adapters.base import ProviderAdapter
from app.modules.ai.adapters.ollama import OllamaAdapter
from app.modules.ai.adapters.openai_compatible import OpenAICompatibleAdapter
from app.modules.ai.types import AdapterConfig

_ADAPTERS: dict[str, Callable[[AdapterConfig], ProviderAdapter]] = {
    "openai_compatible": OpenAICompatibleAdapter,
    "ollama": OllamaAdapter,
}

#: Proveedores admitidos en esta fase.
SUPPORTED_PROVIDERS: tuple[str, ...] = tuple(_ADAPTERS)


def supported_providers() -> list[str]:
    """Lista de nombres de proveedor admitidos."""
    return list(SUPPORTED_PROVIDERS)


def build_adapter(config: AdapterConfig) -> ProviderAdapter:
    """Construye el adaptador del proveedor indicado."""
    factory = _ADAPTERS.get(config.provider)
    if factory is None:
        raise ValidationError(
            "Proveedor de IA no soportado",
            details={"provider": config.provider, "supported": list(_ADAPTERS)},
        )
    return factory(config)


__all__ = ["SUPPORTED_PROVIDERS", "build_adapter", "supported_providers"]
