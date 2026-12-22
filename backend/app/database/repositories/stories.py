"""Repositorio del esquema narrativo (lado Storage Node).

Las funciones reciben una sesión de nodo ya abierta por el Storage Router: el
repositorio nunca decide ni abre conexiones. Toda consulta se filtra por
``story_id`` (aislamiento por Historia, ``modelo-datos.md`` §1).
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.nodes.models import Story, StorySettings

_SORT: dict[str, Any] = {
    "created_at": Story.created_at,
    "updated_at": Story.updated_at,
    "title": Story.title,
    "status": Story.status,
}


async def add_story(session: AsyncSession, story: Story) -> Story:
    """Inserta una Historia en el nodo."""
    session.add(story)
    await session.flush()
    return story


async def get_story(session: AsyncSession, story_id: uuid.UUID) -> Story | None:
    """Historia por identificador."""
    return await session.get(Story, story_id)


async def list_stories_by_ids(
    session: AsyncSession, story_ids: Sequence[uuid.UUID]
) -> list[Story]:
    """Historias de un conjunto de identificadores (para hidratar listados)."""
    if not story_ids:
        return []
    result = await session.execute(
        select(Story).where(Story.id.in_(list(story_ids)))
    )
    return list(result.scalars().all())


async def get_story_settings(
    session: AsyncSession, story_id: uuid.UUID
) -> StorySettings | None:
    """Configuración asociada a una Historia."""
    return await session.get(StorySettings, story_id)


async def add_story_settings(
    session: AsyncSession, settings: StorySettings
) -> StorySettings:
    """Crea la configuración de una Historia."""
    session.add(settings)
    await session.flush()
    return settings


async def list_stories(
    session: AsyncSession,
    *,
    status: str | None = None,
    query: str | None = None,
    limit: int = 50,
    offset: int = 0,
    sort: str | None = None,
) -> tuple[list[Story], int]:
    """Lista Historias del nodo con filtros opcionales."""
    statement = select(Story)
    if status is not None:
        statement = statement.where(Story.status == status)
    if query:
        statement = statement.where(Story.title.ilike(f"%{query}%"))

    count_result = await session.execute(select(func.count()).select_from(statement.subquery()))
    total = int(count_result.scalar_one())

    column: Any = Story.created_at
    normalized_sort = sort or ""
    descending = normalized_sort.startswith("-")
    field = normalized_sort[1:] if descending else normalized_sort
    resolved = _SORT.get(field)
    if resolved is not None:
        column = resolved
    statement = statement.order_by(column.desc() if descending else column.asc())

    result = await session.execute(statement.limit(limit).offset(offset))
    return list(result.scalars().all()), total


async def delete_story(session: AsyncSession, story: Story) -> None:
    """Elimina una Historia del nodo."""
    await session.delete(story)


async def count_stories(session: AsyncSession) -> int:
    """Número total de Historias almacenadas en el nodo."""
    result = await session.execute(select(func.count()).select_from(Story))
    return int(result.scalar_one())


__all__ = [
    "add_story",
    "add_story_settings",
    "count_stories",
    "delete_story",
    "get_story",
    "get_story_settings",
    "list_stories",
    "list_stories_by_ids",
]
