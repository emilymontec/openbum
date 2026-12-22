"""Endpoints de sistema: latidos, preparación y salud de nodos (contrato §3)."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.dependencies import ControlSessionDep
from app.api.schemas.health import (
    HealthResponse,
    NodeHealthSummary,
    NodesHealthResponse,
    ReadyCheck,
    ReadyResponse,
)
from app.core.config import get_settings
from app.database.control_db.session import ping_control_database
from app.database.registry import health_summary
from app.shared.utils import to_iso, utc_now

router = APIRouter(tags=["sistema"])


@router.get("/health", response_model=HealthResponse, summary="Latido y versión")
async def get_health() -> HealthResponse:
    """Devuelve el latido del servicio y su versión."""
    settings = get_settings()
    return HealthResponse(
        status="ok", version=settings.version, time=to_iso(utc_now()) or ""
    )


@router.get("/health/ready", response_model=ReadyResponse, summary="Preparación")
async def get_readiness() -> ReadyResponse:
    """Comprueba las dependencias esenciales (Control Database)."""
    ok, latency = await ping_control_database()
    checks = {"control_database": ReadyCheck(ok=ok, latency_ms=latency)}
    status = "ready" if ok else "degraded"
    return ReadyResponse(status=status, checks=checks)


@router.get("/health/nodes", response_model=NodesHealthResponse, summary="Salud de nodos")
async def get_nodes_health(session: ControlSessionDep) -> NodesHealthResponse:
    """Resumen de alcanzabilidad y latencia de todos los nodos registrados."""
    summaries = await health_summary(session)
    return NodesHealthResponse(
        nodes=[
            NodeHealthSummary(
                id=str(item.id),
                name=item.name,
                state=item.state,
                reachable=item.reachable,
                latency_ms=item.latency_ms,
                stories_count=item.stories_count,
            )
            for item in summaries
        ]
    )


__all__ = ["router"]
