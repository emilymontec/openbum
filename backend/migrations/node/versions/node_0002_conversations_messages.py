"""Conversaciones y mensajes del esquema narrativo (Fase 2).

Añade sobre el esquema de la Fase 1 las conversaciones por Historia y los
mensajes que cuelgan de cada conversación. ``story_id`` se replica en los
mensajes para filtrar siempre por Historia (aislamiento, ``modelo-datos.md``
§4.1) e incluye los índices mínimos: ``(story_id, created_at)`` y
``(conversation_id, sequence)``.

Revision ID: node_0002
Revises: node_0001
Create Date: 2026-12-02

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "node_0002"
down_revision: str | None = "node_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_JSONB = postgresql.JSONB(astext_type=sa.Text())
_NOW = sa.text("now()")
_EMPTY_JSON = sa.text("'{}'::jsonb")


def upgrade() -> None:
    op.create_table(
        "conversations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "story_id",
            sa.Uuid(),
            sa.ForeignKey("stories.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("purpose", sa.Text(), nullable=True),
        sa.Column("status", sa.Text(), nullable=False, server_default="active"),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column(
            "summary_version", sa.Integer(), nullable=False, server_default=sa.text("0")
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.Column(
            "last_activity_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW
        ),
    )
    op.create_index("ix_conversations_status", "conversations", ["status"])
    op.create_index(
        "ix_conversations_story_id_created_at", "conversations", ["story_id", "created_at"]
    )

    op.create_table(
        "messages",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "conversation_id",
            sa.Uuid(),
            sa.ForeignKey("conversations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "story_id",
            sa.Uuid(),
            sa.ForeignKey("stories.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("role", sa.Text(), nullable=False, server_default="user"),
        sa.Column("content", sa.Text(), nullable=False, server_default=""),
        sa.Column("state", sa.Text(), nullable=False, server_default="completed"),
        sa.Column("model_name", sa.Text(), nullable=True),
        sa.Column("metadata", _JSONB, nullable=False, server_default=_EMPTY_JSON),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
    )
    op.create_index(
        "ix_messages_conversation_id_sequence", "messages", ["conversation_id", "sequence"]
    )
    op.create_index("ix_messages_story_id_created_at", "messages", ["story_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_messages_story_id_created_at", table_name="messages")
    op.drop_index("ix_messages_conversation_id_sequence", table_name="messages")
    op.drop_table("messages")
    op.drop_index("ix_conversations_story_id_created_at", table_name="conversations")
    op.drop_index("ix_conversations_status", table_name="conversations")
    op.drop_table("conversations")
