"""Modelos de la Control Database.

Contiene únicamente metadatos de infraestructura y configuración de aplicación
(``docs/architecture/modelo-datos.md`` §3). Implementa las entidades necesarias
para la Fase 1: propietarios, nodos, comprobaciones de salud, catálogo de
Historias, asignaciones e historial, versiones de esquema, operaciones
pendientes, configuración de enrutamiento, ajustes y auditoría.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database.control_db.base import ControlBase
from app.shared.utils import new_uuid, utc_now

__all__ = [
    "AiWritingProfile",
    "AppSetting",
    "AuditLogEntry",
    "Backup",
    "BackupSettings",
    "ModelConnection",
    "ModelRegistryEntry",
    "NodeHealthCheck",
    "Owner",
    "OwnerSession",
    "PasswordResetToken",
    "PendingOperation",
    "PromptTemplate",
    "RoutingConfig",
    "SchemaVersion",
    "StorageNode",
    "StoryAssignment",
    "StoryAssignmentHistory",
    "StoryCatalogEntry",
    "UsageCounter",
]


def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(Uuid, primary_key=True, default=new_uuid)


def _created_at() -> Mapped[datetime]:
    return mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=func.now()
    )


def _updated_at() -> Mapped[datetime]:
    return mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
    )


class Owner(ControlBase):
    """Cuenta de usuario de la instancia (ADR-0010, ADR-0022).

    En el despliegue centralizado (Fase 12) esta entidad es la cuenta con la que
    una persona se registra y accede. ``email`` y ``password_hash`` son nulos en
    la cuenta de propietario heredada (sin credenciales), que sigue siendo
    accesible con el token de propietario (``OPENBUM_OWNER_TOKEN``).
    """

    __tablename__ = "owners"

    id: Mapped[uuid.UUID] = _uuid_pk()
    display_name: Mapped[str] = mapped_column(Text, nullable=False)
    #: Correo de la cuenta; nulo en la cuenta de propietario heredada.
    email: Mapped[str | None] = mapped_column(Text, nullable=True, unique=True)
    #: Hash de la contraseña (scrypt); nunca la contraseña en claro.
    password_hash: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_admin: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    last_login_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _updated_at()


class OwnerSession(ControlBase):
    """Sesión activa de una cuenta: token opaco con solo su hash almacenado.

    Nunca se guarda el token en claro, únicamente su hash SHA-256 (ADR-0022). El
    token se presenta en la cabecera ``Authorization: Bearer`` y se resuelve a
    la cuenta mientras no esté revocado ni caducado.
    """

    __tablename__ = "owner_sessions"

    id: Mapped[uuid.UUID] = _uuid_pk()
    owner_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("owners.id", ondelete="CASCADE"), nullable=False, index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(Text, nullable=True)
    client_ip: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = _created_at()


class PasswordResetToken(ControlBase):
    """Token de un solo uso para restablecer la contraseña de una cuenta."""

    __tablename__ = "password_reset_tokens"

    id: Mapped[uuid.UUID] = _uuid_pk()
    owner_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("owners.id", ondelete="CASCADE"), nullable=False, index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = _created_at()


class UsageCounter(ControlBase):
    """Contador de uso por cuenta, métrica y periodo (cuotas, Fase 12).

    Permite aplicar límites de uso acotados en el tiempo (por defecto, el mes
    natural) sin almacenar contenido narrativo: solo el recuento agregado.
    """

    __tablename__ = "usage_counters"
    __table_args__ = (
        UniqueConstraint(
            "owner_id",
            "metric",
            "period_key",
            name="uq_usage_counters_owner_metric_period",
        ),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    owner_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("owners.id", ondelete="CASCADE"), nullable=False, index=True
    )
    metric: Mapped[str] = mapped_column(String(64), nullable=False)
    period_key: Mapped[str] = mapped_column(String(32), nullable=False)
    count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _updated_at()


class StorageNode(ControlBase):
    """Registro de un nodo de almacenamiento PostgreSQL."""

    __tablename__ = "storage_nodes"

    id: Mapped[uuid.UUID] = _uuid_pk()
    name: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    provider: Mapped[str] = mapped_column(Text, nullable=False, default="postgres")
    service_type: Mapped[str] = mapped_column(Text, nullable=False, default="self_hosted")
    host: Mapped[str] = mapped_column(Text, nullable=False)
    port: Mapped[int] = mapped_column(Integer, nullable=False)
    database_name: Mapped[str] = mapped_column(Text, nullable=False)
    username: Mapped[str] = mapped_column(Text, nullable=False)
    password_encrypted: Mapped[str] = mapped_column(Text, nullable=False)
    ssl_mode: Mapped[str] = mapped_column(Text, nullable=False, default="prefer")
    connection_params: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    state: Mapped[str] = mapped_column(Text, nullable=False, default="pending_setup")
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    max_connections: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    pool_size: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    capacity_bytes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    used_bytes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    available_bytes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    stories_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    capacity_warning_percent: Mapped[int] = mapped_column(Integer, nullable=False, default=85)
    last_check_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    schema_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    migration_state: Mapped[str] = mapped_column(Text, nullable=False, default="unknown")
    # Clave de idempotencia del alta (ADR-0008): evita duplicar nodos al reintentar.
    idempotency_key: Mapped[str | None] = mapped_column(String(255), nullable=True, unique=True)
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _updated_at()


class NodeHealthCheck(ControlBase):
    """Resultado persistido de una comprobación de salud de un nodo."""

    __tablename__ = "node_health_checks"

    id: Mapped[uuid.UUID] = _uuid_pk()
    node_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("storage_nodes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(Text, nullable=False)
    state: Mapped[str] = mapped_column(Text, nullable=False)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    details: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    checked_at: Mapped[datetime] = _created_at()


class SchemaVersion(ControlBase):
    """Revisión de Alembic aplicada en un nodo (ADR-0004)."""

    __tablename__ = "schema_versions"
    __table_args__ = (UniqueConstraint("node_id", "revision", name="uq_schema_versions_node_rev"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    node_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("storage_nodes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    revision: Mapped[str] = mapped_column(String(64), nullable=False)
    checksum: Mapped[str | None] = mapped_column(String(128), nullable=True)
    applied_at: Mapped[datetime] = _created_at()


class StoryCatalogEntry(ControlBase):
    """Metadatos mínimos de una Historia para listar y enrutar."""

    __tablename__ = "story_catalog"

    story_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    owner_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("owners.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="active")
    language: Mapped[str] = mapped_column(String(16), nullable=False, default="es")
    word_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Clave de idempotencia del alta (ADR-0008).
    idempotency_key: Mapped[str | None] = mapped_column(String(255), nullable=True, unique=True)
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _updated_at()


class StoryAssignment(ControlBase):
    """Ubicación principal de una Historia (una por Historia)."""

    __tablename__ = "story_assignments"

    story_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("story_catalog.story_id", ondelete="CASCADE"), primary_key=True
    )
    node_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("storage_nodes.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    placement_policy: Mapped[str] = mapped_column(Text, nullable=False)
    placement_reason: Mapped[str] = mapped_column(Text, nullable=False)
    assigned_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _updated_at()


class StoryAssignmentHistory(ControlBase):
    """Historial de cambios de ubicación de una Historia (Fase 10)."""

    __tablename__ = "story_assignment_history"

    id: Mapped[uuid.UUID] = _uuid_pk()
    story_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("story_catalog.story_id", ondelete="CASCADE"), nullable=False, index=True
    )
    from_node_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    to_node_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    state: Mapped[str] = mapped_column(Text, nullable=False, default="completed")
    created_at: Mapped[datetime] = _created_at()


class PendingOperation(ControlBase):
    """Operación que afecta a más de un componente (saga, ADR-0008)."""

    __tablename__ = "pending_operations"
    __table_args__ = (
        UniqueConstraint(
            "operation_type", "idempotency_key", name="uq_pending_operations_type_key"
        ),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    operation_type: Mapped[str] = mapped_column(String(64), nullable=False)
    story_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True, index=True)
    node_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("storage_nodes.id", ondelete="SET NULL"), nullable=True
    )
    payload: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    state: Mapped[str] = mapped_column(Text, nullable=False, default="pending")
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    idempotency_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _updated_at()


class RoutingConfig(ControlBase):
    """Configuración activa de enrutamiento (fila única)."""

    __tablename__ = "routing_config"

    id: Mapped[uuid.UUID] = _uuid_pk()
    active_policy: Mapped[str] = mapped_column(Text, nullable=False, default="capacity_balanced")
    capacity_warning_percent: Mapped[int] = mapped_column(Integer, nullable=False, default=85)
    auto_assign_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    policy_params: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    updated_at: Mapped[datetime] = _updated_at()


class AppSetting(ControlBase):
    """Par clave/valor de configuración de aplicación."""

    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    value: Mapped[object] = mapped_column(JSONB, nullable=False, default=dict)
    updated_at: Mapped[datetime] = _updated_at()


class ModelConnection(ControlBase):
    """Conexión con un proveedor de modelos de IA (local o remoto).

    La credencial (`api_key_encrypted`) se cifra con AES-256-GCM (ADR-0005) y
    nunca se devuelve en claro. `is_local` distingue proveedores que se ejecutan
    en el equipo del usuario (por ejemplo Ollama) de los remotos. El envío a un
    proveedor remoto exige consentimiento explícito (`remote_consent_granted`,
    RF-08.5).
    """

    __tablename__ = "model_connections"

    id: Mapped[uuid.UUID] = _uuid_pk()
    name: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    provider: Mapped[str] = mapped_column(Text, nullable=False, default="openai_compatible")
    base_url: Mapped[str] = mapped_column(Text, nullable=False)
    api_key_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_local: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    remote_consent_granted: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    default_params: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    # Clave de idempotencia del alta (ADR-0008): evita duplicar conexiones al reintentar.
    idempotency_key: Mapped[str | None] = mapped_column(String(255), nullable=True, unique=True)
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _updated_at()


class ModelRegistryEntry(ControlBase):
    """Modelo concreto ofrecido por una conexión, con capacidades verificadas.

    Las capacidades solo se marcan como disponibles cuando el proveedor las
    confirma (RF-08.3): `capabilities` refleja lo descubierto, no lo supuesto.
    """

    __tablename__ = "model_registry"
    __table_args__ = (
        UniqueConstraint(
            "connection_id", "model_name", name="uq_model_registry_connection_model"
        ),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    connection_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("model_connections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    model_name: Mapped[str] = mapped_column(Text, nullable=False)
    display_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    context_window: Mapped[int | None] = mapped_column(Integer, nullable=True)
    capabilities: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    # Estado de conexión observado por última vez: unknown | online | offline | error.
    last_status: Mapped[str] = mapped_column(Text, nullable=False, default="unknown")
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _updated_at()


class AuditLogEntry(ControlBase):
    """Auditoría redactada: nunca contiene contenido narrativo ni credenciales."""

    __tablename__ = "audit_log"

    id: Mapped[uuid.UUID] = _uuid_pk()
    actor: Mapped[str | None] = mapped_column(Text, nullable=True)
    action: Mapped[str] = mapped_column(Text, nullable=False)
    entity_type: Mapped[str | None] = mapped_column(Text, nullable=True)
    entity_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    node_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    meta: Mapped[dict[str, object]] = mapped_column(
        "metadata", JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    created_at: Mapped[datetime] = _created_at()


class AiWritingProfile(ControlBase):
    """Perfil de escritura global y reutilizable (Fase 8, ADR-0020).

    No es contenido narrativo ni memoria: es configuración de comportamiento del
    asistente, igual que ``ModelConnection``. Una Historia puede referenciar uno
    por ``story_id`` desde ``story_settings.ai_config['writing_profile_id']`` y
    sobrescribir campos sueltos en ``story_settings.writing_preferences``; una
    conversación puede anularlo temporalmente sin persistir nada (ADR-0020).
    """

    __tablename__ = "ai_writing_profiles"

    id: Mapped[uuid.UUID] = _uuid_pk()
    name: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    tone: Mapped[str | None] = mapped_column(Text, nullable=True)
    point_of_view: Mapped[str | None] = mapped_column(Text, nullable=True)
    verb_tense: Mapped[str | None] = mapped_column(Text, nullable=True)
    pacing: Mapped[str | None] = mapped_column(Text, nullable=True)
    detail_level: Mapped[str | None] = mapped_column(Text, nullable=True)
    dialogue_style: Mapped[str | None] = mapped_column(Text, nullable=True)
    emotional_intensity: Mapped[str | None] = mapped_column(Text, nullable=True)
    length_preference: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _updated_at()


class PromptTemplate(ControlBase):
    """Plantilla guardada del Mejorador de prompts (Fase 7.2, sección 6.8).

    Es configuración reutilizable, igual que ``AiWritingProfile``: no es
    contenido narrativo ni memoria, por lo que vive en la Control Database.
    ``story_id`` es una referencia opaca opcional a una Historia (que vive en
    su propio Storage Node); no es una clave foránea porque Multi-DB no
    permite relaciones de ese tipo entre nodos independientes. Una plantilla
    con ``story_id`` nulo es reutilizable entre todas las Historias.
    """

    __tablename__ = "prompt_templates"

    id: Mapped[uuid.UUID] = _uuid_pk()
    name: Mapped[str] = mapped_column(Text, nullable=False)
    story_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    context_mode: Mapped[str] = mapped_column(Text, nullable=False, default="none")
    base_request: Mapped[str | None] = mapped_column(Text, nullable=True)
    improved_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _updated_at()


class Backup(ControlBase):
    """Metadatos de una copia de seguridad (Fase 10.3).

    Solo guarda metadatos: los bytes del artefacto viven en el almacén de copias
    (``app.modules.backups.store``) bajo ``storage_key``, nunca dentro de la
    Control Database. ``story_ids`` es una lista de referencias opacas (la
    Historia vive en un Storage Node), sin clave foránea. ``payload_sha256`` es
    el checksum del contenido (integridad); nunca se guarda contenido narrativo
    ni credenciales aquí.
    """

    __tablename__ = "backups"

    id: Mapped[uuid.UUID] = _uuid_pk()
    # full | story
    scope: Mapped[str] = mapped_column(Text, nullable=False, default="story", index=True)
    # pending | running | completed | failed
    status: Mapped[str] = mapped_column(Text, nullable=False, default="pending", index=True)
    story_ids: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    storage_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    encrypted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    checksum_alg: Mapped[str] = mapped_column(Text, nullable=False, default="sha256")
    payload_sha256: Mapped[str | None] = mapped_column(Text, nullable=True)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    file_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    format_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    app_version: Mapped[str | None] = mapped_column(Text, nullable=True)
    schema_revision: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    retention_keep: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = _created_at()
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class BackupSettings(ControlBase):
    """Política de copias automáticas, configurable por el operador (Fase 10.3).

    Fila única (singleton lógico, resuelta por el repositorio). La aplicación no
    incorpora un planificador propio: guarda la política (frecuencia, retención,
    alcance) y expone su último y próximo disparo; el disparo periódico lo hace
    un cron/CI externo que invoca el endpoint de copia automática, sin afirmar
    una programación interna que no existe.
    """

    __tablename__ = "backup_settings"

    id: Mapped[uuid.UUID] = _uuid_pk()
    auto_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    interval_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=24)
    retention: Mapped[int] = mapped_column(Integer, nullable=False, default=7)
    # full | story
    scope: Mapped[str] = mapped_column(Text, nullable=False, default="full")
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _updated_at()
