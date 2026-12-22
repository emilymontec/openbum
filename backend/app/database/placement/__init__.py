"""Políticas de asignación de Historias a nodos de almacenamiento."""

from __future__ import annotations

from app.database.placement.policies import (
    POLICY_AUTOMATIC,
    POLICY_CAPACITY_BALANCED,
    POLICY_LOAD_BALANCED,
    POLICY_MANUAL,
    POLICY_PRIORITY,
    SUPPORTED_POLICIES,
    CandidateScore,
    NodeCandidate,
    PlacementDecision,
    compute_available,
    resolve_preferred,
    select_node,
)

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
