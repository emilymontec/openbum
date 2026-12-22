"""Esquema narrativo inicial del Storage Node (Fase 1).

Crea la raíz de aislamiento narrativo (``stories``) y su configuración
(``story_settings``). Las entidades narrativas de fases posteriores se añaden
sobre este mismo esquema (``docs/architecture/modelo-datos.md`` §4).

Revision ID: node_0001
Revises:
Create Date: 2026-11-29

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "node_0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_JSONB = postgresql.JSONB(astext_type=sa.Text())
_NOW = sa.text("now()")
_EMPTY_JSON = sa.text("'{}'::jsonb")


def upgrade() -> None:
    op.create_table(
        "stories",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.Text(), nullable=False, server_default="active"),
        sa.Column("language", sa.String(length=16), nullable=False, server_default="es"),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_stories_status", "stories", ["status"])

    op.create_table(
        "story_settings",
        sa.Column(
            "story_id",
            sa.Uuid(),
            sa.ForeignKey("stories.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "general_instructions", _JSONB, nullable=False, server_default=_EMPTY_JSON
        ),
        sa.Column("writing_preferences", _JSONB, nullable=False, server_default=_EMPTY_JSON),
        sa.Column("ai_config", _JSONB, nullable=False, server_default=_EMPTY_JSON),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
    )


def downgrade() -> None:
    op.drop_table("story_settings")
    op.drop_index("ix_stories_status", table_name="stories")
    op.drop_table("stories")
