"""Copias de seguridad: metadatos y política automática (Fase 10.3).

Crea ``backups`` (metadatos de cada artefacto de copia: alcance, estado,
checksum e integridad; los bytes viven fuera de la Control Database, en el
almacén de copias) y ``backup_settings`` (fila única con la política de copias
automáticas: frecuencia, retención y alcance). No se guarda contenido narrativo
ni credenciales en ninguna de las dos tablas.

Revision ID: control_0005
Revises: control_0004
Create Date: 2026-12-24

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "control_0005"
down_revision: str | None = "control_0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_NOW = sa.text("now()")
_JSONB = postgresql.JSONB(astext_type=sa.Text())
_EMPTY_JSON = sa.text("'[]'::jsonb")


def upgrade() -> None:
    op.create_table(
        "backups",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("scope", sa.Text(), nullable=False, server_default=sa.text("'story'")),
        sa.Column("status", sa.Text(), nullable=False, server_default=sa.text("'pending'")),
        sa.Column("story_ids", _JSONB, nullable=False, server_default=_EMPTY_JSON),
        sa.Column("storage_key", sa.Text(), nullable=True),
        sa.Column("encrypted", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("checksum_alg", sa.Text(), nullable=False, server_default=sa.text("'sha256'")),
        sa.Column("payload_sha256", sa.Text(), nullable=True),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False, server_default=sa.text("0")),
        sa.Column("file_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("format_version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("app_version", sa.Text(), nullable=True),
        sa.Column("schema_revision", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("retention_keep", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_backups_scope", "backups", ["scope"], unique=False)
    op.create_index("ix_backups_status", "backups", ["status"], unique=False)

    op.create_table(
        "backup_settings",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("auto_enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("interval_hours", sa.Integer(), nullable=False, server_default=sa.text("24")),
        sa.Column("retention", sa.Integer(), nullable=False, server_default=sa.text("7")),
        sa.Column("scope", sa.Text(), nullable=False, server_default=sa.text("'full'")),
        sa.Column("last_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
    )


def downgrade() -> None:
    op.drop_table("backup_settings")
    op.drop_index("ix_backups_status", table_name="backups")
    op.drop_index("ix_backups_scope", table_name="backups")
    op.drop_table("backups")
