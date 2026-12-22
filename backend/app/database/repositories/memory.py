"""Repositorio del esquema narrativo: memoria (Fase 4).

Las funciones reciben una sesión de nodo ya abierta por el Storage Router y
**siempre** filtran por ``story_id``: es la raíz de aislamiento narrativo
(``modelo-datos.md`` §4). Ninguna consulta puede devolver memoria de otra
Historia, y la memoria de conversación nunca se recupera desde otra
conversación (RF-04.2).
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.nodes.models import MemoryEntry

#: Estados que se consideran información confirmada o suficientemente
#: establecida para recuperarse como contexto compartido (RF-04.5).
CONFIRMED_STATUSES: frozenset[str] = frozenset({"canon_confirmed", "stable"})
#: Estados que pueden citarse en el chat pero deben marcarse como no
#: confirmados (notas temporales, contextuales o hipótesis).
TENTATIVE_STATUSES: frozenset[str] = frozenset({"temporary", "contextual", "hypothesis"})


async def add_entry(session: AsyncSession, entry: MemoryEntry) -> MemoryEntry:
    """Inserta una entrada de memoria en el nodo."""
    session.add(entry)
    await session.flush()
    return entry


async def get_entry(
    session: AsyncSession, story_id: uuid.UUID, entry_id: uuid.UUID
) -> MemoryEntry | None:
    """Entrada de memoria por identificador, acotada a su Historia."""
    result = await session.execute(
        select(MemoryEntry).where(
            MemoryEntry.id == entry_id, MemoryEntry.story_id == story_id
        )
    )
    return result.scalar_one_or_none()


async def list_entries(
    session: AsyncSession,
    story_id: uuid.UUID,
    *,
    scope: str | None = None,
    conversation_id: uuid.UUID | None = None,
    entry_type: str | None = None,
    status: str | None = None,
    statuses: tuple[str, ...] | frozenset[str] | None = None,
    query: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[MemoryEntry], int]:
    """Lista la memoria de una Historia, filtrable por alcance, tipo y estado."""
    statement = select(MemoryEntry).where(MemoryEntry.story_id == story_id)
    if scope is not None:
        statement = statement.where(MemoryEntry.scope == scope)
    if conversation_id is not None:
        statement = statement.where(MemoryEntry.conversation_id == conversation_id)
    if entry_type is not None:
        statement = statement.where(MemoryEntry.entry_type == entry_type)
    if status is not None:
        statement = statement.where(MemoryEntry.status == status)
    if statuses is not None:
        statement = statement.where(MemoryEntry.status.in_(tuple(statuses)))
    if query:
        statement = statement.where(MemoryEntry.content.ilike(f"%{query}%"))

    count_result = await session.execute(
        select(func.count()).select_from(statement.subquery())
    )
    total = int(count_result.scalar_one())

    statement = statement.order_by(MemoryEntry.updated_at.desc())
    result = await session.execute(statement.limit(limit).offset(offset))
    return list(result.scalars().all()), total


async def list_context_entries(
    session: AsyncSession,
    story_id: uuid.UUID,
    *,
    scope: str,
    conversation_id: uuid.UUID | None,
    statuses: frozenset[str],
    limit: int,
) -> list[MemoryEntry]:
    """Entradas candidatas a formar parte del contexto enviado al modelo.

    Prioriza lo más reciente primero; es el Context Builder (``RF-04.5``)
    quien decide cuánto cabe en la ventana del modelo.
    """
    statement = (
        select(MemoryEntry)
        .where(
            MemoryEntry.story_id == story_id,
            MemoryEntry.scope == scope,
            MemoryEntry.status.in_(tuple(statuses)),
        )
        .order_by(MemoryEntry.updated_at.desc())
        .limit(limit)
    )
    if scope == "conversation":
        statement = statement.where(MemoryEntry.conversation_id == conversation_id)
    result = await session.execute(statement)
    return list(result.scalars().all())


async def list_confirmed_subjects(
    session: AsyncSession, story_id: uuid.UUID, *, scope: str, conversation_id: uuid.UUID | None
) -> list[MemoryEntry]:
    """Entradas confirmadas o estables usadas para detectar contradicciones."""
    statement = select(MemoryEntry).where(
        MemoryEntry.story_id == story_id,
        MemoryEntry.scope == scope,
        MemoryEntry.status.in_(tuple(CONFIRMED_STATUSES)),
    )
    if scope == "conversation":
        statement = statement.where(MemoryEntry.conversation_id == conversation_id)
    result = await session.execute(statement)
    return list(result.scalars().all())


async def count_entries(
    session: AsyncSession, story_id: uuid.UUID, *, status: str | None = None
) -> int:
    """Número de entradas de memoria de una Historia, opcionalmente por estado."""
    statement: Any = select(func.count()).select_from(MemoryEntry).where(
        MemoryEntry.story_id == story_id
    )
    if status is not None:
        statement = statement.where(MemoryEntry.status == status)
    result = await session.execute(statement)
    return int(result.scalar_one())


__all__ = [
    "CONFIRMED_STATUSES",
    "TENTATIVE_STATUSES",
    "add_entry",
    "count_entries",
    "get_entry",
    "list_confirmed_subjects",
    "list_context_entries",
    "list_entries",
]
