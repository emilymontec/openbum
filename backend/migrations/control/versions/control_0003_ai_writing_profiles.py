"""Perfiles de escritura globales (Fase 8).

Crea ``ai_writing_profiles`` descrita en ADR-0020: configuración de comportamiento
del asistente (tono, punto de vista, ritmo, etc.), reutilizable entre Historias.
No es contenido narrativo ni memoria; vive en la Control Database igual que
``model_connections``.

Revision ID: control_0003
Revises: control_0002
Create Date: 2026-12-11

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "control_0003"
down_revision: str | None = "control_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_NOW = sa.text("now()")


def upgrade() -> None:
    op.create_table(
        "ai_writing_profiles",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("tone", sa.Text(), nullable=True),
        sa.Column("point_of_view", sa.Text(), nullable=True),
        sa.Column("verb_tense", sa.Text(), nullable=True),
        sa.Column("pacing", sa.Text(), nullable=True),
        sa.Column("detail_level", sa.Text(), nullable=True),
        sa.Column("dialogue_style", sa.Text(), nullable=True),
        sa.Column("emotional_intensity", sa.Text(), nullable=True),
        sa.Column("length_preference", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.UniqueConstraint("name", name="uq_ai_writing_profiles_name"),
    )


def downgrade() -> None:
    op.drop_table("ai_writing_profiles")
