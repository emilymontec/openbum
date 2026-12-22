"""Esquemas de los endpoints de sistema (contrato §3)."""

from __future__ import annotations

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """`GET /health`."""

    status: str
    version: str
    time: str


class ReadyCheck(BaseModel):
    """Estado de una dependencia esencial."""

    ok: bool
    latency_ms: int | None = None


class ReadyResponse(BaseModel):
    """`GET /health/ready`."""

    status: str
    checks: dict[str, ReadyCheck]


class NodeHealthSummary(BaseModel):
    """Resumen de salud de un nodo para `GET /health/nodes`."""

    id: str
    name: str
    state: str
    reachable: bool
    latency_ms: int | None = None
    stories_count: int


class NodesHealthResponse(BaseModel):
    """`GET /health/nodes`."""

    nodes: list[NodeHealthSummary]


__all__ = [
    "HealthResponse",
    "NodeHealthSummary",
    "NodesHealthResponse",
    "ReadyCheck",
    "ReadyResponse",
]
