"""Archivos y referencias: adjuntos y fragmentos indexados (Fase 9).

Añade ``attachments`` (metadata; los bytes originales viven fuera de
PostgreSQL, vía ``app.modules.attachments.blob_store``) y
``attachment_chunks`` (fragmentos de texto extraído, indexables para
búsqueda). Un adjunto pertenece exactamente a una Historia o a un fandom
(``ck_attachments_single_scope``), nunca a ambos. El índice GIN funcional
sobre ``to_tsvector('spanish', content)`` respalda la búsqueda de texto
completo de la sección 9.3 (``plainto_tsquery``); la búsqueda semántica o
vectorial queda fuera de esta migración, por ser una mejora opcional y no un
requisito del producto.

Revision ID: node_0006
Revises: node_0005
Create Date: 2026-12-21

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "node_0006"
down_revision: str | None = "node_0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_NOW = sa.text("now()")


def upgrade() -> None:
    op.create_table(
        "attachments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "story_id", sa.Uuid(), sa.ForeignKey("stories.id", ondelete="CASCADE"), nullable=True
        ),
        sa.Column(
            "fandom_id", sa.Uuid(), sa.ForeignKey("fandoms.id", ondelete="CASCADE"), nullable=True
        ),
        sa.Column(
            "conversation_id",
            sa.Uuid(),
            sa.ForeignKey("conversations.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("filename", sa.Text(), nullable=False),
        sa.Column("declared_mime_type", sa.Text(), nullable=True),
        sa.Column("format", sa.Text(), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("sha256", sa.Text(), nullable=False),
        sa.Column("storage_backend", sa.Text(), nullable=False),
        sa.Column("storage_key", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False, server_default="uploaded"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "extension_mismatch", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
        sa.CheckConstraint(
            "(story_id IS NOT NULL) <> (fandom_id IS NOT NULL)",
            name="ck_attachments_single_scope",
        ),
    )
    op.create_index("ix_attachments_story_id", "attachments", ["story_id"])
    op.create_index("ix_attachments_fandom_id", "attachments", ["fandom_id"])
    op.create_index("ix_attachments_conversation_id", "attachments", ["conversation_id"])
    op.create_index("ix_attachments_sha256", "attachments", ["sha256"])
    op.create_index("ix_attachments_status", "attachments", ["status"])

    op.create_table(
        "attachment_chunks",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "attachment_id",
            sa.Uuid(),
            sa.ForeignKey("attachments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("char_start", sa.Integer(), nullable=False),
        sa.Column("char_end", sa.Integer(), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_NOW),
    )
    op.create_index(
        "ix_attachment_chunks_attachment_id", "attachment_chunks", ["attachment_id"]
    )
    op.execute(
        "CREATE INDEX ix_attachment_chunks_content_tsv ON attachment_chunks "
        "USING gin (to_tsvector('spanish', content))"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_attachment_chunks_content_tsv")
    op.drop_index("ix_attachment_chunks_attachment_id", table_name="attachment_chunks")
    op.drop_table("attachment_chunks")
    op.drop_index("ix_attachments_status", table_name="attachments")
    op.drop_index("ix_attachments_sha256", table_name="attachments")
    op.drop_index("ix_attachments_conversation_id", table_name="attachments")
    op.drop_index("ix_attachments_fandom_id", table_name="attachments")
    op.drop_index("ix_attachments_story_id", table_name="attachments")
    op.drop_table("attachments")
