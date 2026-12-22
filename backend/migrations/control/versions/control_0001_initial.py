"""Esquema inicial de la Control Database (Fase 1).

Crea las tablas de metadatos de infraestructura y configuración de aplicación
descritas en ``docs/architecture/modelo-datos.md`` §3.

Revision ID: control_0001
Revises:
Create Date: 2026-11-29

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "control_0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_JSONB = postgresql.JSONB(astext_type=sa.Text())
_NOW = sa.text("now()")
_EMPTY_JSON = sa.text("'{}'::jsonb")


def upgrade() -> None:
    op.create_table(
        "owners",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("display_name", sa.Text(), nullable=False),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
    )

    op.create_table(
        "storage_nodes",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("provider", sa.Text(), nullable=False, server_default="postgres"),
        sa.Column("service_type", sa.Text(), nullable=False, server_default="self_hosted"),
        sa.Column("host", sa.Text(), nullable=False),
        sa.Column("port", sa.Integer(), nullable=False),
        sa.Column("database_name", sa.Text(), nullable=False),
        sa.Column("username", sa.Text(), nullable=False),
        sa.Column("password_encrypted", sa.Text(), nullable=False),
        sa.Column("ssl_mode", sa.Text(), nullable=False, server_default="prefer"),
        sa.Column("connection_params", _JSONB, nullable=False, server_default=_EMPTY_JSON),
        sa.Column("state", sa.Text(), nullable=False, server_default="pending_setup"),
        sa.Column("priority", sa.Integer(), nullable=False, server_default=sa.text("100")),
        sa.Column("max_connections", sa.Integer(), nullable=False, server_default=sa.text("20")),
        sa.Column("pool_size", sa.Integer(), nullable=False, server_default=sa.text("5")),
        sa.Column("capacity_bytes", sa.BigInteger(), nullable=True),
        sa.Column("used_bytes", sa.BigInteger(), nullable=True),
        sa.Column("available_bytes", sa.BigInteger(), nullable=True),
        sa.Column("stories_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column(
            "capacity_warning_percent",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("85"),
        ),
        sa.Column("last_check_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("schema_version", sa.String(length=64), nullable=True),
        sa.Column("migration_state", sa.Text(), nullable=False, server_default="unknown"),
        sa.Column("idempotency_key", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.UniqueConstraint("name", name="uq_storage_nodes_name"),
        sa.UniqueConstraint(
            "idempotency_key", name="uq_storage_nodes_idempotency_key"
        ),
    )

    op.create_table(
        "node_health_checks",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "node_id",
            sa.Uuid(),
            sa.ForeignKey("storage_nodes.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("state", sa.Text(), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("message", sa.Text(), nullable=True),
        sa.Column("details", _JSONB, nullable=False, server_default=_EMPTY_JSON),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
    )
    op.create_index("ix_node_health_checks_node_id", "node_health_checks", ["node_id"])

    op.create_table(
        "schema_versions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "node_id",
            sa.Uuid(),
            sa.ForeignKey("storage_nodes.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("revision", sa.String(length=64), nullable=False),
        sa.Column("checksum", sa.String(length=128), nullable=True),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.UniqueConstraint("node_id", "revision", name="uq_schema_versions_node_rev"),
    )
    op.create_index("ix_schema_versions_node_id", "schema_versions", ["node_id"])

    op.create_table(
        "story_catalog",
        sa.Column("story_id", sa.Uuid(), primary_key=True),
        sa.Column(
            "owner_id",
            sa.Uuid(),
            sa.ForeignKey("owners.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False, server_default="active"),
        sa.Column("language", sa.String(length=16), nullable=False, server_default="es"),
        sa.Column("word_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("idempotency_key", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.UniqueConstraint("idempotency_key", name="uq_story_catalog_idempotency_key"),
    )

    op.create_table(
        "story_assignments",
        sa.Column(
            "story_id",
            sa.Uuid(),
            sa.ForeignKey("story_catalog.story_id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "node_id",
            sa.Uuid(),
            sa.ForeignKey("storage_nodes.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("placement_policy", sa.Text(), nullable=False),
        sa.Column("placement_reason", sa.Text(), nullable=False),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
    )
    op.create_index("ix_story_assignments_node_id", "story_assignments", ["node_id"])

    op.create_table(
        "story_assignment_history",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "story_id",
            sa.Uuid(),
            sa.ForeignKey("story_catalog.story_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("from_node_id", sa.Uuid(), nullable=True),
        sa.Column("to_node_id", sa.Uuid(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("state", sa.Text(), nullable=False, server_default="completed"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
    )
    op.create_index(
        "ix_story_assignment_history_story_id", "story_assignment_history", ["story_id"]
    )

    op.create_table(
        "pending_operations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("operation_type", sa.String(length=64), nullable=False),
        sa.Column("story_id", sa.Uuid(), nullable=True),
        sa.Column(
            "node_id",
            sa.Uuid(),
            sa.ForeignKey("storage_nodes.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("payload", _JSONB, nullable=False, server_default=_EMPTY_JSON),
        sa.Column("state", sa.Text(), nullable=False, server_default="pending"),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("idempotency_key", sa.String(length=255), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.UniqueConstraint(
            "operation_type", "idempotency_key", name="uq_pending_operations_type_key"
        ),
    )
    op.create_index("ix_pending_operations_story_id", "pending_operations", ["story_id"])

    op.create_table(
        "routing_config",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("active_policy", sa.Text(), nullable=False, server_default="capacity_balanced"),
        sa.Column(
            "capacity_warning_percent",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("85"),
        ),
        sa.Column(
            "auto_assign_enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")
        ),
        sa.Column("policy_params", _JSONB, nullable=False, server_default=_EMPTY_JSON),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
    )

    op.create_table(
        "app_settings",
        sa.Column("key", sa.Text(), primary_key=True),
        sa.Column("value", _JSONB, nullable=False, server_default=_EMPTY_JSON),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
    )

    op.create_table(
        "audit_log",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("actor", sa.Text(), nullable=True),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("entity_type", sa.Text(), nullable=True),
        sa.Column("entity_id", sa.Uuid(), nullable=True),
        sa.Column("node_id", sa.Uuid(), nullable=True),
        sa.Column("metadata", _JSONB, nullable=False, server_default=_EMPTY_JSON),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
    )


def downgrade() -> None:
    op.drop_table("audit_log")
    op.drop_table("app_settings")
    op.drop_table("routing_config")
    op.drop_index("ix_pending_operations_story_id", table_name="pending_operations")
    op.drop_table("pending_operations")
    op.drop_index(
        "ix_story_assignment_history_story_id", table_name="story_assignment_history"
    )
    op.drop_table("story_assignment_history")
    op.drop_index("ix_story_assignments_node_id", table_name="story_assignments")
    op.drop_table("story_assignments")
    op.drop_table("story_catalog")
    op.drop_index("ix_schema_versions_node_id", table_name="schema_versions")
    op.drop_table("schema_versions")
    op.drop_index("ix_node_health_checks_node_id", table_name="node_health_checks")
    op.drop_table("node_health_checks")
    op.drop_table("storage_nodes")
    op.drop_table("owners")
