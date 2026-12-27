"""Endpoints de enrutamiento y previsualización de asignación (contrato §5)."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.dependencies import AccountGuard, ControlSessionDep
from app.api.schemas.routing import (
    PlacementCandidate,
    PlacementPreview,
    PlacementPreviewInput,
    RoutingConfig,
    RoutingConfigPatch,
)
from app.core.config import get_settings
from app.core.exceptions import ValidationError
from app.database import router as storage_router
from app.database.control_db.models import RoutingConfig as RoutingConfigModel
from app.database.placement.policies import SUPPORTED_POLICIES
from app.database.repositories import control as control_repo

router = APIRouter(tags=["enrutamiento"], dependencies=[AccountGuard])


async def _load_or_create_config(session: ControlSessionDep) -> RoutingConfigModel:
    """Devuelve la configuración de enrutamiento, creando la fila por defecto."""
    config = await control_repo.get_routing_config(session)
    if config is not None:
        return config
    settings = get_settings()
    config = RoutingConfigModel(
        active_policy=settings.default_placement_policy,
        capacity_warning_percent=settings.capacity_warning_percent,
        auto_assign_enabled=True,
        policy_params={},
    )
    await control_repo.add_routing_config(session, config)
    await session.commit()
    return config


def _to_schema(config: RoutingConfigModel) -> RoutingConfig:
    return RoutingConfig(
        active_policy=config.active_policy,
        capacity_warning_percent=config.capacity_warning_percent,
        auto_assign_enabled=config.auto_assign_enabled,
        policy_params=dict(config.policy_params or {}),
    )


@router.get(
    "/routing/config",
    response_model=RoutingConfig,
    summary="Configuración de enrutamiento",
)
async def get_routing_config_endpoint(session: ControlSessionDep) -> RoutingConfig:
    """Devuelve la configuración activa de enrutamiento."""
    config = await _load_or_create_config(session)
    return _to_schema(config)


@router.patch(
    "/routing/config", response_model=RoutingConfig, summary="Actualiza la configuración"
)
async def update_routing_config_endpoint(
    payload: RoutingConfigPatch, session: ControlSessionDep
) -> RoutingConfig:
    """Actualiza la configuración de enrutamiento."""
    config = await _load_or_create_config(session)
    data = payload.model_dump(exclude_unset=True)
    if "active_policy" in data and data["active_policy"] not in SUPPORTED_POLICIES:
        raise ValidationError(
            "La política de enrutamiento indicada no está soportada",
            details={"allowed": sorted(SUPPORTED_POLICIES)},
        )
    for field_name, value in data.items():
        if value is not None:
            setattr(config, field_name, value)
    await session.commit()
    return _to_schema(config)


@router.post(
    "/routing/preview", response_model=PlacementPreview, summary="Previsualiza la asignación"
)
async def preview_placement_endpoint(
    payload: PlacementPreviewInput, session: ControlSessionDep
) -> PlacementPreview:
    """Calcula a qué nodo se asignaría una Historia, sin crearla."""
    config = await _load_or_create_config(session)
    decision = await storage_router.decide_placement(
        session,
        policy=config.active_policy,
        policy_params=dict(config.policy_params or {}),
        requested_bytes=payload.capacity_bytes,
        preferred_node_id=payload.preferred_node_id,
    )
    return PlacementPreview(
        selected_node_id=decision.selected_node_id,
        policy=decision.policy,
        reason=decision.reason,
        candidates=[
            PlacementCandidate(
                node_id=candidate.node_id,
                score=candidate.score,
                eligible=candidate.eligible,
                reason=candidate.reason,
            )
            for candidate in decision.candidates
        ],
    )


__all__ = ["router"]
