"""Cuentas de usuario, sesiones, recuperación y cuotas (Fase 12).

Amplía ``owners`` para que sea la cuenta con la que una persona se registra y
accede (correo, hash de contraseña, estado y rol) y crea las tablas de soporte:
``owner_sessions`` (tokens opacos de sesión, solo con su hash), 
``password_reset_tokens`` (enlaces de recuperación de un solo uso) y
``usage_counters`` (cuotas de uso por cuenta y periodo). Nunca se guarda
contenido narrativo ni contraseñas en claro.

Revision ID: control_0006
Revises: control_0005
Create Date: 2026-12-27

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "control_0006"
down_revision: str | None = "control_0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_NOW = sa.text("now()")


def upgrade() -> None:
    op.add_column("owners", sa.Column("email", sa.Text(), nullable=True))
    op.add_column("owners", sa.Column("password_hash", sa.Text(), nullable=True))
    op.add_column(
        "owners",
        sa.Column(
            "is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")
        ),
    )
    op.add_column(
        "owners",
        sa.Column(
            "is_admin", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
    )
    op.add_column(
        "owners", sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.create_unique_constraint("uq_owners_email", "owners", ["email"])

    op.create_table(
        "owner_sessions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "owner_id",
            sa.Uuid(),
            sa.ForeignKey("owners.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("user_agent", sa.Text(), nullable=True),
        sa.Column("client_ip", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.UniqueConstraint("token_hash", name="uq_owner_sessions_token_hash"),
    )
    op.create_index("ix_owner_sessions_owner_id", "owner_sessions", ["owner_id"])

    op.create_table(
        "password_reset_tokens",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "owner_id",
            sa.Uuid(),
            sa.ForeignKey("owners.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.UniqueConstraint("token_hash", name="uq_password_reset_tokens_token_hash"),
    )
    op.create_index(
        "ix_password_reset_tokens_owner_id", "password_reset_tokens", ["owner_id"]
    )

    op.create_table(
        "usage_counters",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "owner_id",
            sa.Uuid(),
            sa.ForeignKey("owners.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("metric", sa.String(length=64), nullable=False),
        sa.Column("period_key", sa.String(length=32), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.UniqueConstraint(
            "owner_id",
            "metric",
            "period_key",
            name="uq_usage_counters_owner_metric_period",
        ),
    )
    op.create_index("ix_usage_counters_owner_id", "usage_counters", ["owner_id"])


def downgrade() -> None:
    op.drop_index("ix_usage_counters_owner_id", table_name="usage_counters")
    op.drop_table("usage_counters")
    op.drop_index("ix_password_reset_tokens_owner_id", table_name="password_reset_tokens")
    op.drop_table("password_reset_tokens")
    op.drop_index("ix_owner_sessions_owner_id", table_name="owner_sessions")
    op.drop_table("owner_sessions")
    op.drop_constraint("uq_owners_email", "owners", type_="unique")
    op.drop_column("owners", "last_login_at")
    op.drop_column("owners", "is_admin")
    op.drop_column("owners", "is_active")
    op.drop_column("owners", "password_hash")
    op.drop_column("owners", "email")
