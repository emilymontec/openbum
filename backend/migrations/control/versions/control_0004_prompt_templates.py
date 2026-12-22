"""Plantillas del Mejorador de prompts (Fase 7.2).

Crea ``prompt_templates``: configuración reutilizable del Mejorador de
prompts (sección 6.8), no contenido narrativo ni memoria. Vive en la Control
Database igual que ``ai_writing_profiles``. ``story_id`` es una referencia
opaca opcional (sin clave foránea: la Historia vive en un Storage Node
independiente, Multi-DB no permite relaciones entre nodos distintos).

Revision ID: control_0004
Revises: control_0003
Create Date: 2026-12-19

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "control_0004"
down_revision: str | None = "control_0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_NOW = sa.text("now()")


def upgrade() -> None:
    op.create_table(
        "prompt_templates",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("story_id", sa.Uuid(), nullable=True),
        sa.Column(
            "context_mode", sa.Text(), nullable=False, server_default=sa.text("'none'")
        ),
        sa.Column("base_request", sa.Text(), nullable=True),
        sa.Column("improved_prompt", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
    )
    op.create_index(
        "ix_prompt_templates_story_id", "prompt_templates", ["story_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_prompt_templates_story_id", table_name="prompt_templates")
    op.drop_table("prompt_templates")
