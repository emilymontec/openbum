"""Memoria narrativa e indicadores de resumen automático (Fase 4).

Añade ``memory_entries`` (memoria compartida de Historia y memoria de
conversación, con procedencia, aprobación e historial de cambios, RF-04.1) y
los campos de seguimiento del resumen automático en ``conversations``
(RF-04.4). Una propuesta pendiente de aprobación es una entrada de memoria con
``status="pending_approval"``: no hay tabla separada de propuestas.

Revision ID: node_0003
Revises: node_0002
Create Date: 2026-12-04

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "node_0003"
down_revision: str | None = "node_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_JSONB = postgresql.JSONB(astext_type=sa.Text())
_NOW = sa.text("now()")
_EMPTY_ARRAY = sa.text("'[]'::jsonb")


def upgrade() -> None:
    op.add_column(
        "conversations",
        sa.Column(
            "summarized_through_sequence", sa.Integer(), nullable=False, server_default=sa.text("0")
        ),
    )
    op.add_column(
        "conversations",
        sa.Column("summary_updated_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "memory_entries",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "story_id",
            sa.Uuid(),
            sa.ForeignKey("stories.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "conversation_id",
            sa.Uuid(),
            sa.ForeignKey("conversations.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("scope", sa.Text(), nullable=False, server_default="story"),
        sa.Column("entry_type", sa.Text(), nullable=False, server_default="note"),
        sa.Column("status", sa.Text(), nullable=False, server_default="contextual"),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("source", sa.Text(), nullable=True),
        sa.Column("author", sa.Text(), nullable=False, server_default="user"),
        sa.Column("approved", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("classification_notes", _JSONB, nullable=False, server_default=_EMPTY_ARRAY),
        sa.Column("related_entry_ids", _JSONB, nullable=False, server_default=_EMPTY_ARRAY),
        sa.Column("history", _JSONB, nullable=False, server_default=_EMPTY_ARRAY),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
    )
    op.create_index("ix_memory_entries_status", "memory_entries", ["status"])
    op.create_index(
        "ix_memory_entries_story_id_scope_status",
        "memory_entries",
        ["story_id", "scope", "status"],
    )
    op.create_index(
        "ix_memory_entries_conversation_id", "memory_entries", ["conversation_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_memory_entries_conversation_id", table_name="memory_entries")
    op.drop_index("ix_memory_entries_story_id_scope_status", table_name="memory_entries")
    op.drop_index("ix_memory_entries_status", table_name="memory_entries")
    op.drop_table("memory_entries")
    op.drop_column("conversations", "summary_updated_at")
    op.drop_column("conversations", "summarized_through_sequence")
