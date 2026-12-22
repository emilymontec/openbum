"""Políticas de asignación de Historias a Storage Nodes.

La unidad de asignación es la Historia: todos sus datos viven en un único nodo
(``instrucciones-proyecto.txt`` §5.3). Este módulo es puro: recibe candidatos y
devuelve una decisión, sin tocar la base de datos ni la red, para poder probarse
de forma aislada.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

POLICY_CAPACITY_BALANCED = "capacity_balanced"
POLICY_LOAD_BALANCED = "load_balanced"
POLICY_MANUAL = "manual"
POLICY_PRIORITY = "priority"
POLICY_AUTOMATIC = "automatic"

SUPPORTED_POLICIES: frozenset[str] = frozenset(
    {
        POLICY_CAPACITY_BALANCED,
        POLICY_LOAD_BALANCED,
        POLICY_MANUAL,
        POLICY_PRIORITY,
        POLICY_AUTOMATIC,
    }
)

_ACTIVE_STATE = "active"

#: Peso de la componente de capacidad y de carga en la política automática.
_AUTOMATIC_CAPACITY_WEIGHT = 0.6
_AUTOMATIC_LOAD_WEIGHT = 0.4


@dataclass(frozen=True, slots=True)
class NodeCandidate:
    """Instantánea de un nodo evaluable para colocar una Historia."""

    node_id: uuid.UUID
    name: str
    state: str
    priority: int
    stories_count: int
    capacity_bytes: int | None = None
    used_bytes: int | None = None
    available_bytes: int | None = None
    capacity_warning_percent: int = 85


@dataclass(frozen=True, slots=True)
class CandidateScore:
    """Puntuación de un nodo candidato dentro de una decisión."""

    node_id: uuid.UUID
    score: float
    eligible: bool
    reason: str


@dataclass(frozen=True, slots=True)
class PlacementDecision:
    """Resultado de aplicar una política de asignación."""

    selected_node_id: uuid.UUID | None
    policy: str
    reason: str
    candidates: list[CandidateScore]


def compute_available(candidate: NodeCandidate) -> int | None:
    """Bytes disponibles del nodo, usando el valor declarado o derivándolo."""
    if candidate.available_bytes is not None:
        return candidate.available_bytes
    if candidate.capacity_bytes is None:
        return None
    used = candidate.used_bytes or 0
    return max(0, candidate.capacity_bytes - used)


def _has_capacity_data(candidates: Iterable[NodeCandidate]) -> bool:
    return any(c.capacity_bytes is not None for c in candidates)


def _normalize(values: Mapping[uuid.UUID, float]) -> dict[uuid.UUID, float]:
    """Escala las puntuaciones al rango ``[0, 1]`` respecto al máximo."""
    positive = [v for v in values.values() if v > 0]
    if not positive:
        return {key: 0.0 for key in values}
    highest = max(positive)
    return {key: (value / highest) for key, value in values.items()}


def _eligibility(candidate: NodeCandidate, requested_bytes: int | None) -> tuple[bool, str]:
    """Determina si un nodo puede recibir la Historia."""
    if candidate.state != _ACTIVE_STATE:
        return False, f"estado {candidate.state}"
    if requested_bytes is not None and candidate.capacity_bytes is not None:
        available = compute_available(candidate)
        if available is not None and available < requested_bytes:
            return False, "capacidad insuficiente"
    return True, "elegible"


def _capacity_raws(candidates: list[NodeCandidate]) -> dict[uuid.UUID, float]:
    if _has_capacity_data(candidates):
        raws: dict[uuid.UUID, float] = {}
        for candidate in candidates:
            available = compute_available(candidate)
            raws[candidate.node_id] = float(available) if available is not None else 0.0
        return raws
    # Sin datos de capacidad se aproxima por carga invertida.
    return {
        candidate.node_id: 1.0 / (1.0 + candidate.stories_count) for candidate in candidates
    }


def _load_raws(candidates: list[NodeCandidate]) -> dict[uuid.UUID, float]:
    return {
        candidate.node_id: 1.0 / (1.0 + candidate.stories_count) for candidate in candidates
    }


def _priority_raws(candidates: list[NodeCandidate]) -> dict[uuid.UUID, float]:
    return {candidate.node_id: float(candidate.priority) for candidate in candidates}


def _scores_for_policy(
    policy: str,
    candidates: list[NodeCandidate],
    eligible_ids: set[uuid.UUID],
) -> dict[uuid.UUID, float]:
    if policy == POLICY_PRIORITY:
        return _normalize(_priority_raws(candidates))
    if policy == POLICY_LOAD_BALANCED:
        return _normalize(_load_raws(candidates))
    if policy == POLICY_CAPACITY_BALANCED:
        return _normalize(_capacity_raws(candidates))
    if policy == POLICY_AUTOMATIC:
        capacity = _normalize(_capacity_raws(candidates))
        load = _normalize(_load_raws(candidates))
        return {
            candidate.node_id: (
                capacity.get(candidate.node_id, 0.0) * _AUTOMATIC_CAPACITY_WEIGHT
                + load.get(candidate.node_id, 0.0) * _AUTOMATIC_LOAD_WEIGHT
            )
            for candidate in candidates
        }
    # Política manual: solo puntúa el nodo preferido (tratado por el llamador).
    return {node_id: (1.0 if node_id in eligible_ids else 0.0) for node_id in eligible_ids}


def _describe(policy: str) -> str:
    return {
        POLICY_CAPACITY_BALANCED: "mayor capacidad disponible",
        POLICY_LOAD_BALANCED: "menor carga (Historias asignadas)",
        POLICY_PRIORITY: "mayor prioridad configurada",
        POLICY_AUTOMATIC: "mejor equilibrio entre capacidad y carga",
        POLICY_MANUAL: "nodo preferido indicado",
    }.get(policy, "política configurada")


def _coerce_uuid(value: Any) -> uuid.UUID | None:
    if isinstance(value, uuid.UUID):
        return value
    if isinstance(value, str):
        try:
            return uuid.UUID(value)
        except ValueError:
            return None
    return None


def select_node(
    candidates: Iterable[NodeCandidate],
    *,
    policy: str,
    policy_params: Mapping[str, Any] | None = None,
    requested_bytes: int | None = None,
    preferred_node_id: uuid.UUID | None = None,
) -> PlacementDecision:
    """Elige el nodo destino aplicando la política indicada.

    Devuelve siempre una decisión con la lista de candidatos evaluados, aunque no
    haya nodo seleccionable (por ejemplo, si todos están inactivos).
    """
    policy = policy if policy in SUPPORTED_POLICIES else POLICY_CAPACITY_BALANCED
    candidate_list = list(candidates)
    total = len(candidate_list)

    eligibility: dict[uuid.UUID, tuple[bool, str]] = {
        candidate.node_id: _eligibility(candidate, requested_bytes)
        for candidate in candidate_list
    }
    eligible_ids = {node_id for node_id, (ok, _) in eligibility.items() if ok}

    scores: dict[uuid.UUID, float]
    if policy == POLICY_MANUAL:
        preferred = preferred_node_id
        eligible_ids = {preferred} if preferred in eligible_ids else set()
        scores = {candidate.node_id: 0.0 for candidate in candidate_list}
        if preferred is not None:
            scores[preferred] = 1.0
    else:
        scores = _scores_for_policy(policy, candidate_list, eligible_ids)

    scored: list[CandidateScore] = []
    selected: uuid.UUID | None = None
    best_score = -1.0
    for candidate in candidate_list:
        ok, reason = eligibility[candidate.node_id]
        if policy == POLICY_MANUAL and ok and candidate.node_id != preferred_node_id:
            ok = False
            reason = "no es el nodo preferido"
        score = scores.get(candidate.node_id, 0.0)
        scored.append(
            CandidateScore(
                node_id=candidate.node_id,
                score=round(score, 4),
                eligible=ok,
                reason=reason,
            )
        )
        if ok and score > best_score:
            best_score = score
            selected = candidate.node_id

    if policy == POLICY_MANUAL:
        if selected is not None:
            reason_text = f"{_describe(policy)} (1/{total} nodos evaluados)"
        else:
            reason_text = "La política manual requiere un nodo preferido elegible"
    elif selected is not None:
        reason_text = f"{_describe(policy)} ({len(eligible_ids)}/{total} nodos evaluados)"
    else:
        reason_text = "No hay nodos activos con capacidad disponible"

    scored.sort(key=lambda item: (not item.eligible, -item.score))

    return PlacementDecision(
        selected_node_id=selected,
        policy=policy,
        reason=reason_text,
        candidates=scored,
    )


def resolve_preferred(
    policy: str,
    policy_params: Mapping[str, Any] | None,
    preferred_node_id: uuid.UUID | None,
) -> uuid.UUID | None:
    """Resuelve el nodo preferido, admitiendo ``policy_params['node_id']``."""
    if preferred_node_id is not None:
        return preferred_node_id
    if policy_params:
        return _coerce_uuid(policy_params.get("node_id"))
    return None


__all__ = [
    "POLICY_AUTOMATIC",
    "POLICY_CAPACITY_BALANCED",
    "POLICY_LOAD_BALANCED",
    "POLICY_MANUAL",
    "POLICY_PRIORITY",
    "SUPPORTED_POLICIES",
    "CandidateScore",
    "NodeCandidate",
    "PlacementDecision",
    "compute_available",
    "resolve_preferred",
    "select_node",
]
