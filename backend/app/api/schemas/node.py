"""Esquemas del dominio de nodos de almacenamiento (contrato §4)."""

from __future__ import annotations

import uuid
from typing import Any

from pydantic import BaseModel, Field

from app.api.schemas.common import OrmModel
from app.shared.types import UtcDatetime


class NodeCreate(BaseModel):
    """Cuerpo de `POST /nodes`."""

    name: str = Field(min_length=1, max_length=200)
    provider: str = "postgres"
    service_type: str = "self_hosted"
    host: str = Field(min_length=1)
    port: int = Field(ge=1, le=65535)
    database_name: str = Field(min_length=1)
    username: str = Field(min_length=1)
    password: str = Field(min_length=1)
    ssl_mode: str = "prefer"
    connection_params: dict[str, Any] = Field(default_factory=dict)
    priority: int = 100
    max_connections: int = Field(default=20, ge=1)
    pool_size: int = Field(default=5, ge=1)
    capacity_bytes: int | None = Field(default=None, ge=0)
    capacity_warning_percent: int = Field(default=85, ge=1, le=100)


class NodeUpdate(BaseModel):
    """Cuerpo de `PATCH /nodes/{node_id}`. `password` opcional (se conserva)."""

    name: str | None = Field(default=None, min_length=1, max_length=200)
    provider: str | None = None
    service_type: str | None = None
    host: str | None = Field(default=None, min_length=1)
    port: int | None = Field(default=None, ge=1, le=65535)
    database_name: str | None = Field(default=None, min_length=1)
    username: str | None = Field(default=None, min_length=1)
    password: str | None = Field(default=None, min_length=1)
    ssl_mode: str | None = None
    connection_params: dict[str, Any] | None = None
    priority: int | None = None
    max_connections: int | None = Field(default=None, ge=1)
    pool_size: int | None = Field(default=None, ge=1)
    capacity_bytes: int | None = Field(default=None, ge=0)
    capacity_warning_percent: int | None = Field(default=None, ge=1, le=100)


class NodeRead(OrmModel):
    """Representación pública de un nodo (nunca incluye credenciales)."""

    id: uuid.UUID
    name: str
    provider: str
    service_type: str
    host: str
    port: int
    database_name: str
    username: str
    ssl_mode: str
    state: str
    priority: int
    max_connections: int
    pool_size: int
    capacity_bytes: int | None
    used_bytes: int | None
    available_bytes: int | None
    stories_count: int
    capacity_warning_percent: int
    last_check_at: UtcDatetime | None = None
    schema_version: str | None = None
    migration_state: str
    has_credentials: bool = True
    created_at: UtcDatetime
    updated_at: UtcDatetime


class NodeStateChange(BaseModel):
    """Cuerpo de `POST /nodes/{node_id}/state`."""

    state: str
    reason: str | None = None
    confirm: bool = False


class NodeTestCapabilities(BaseModel):
    """Capacidades detectadas en la comprobación de conexión."""

    can_create_schema: bool = False
    can_read_write: bool = False


class NodeTestResult(BaseModel):
    """Respuesta de `POST /nodes/{node_id}/test`."""

    ok: bool
    latency_ms: int | None = None
    server_version: str | None = None
    capabilities: NodeTestCapabilities | None = None
    error: str | None = None


class NodeSetupResult(BaseModel):
    """Respuesta de `POST /nodes/{node_id}/setup`."""

    node_id: uuid.UUID
    state: str
    schema_version: str | None = None
    applied_revisions: list[str] = Field(default_factory=list)
    already_up_to_date: bool = False


class NodeHealthCheckRead(OrmModel):
    """Representación pública de una comprobación de salud."""

    id: uuid.UUID
    node_id: uuid.UUID
    ok: bool
    state: str
    latency_ms: int | None = None
    message: str | None = None
    checked_at: UtcDatetime


class NodeConnections(BaseModel):
    """Métricas de conexiones del nodo."""

    max: int | None = None
    pool: int | None = None
    active: int | None = None


class NodeMetricsRead(BaseModel):
    """Respuesta de `GET /nodes/{node_id}/metrics`."""

    node_id: uuid.UUID
    capacity_bytes: int | None = None
    used_bytes: int | None = None
    available_bytes: int | None = None
    used_percent: float | None = None
    stories_count: int = 0
    connections: NodeConnections | None = None
    measured_at: str | None = None


__all__ = [
    "NodeConnections",
    "NodeCreate",
    "NodeHealthCheckRead",
    "NodeMetricsRead",
    "NodeRead",
    "NodeSetupResult",
    "NodeStateChange",
    "NodeTestCapabilities",
    "NodeTestResult",
    "NodeUpdate",
]
