"""Router raíz de la API v1.

Agrupa los routers de dominio. El prefijo (``/api/v1``) se aplica al montarlo en
la aplicación, de modo que el contrato queda centralizado en un único punto.
"""

from __future__ import annotations

from fastapi import APIRouter

from app.api.routers import (
    ai,
    assignments,
    attachments,
    auth,
    backups,
    conversations,
    detection,
    fandoms,
    health,
    manuscripts,
    memory,
    nodes,
    routing,
    settings,
    stories,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(nodes.router)
api_router.include_router(routing.router)
api_router.include_router(assignments.router)
api_router.include_router(stories.router)
api_router.include_router(conversations.router)
api_router.include_router(detection.router)
api_router.include_router(ai.router)
api_router.include_router(memory.router)
api_router.include_router(fandoms.router)
api_router.include_router(fandoms.story_router)
api_router.include_router(manuscripts.router)
api_router.include_router(attachments.router)
api_router.include_router(attachments.fandom_router)
api_router.include_router(settings.router)
api_router.include_router(backups.router)
api_router.include_router(backups.export_router)

__all__ = ["api_router"]
