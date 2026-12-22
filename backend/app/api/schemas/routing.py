"""Esquemas del dominio de enrutamiento y asignación (contrato §5)."""

from __future__ import annotations

import uuid
from typing import Any

from pydantic import BaseModel, Field

from app.database.placement.policies import SUPPORTED_POLICIES


class RoutingConfig(BaseModel):
    """Configuración activa de enrutamiento."""

    active_policy: str = "capacity_balanced"
    capacity_warning_percent: int = Field(default=85, ge=1, le=100)
    auto_assign_enabled: bool = True
    policy_params: dict[str, Any] = Field(default_factory=dict)


class RoutingConfigPatch(BaseModel):
    """Cuerpo de `PATCH /routing/config` (parcial)."""

    active_policy: str | None = None
    capacity_warning_percent: int | None = Field(default=None, ge=1, le=100)
    auto_assign_enabled: bool | None = None
    policy_params: dict[str, Any] | None = None


class PlacementPreviewInput(BaseModel):
    """Cuerpo de `POST /routing/preview`."""

    capacity_bytes: int | None = Field(default=None, ge=0)
    preferred_node_id: uuid.UUID | None = None


class PlacementCandidate(BaseModel):
    """Puntuación de un nodo candidato."""

    node_id: uuid.UUID
    score: float
    eligible: bool
    reason: str | None = None


class PlacementPreview(BaseModel):
    """Respuesta de `POST /routing/preview`."""

    selected_node_id: uuid.UUID | None
    policy: str
    reason: str
    candidates: list[PlacementCandidate] = Field(default_factory=list)


class StoryAssignmentRead(BaseModel):
    """Representación pública de una asignación de Historia."""

    story_id: uuid.UUID
    node_id: uuid.UUID
    placement_policy: str
    placement_reason: str
    assigned_at: str
    updated_at: str


def is_supported_policy(policy: str) -> bool:
    """Indica si la política indicada forma parte del contrato."""
    return policy in SUPPORTED_POLICIES


__all__ = [
    "PlacementCandidate",
    "PlacementPreview",
    "PlacementPreviewInput",
    "RoutingConfig",
    "RoutingConfigPatch",
    "StoryAssignmentRead",
    "is_supported_policy",
]
