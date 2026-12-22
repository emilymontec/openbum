"""Fandoms, personajes y relaciones (Fase 5, ADR-0011).

Añade las fichas base de fandom (``fandoms``, ``fandom_sources``,
``fandom_characters``, ``fandom_relationships``) y las entidades propias de
una Historia (``story_fandoms``, ``story_characters``,
``story_relationships``). Ambos grupos usan el mismo esquema de nodo: las
fichas base solo se leen/escriben en el nodo designado como referencia
(``fandom_service.ensure_reference_node_id``, ADR-0011); los demás nodos las
tienen vacías.

Revision ID: node_0004
Revises: node_0003
Create Date: 2026-12-04

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "node_0004"
down_revision: str | None = "node_0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_JSONB = postgresql.JSONB(astext_type=sa.Text())
_NOW = sa.text("now()")
_EMPTY_ARRAY = sa.text("'[]'::jsonb")
_EMPTY_OBJECT = sa.text("'{}'::jsonb")


def upgrade() -> None:
    op.create_table(
        "fandoms",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("status", sa.Text(), nullable=False, server_default="active"),
        sa.Column("merged_into_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_fandoms_name", "fandoms", ["name"])
    op.create_index("ix_fandoms_status", "fandoms", ["status"])

    op.create_table(
        "fandom_sources",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "fandom_id", sa.Uuid(), sa.ForeignKey("fandoms.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("source_type", sa.Text(), nullable=False, server_default="other"),
        sa.Column("location", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
    )
    op.create_index("ix_fandom_sources_fandom_id", "fandom_sources", ["fandom_id"])

    op.create_table(
        "fandom_characters",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "fandom_id", sa.Uuid(), sa.ForeignKey("fandoms.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("aliases", _JSONB, nullable=False, server_default=_EMPTY_ARRAY),
        sa.Column("profile", _JSONB, nullable=False, server_default=_EMPTY_OBJECT),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("origin", sa.Text(), nullable=False, server_default="user_input"),
        sa.Column("status", sa.Text(), nullable=False, server_default="active"),
        sa.Column("merged_into_id", sa.Uuid(), nullable=True),
        sa.Column("history", _JSONB, nullable=False, server_default=_EMPTY_ARRAY),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_fandom_characters_fandom_id", "fandom_characters", ["fandom_id"])
    op.create_index("ix_fandom_characters_name", "fandom_characters", ["name"])
    op.create_index("ix_fandom_characters_status", "fandom_characters", ["status"])

    op.create_table(
        "fandom_relationships",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "fandom_id", sa.Uuid(), sa.ForeignKey("fandoms.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "from_character_id",
            sa.Uuid(),
            sa.ForeignKey("fandom_characters.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "to_character_id",
            sa.Uuid(),
            sa.ForeignKey("fandom_characters.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("kind", sa.Text(), nullable=False, server_default="other"),
        sa.Column("confirmation_state", sa.Text(), nullable=False, server_default="canon"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("evolution", _JSONB, nullable=False, server_default=_EMPTY_ARRAY),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
    )
    op.create_index("ix_fandom_relationships_fandom_id", "fandom_relationships", ["fandom_id"])

    op.create_table(
        "story_fandoms",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "story_id", sa.Uuid(), sa.ForeignKey("stories.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("fandom_id", sa.Uuid(), nullable=False),
        sa.Column("local_notes", _JSONB, nullable=False, server_default=_EMPTY_OBJECT),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
    )
    op.create_index("ix_story_fandoms_story_id", "story_fandoms", ["story_id"])
    op.create_index(
        "ix_story_fandoms_story_id_fandom_id",
        "story_fandoms",
        ["story_id", "fandom_id"],
        unique=True,
    )

    op.create_table(
        "story_characters",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "story_id", sa.Uuid(), sa.ForeignKey("stories.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("base_character_id", sa.Uuid(), nullable=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False, server_default="original"),
        sa.Column("profile", _JSONB, nullable=False, server_default=_EMPTY_OBJECT),
        sa.Column("overrides", _JSONB, nullable=False, server_default=_EMPTY_OBJECT),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("origin", sa.Text(), nullable=False, server_default="user_input"),
        sa.Column("status", sa.Text(), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_story_characters_story_id", "story_characters", ["story_id"])
    op.create_index("ix_story_characters_name", "story_characters", ["name"])
    op.create_index("ix_story_characters_status", "story_characters", ["status"])

    op.create_table(
        "story_relationships",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "story_id", sa.Uuid(), sa.ForeignKey("stories.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "from_character_id",
            sa.Uuid(),
            sa.ForeignKey("story_characters.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "to_character_id",
            sa.Uuid(),
            sa.ForeignKey("story_characters.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("kind", sa.Text(), nullable=False, server_default="other"),
        sa.Column("perspective", _JSONB, nullable=False, server_default=_EMPTY_OBJECT),
        sa.Column("confirmation_state", sa.Text(), nullable=False, server_default="canon"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("evolution", _JSONB, nullable=False, server_default=_EMPTY_ARRAY),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
    )
    op.create_index("ix_story_relationships_story_id", "story_relationships", ["story_id"])


def downgrade() -> None:
    op.drop_index("ix_story_relationships_story_id", table_name="story_relationships")
    op.drop_table("story_relationships")
    op.drop_index("ix_story_characters_status", table_name="story_characters")
    op.drop_index("ix_story_characters_name", table_name="story_characters")
    op.drop_index("ix_story_characters_story_id", table_name="story_characters")
    op.drop_table("story_characters")
    op.drop_index("ix_story_fandoms_story_id_fandom_id", table_name="story_fandoms")
    op.drop_index("ix_story_fandoms_story_id", table_name="story_fandoms")
    op.drop_table("story_fandoms")
    op.drop_index("ix_fandom_relationships_fandom_id", table_name="fandom_relationships")
    op.drop_table("fandom_relationships")
    op.drop_index("ix_fandom_characters_status", table_name="fandom_characters")
    op.drop_index("ix_fandom_characters_name", table_name="fandom_characters")
    op.drop_index("ix_fandom_characters_fandom_id", table_name="fandom_characters")
    op.drop_table("fandom_characters")
    op.drop_index("ix_fandom_sources_fandom_id", table_name="fandom_sources")
    op.drop_table("fandom_sources")
    op.drop_index("ix_fandoms_status", table_name="fandoms")
    op.drop_index("ix_fandoms_name", table_name="fandoms")
    op.drop_table("fandoms")
