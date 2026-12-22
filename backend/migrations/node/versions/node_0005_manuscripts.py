"""Editor narrativo: libros, capítulos, escenas y versiones (Fase 6).

Añade ``books`` (opcional), ``chapters``, ``scenes`` y ``text_versions``. Todo
cuelga de ``story_id`` (aislamiento entre Historias, igual que el resto del
esquema de nodo). ``scenes.version`` habilita el control de concurrencia
optimista del autoguardado (ADR-0017).

Revision ID: node_0005
Revises: node_0004
Create Date: 2026-12-10

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "node_0005"
down_revision: str | None = "node_0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_NOW = sa.text("now()")


def upgrade() -> None:
    op.create_table(
        "books",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "story_id", sa.Uuid(), sa.ForeignKey("stories.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.Text(), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_books_story_id", "books", ["story_id"])
    op.create_index("ix_books_status", "books", ["status"])

    op.create_table(
        "chapters",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "story_id", sa.Uuid(), sa.ForeignKey("stories.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "book_id", sa.Uuid(), sa.ForeignKey("books.id", ondelete="SET NULL"), nullable=True
        ),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.Text(), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_chapters_story_id", "chapters", ["story_id"])
    op.create_index("ix_chapters_book_id", "chapters", ["book_id"])
    op.create_index("ix_chapters_status", "chapters", ["status"])

    op.create_table(
        "scenes",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "story_id", sa.Uuid(), sa.ForeignKey("stories.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "chapter_id",
            sa.Uuid(),
            sa.ForeignKey("chapters.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False, server_default=""),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("word_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("source_conversation_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.Text(), nullable=False, server_default="active"),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_scenes_story_id", "scenes", ["story_id"])
    op.create_index("ix_scenes_chapter_id_position", "scenes", ["chapter_id", "position"])
    op.create_index("ix_scenes_status", "scenes", ["status"])

    op.create_table(
        "text_versions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "story_id", sa.Uuid(), sa.ForeignKey("stories.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "scene_id", sa.Uuid(), sa.ForeignKey("scenes.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("content", sa.Text(), nullable=False, server_default=""),
        sa.Column("checksum", sa.Text(), nullable=False),
        sa.Column("version_type", sa.Text(), nullable=False, server_default="auto"),
        sa.Column("label", sa.Text(), nullable=True),
        sa.Column("parent_version_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
    )
    op.create_index(
        "ix_text_versions_scene_id_created_at", "text_versions", ["scene_id", "created_at"]
    )


def downgrade() -> None:
    op.drop_index("ix_text_versions_scene_id_created_at", table_name="text_versions")
    op.drop_table("text_versions")
    op.drop_index("ix_scenes_status", table_name="scenes")
    op.drop_index("ix_scenes_chapter_id_position", table_name="scenes")
    op.drop_index("ix_scenes_story_id", table_name="scenes")
    op.drop_table("scenes")
    op.drop_index("ix_chapters_status", table_name="chapters")
    op.drop_index("ix_chapters_book_id", table_name="chapters")
    op.drop_index("ix_chapters_story_id", table_name="chapters")
    op.drop_table("chapters")
    op.drop_index("ix_books_status", table_name="books")
    op.drop_index("ix_books_story_id", table_name="books")
    op.drop_table("books")
