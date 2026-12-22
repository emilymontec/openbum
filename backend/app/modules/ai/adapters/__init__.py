"""Adaptadores de proveedores de IA (local y remoto)."""

from __future__ import annotations

from app.modules.ai.adapters.base import ProviderAdapter
from app.modules.ai.adapters.factory import build_adapter, supported_providers

__all__ = ["ProviderAdapter", "build_adapter", "supported_providers"]
