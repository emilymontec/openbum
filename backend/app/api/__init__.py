"""Capa HTTP: rutas, dependencias, esquemas y middleware (contrato v1)."""

from __future__ import annotations

from typing import TYPE_CHECKING

__all__ = ["create_api_router"]

if TYPE_CHECKING:
    from fastapi import APIRouter


def create_api_router() -> APIRouter:  # pragma: no cover - importación diferida
    """Crea el router raíz de la API v1 (importación diferida)."""
    from app.api.routers import api_router

    return api_router
