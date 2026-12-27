"""Endpoints de detección híbrida y configuración sugerida (contrato §9, RF-02).

La detección compara el texto con las Historias existentes del catálogo de control
y recomienda una acción (asignar, preguntar o crear una nueva). La propuesta de
configuración separa lo explícito, lo inferido y lo sugerido. En la Fase 2 todo el
análisis es heurístico y local (el AI Gateway llega en la Fase 3), y **nunca**
presenta una inferencia como hecho: se devuelven indicios y motivos para que el
usuario decida.
"""

from __future__ import annotations

from fastapi import APIRouter

from app.api.dependencies import AccountGuard, ControlSessionDep, PrincipalDep
from app.api.schemas.detection import (
    ConfigProposal,
    ConfigProposalRequest,
    DetectionRequest,
    DetectionResult,
)
from app.api.services import detection_service
from app.database.repositories import control as control_repo

router = APIRouter(prefix="/detection", tags=["detección"], dependencies=[AccountGuard])

#: Número máximo de Historias comparadas en cada análisis.
_CANDIDATE_LIMIT = 200


@router.post(
    "/analyze",
    response_model=DetectionResult,
    summary="Analiza el texto y recomienda una Historia",
)
async def analyze_endpoint(
    payload: DetectionRequest, session: ControlSessionDep, principal: PrincipalDep
) -> DetectionResult:
    """Compara el texto con las Historias activas y propone una acción."""
    entries, _ = await control_repo.list_catalog_entries(
        session,
        status="active",
        owner_id=principal.owner_id,
        limit=_CANDIDATE_LIMIT,
        offset=0,
        sort="-updated_at",
    )
    candidates = [(entry.story_id, entry.title) for entry in entries]
    return detection_service.analyze(
        payload.text, candidates, active_story_id=payload.active_story_id
    )


@router.post(
    "/config-proposal",
    response_model=ConfigProposal,
    summary="Propone una configuración inicial para una Historia",
)
async def config_proposal_endpoint(payload: ConfigProposalRequest) -> ConfigProposal:
    """Propone una configuración separando explícito, inferido y sugerido.

    Nada se aplica automáticamente: ``requires_approval`` es siempre ``True``.
    """
    return detection_service.build_config_proposal(payload.text)


__all__ = ["router"]
