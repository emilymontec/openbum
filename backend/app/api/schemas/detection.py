"""Esquemas de detección híbrida y configuración inicial sugerida (RF-02.3/02.4).

La Fase 2 no incluye el AI Gateway (Fase 3), de modo que la detección y la
propuesta de configuración son **heurísticas y basadas en reglas**. Nunca se
presenta una inferencia como hecho: cada elemento se clasifica como explícito,
inferido o sugerido, y toda regla narrativa importante requiere aprobación
(``modelo-datos.md`` §1.6).
"""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, Field

#: Acción recomendada por la detección.
DetectionAction = Literal["assign", "ask", "create_new"]
#: Confianza de la recomendación.
DetectionConfidence = Literal["high", "medium", "low"]
#: Origen de un indicador: presente en el texto o derivado por reglas.
DetectionBasis = Literal["explicit", "inferred"]


class DetectionRequest(BaseModel):
    """Cuerpo de `POST /detection/analyze`."""

    text: str = Field(min_length=1, max_length=20000)
    active_story_id: uuid.UUID | None = None


class DetectionCandidate(BaseModel):
    """Historia candidata con su puntuación y los indicios que la sustentan."""

    story_id: uuid.UUID
    title: str
    score: float
    matched_indicators: list[str]
    basis: DetectionBasis


class DetectionIndicators(BaseModel):
    """Indicios extraídos del texto."""

    au_markers: list[str]
    fandom_mentions: list[str]
    character_mentions: list[str]


class DetectionResult(BaseModel):
    """Resultado de la detección híbrida."""

    recommended_action: DetectionAction
    confidence: DetectionConfidence
    active_story_id: uuid.UUID | None
    candidates: list[DetectionCandidate]
    indicators: DetectionIndicators
    reasons: list[str]
    notes: list[str]


class ConfigProposalRequest(BaseModel):
    """Cuerpo de `POST /detection/config-proposal`."""

    text: str = Field(min_length=1, max_length=20000)
    story_id: uuid.UUID | None = None


class ConfigProposal(BaseModel):
    """Propuesta de configuración separada por origen.

    ``requires_approval`` es siempre ``True``: nada se aplica automáticamente.
    """

    explicit: dict[str, object]
    inferred: dict[str, object]
    suggested: dict[str, object]
    requires_approval: bool
    notes: list[str]


__all__ = [
    "ConfigProposal",
    "ConfigProposalRequest",
    "DetectionAction",
    "DetectionBasis",
    "DetectionCandidate",
    "DetectionConfidence",
    "DetectionIndicators",
    "DetectionRequest",
    "DetectionResult",
]
