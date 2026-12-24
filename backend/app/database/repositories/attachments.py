"""Repositorio de adjuntos y sus fragmentos indexados (Fase 9).

Toda consulta se acota siempre por ``story_id`` o ``fandom_id`` explícito
(``modelo-datos.md`` §4.1): nunca existe aquí una función que liste adjuntos
sin indicar a qué Historia o fandom pertenecen, igual que el resto del
esquema de nodo.
"""

from __future__ import annotations

import uuid

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.nodes.models import Attachment, AttachmentChunk

# --- Adjuntos ----------------------------------------------------------------


async def add_attachment(session: AsyncSession, attachment: Attachment) -> Attachment:
    session.add(attachment)
    await session.flush()
    return attachment


async def get_attachment(
    session: AsyncSession,
    attachment_id: uuid.UUID,
    *,
    story_id: uuid.UUID | None = None,
    fandom_id: uuid.UUID | None = None,
) -> Attachment | None:
    """Adjunto por id, acotado al alcance indicado (Historia o fandom)."""
    statement = select(Attachment).where(Attachment.id == attachment_id)
    if story_id is not None:
        statement = statement.where(Attachment.story_id == story_id)
    if fandom_id is not None:
        statement = statement.where(Attachment.fandom_id == fandom_id)
    result = await session.execute(statement)
    return result.scalar_one_or_none()


async def find_by_hash(
    session: AsyncSession,
    *,
    sha256: str,
    story_id: uuid.UUID | None = None,
    fandom_id: uuid.UUID | None = None,
    conversation_id: uuid.UUID | None = None,
) -> Attachment | None:
    """Adjunto existente con el mismo contenido en el mismo alcance (RF-09.1: deduplicar)."""
    statement = select(Attachment).where(Attachment.sha256 == sha256)
    if story_id is not None:
        statement = statement.where(Attachment.story_id == story_id)
    if fandom_id is not None:
        statement = statement.where(Attachment.fandom_id == fandom_id)
    if conversation_id is not None:
        statement = statement.where(Attachment.conversation_id == conversation_id)
    result = await session.execute(statement.limit(1))
    return result.scalar_one_or_none()


async def list_attachments(
    session: AsyncSession,
    *,
    story_id: uuid.UUID | None = None,
    fandom_id: uuid.UUID | None = None,
    conversation_id: uuid.UUID | None = None,
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[Attachment], int]:
    """Lista adjuntos de una Historia o un fandom, opcionalmente de una conversación."""
    statement = select(Attachment)
    if story_id is not None:
        statement = statement.where(Attachment.story_id == story_id)
    if fandom_id is not None:
        statement = statement.where(Attachment.fandom_id == fandom_id)
    if conversation_id is not None:
        statement = statement.where(Attachment.conversation_id == conversation_id)

    count_result = await session.execute(select(func.count()).select_from(statement.subquery()))
    total = int(count_result.scalar_one())

    statement = statement.order_by(Attachment.created_at.desc()).limit(limit).offset(offset)
    result = await session.execute(statement)
    return list(result.scalars().all()), total


async def delete_attachment(session: AsyncSession, attachment: Attachment) -> None:
    await session.delete(attachment)
    await session.flush()


# --- Fragmentos indexados -----------------------------------------------------


async def replace_chunks(
    session: AsyncSession, attachment_id: uuid.UUID, chunks: list[AttachmentChunk]
) -> None:
    """Sustituye todos los fragmentos de un adjunto (tras procesar o reprocesar)."""
    await session.execute(
        delete(AttachmentChunk).where(AttachmentChunk.attachment_id == attachment_id)
    )
    for chunk in chunks:
        session.add(chunk)
    await session.flush()


async def list_chunks(session: AsyncSession, attachment_id: uuid.UUID) -> list[AttachmentChunk]:
    result = await session.execute(
        select(AttachmentChunk)
        .where(AttachmentChunk.attachment_id == attachment_id)
        .order_by(AttachmentChunk.chunk_index.asc())
    )
    return list(result.scalars().all())


async def search_chunks(
    session: AsyncSession,
    *,
    query: str,
    story_id: uuid.UUID | None = None,
    fandom_id: uuid.UUID | None = None,
    conversation_id: uuid.UUID | None = None,
    limit: int = 10,
) -> list[tuple[AttachmentChunk, Attachment]]:
    """Búsqueda de texto completo (``to_tsvector``/``plainto_tsquery``, español).

    Acotada siempre por ``story_id`` o ``fandom_id`` (nunca una búsqueda
    global entre Historias, RF-09.3) y, opcionalmente, por ``conversation_id``
    para limitarse a lo adjuntado a una conversación concreta.
    """
    tsquery = func.plainto_tsquery("spanish", query)
    content_tsvector = func.to_tsvector("spanish", AttachmentChunk.content)
    statement = (
        select(AttachmentChunk, Attachment)
        .join(Attachment, AttachmentChunk.attachment_id == Attachment.id)
        .where(content_tsvector.op("@@")(tsquery))
        .where(Attachment.status == "processed")
    )
    if story_id is not None:
        statement = statement.where(Attachment.story_id == story_id)
    if fandom_id is not None:
        statement = statement.where(Attachment.fandom_id == fandom_id)
    if conversation_id is not None:
        statement = statement.where(Attachment.conversation_id == conversation_id)
    statement = statement.order_by(
        func.ts_rank(content_tsvector, tsquery).desc()
    ).limit(limit)
    result = await session.execute(statement)
    return [(chunk, attachment) for chunk, attachment in result.all()]


__all__ = [
    "add_attachment",
    "delete_attachment",
    "find_by_hash",
    "get_attachment",
    "list_attachments",
    "list_chunks",
    "replace_chunks",
    "search_chunks",
]
