"""Repositorio del esquema narrativo: fandoms, personajes y relaciones (Fase 5).

Las funciones de ``fandoms_*`` y ``fandom_characters_*`` se ejecutan contra el
nodo de referencia (ADR-0011) y **no** filtran por ``story_id``: una ficha
base no pertenece a ninguna Historia. Las funciones de ``story_*`` se ejecutan
contra el nodo de la Historia y sí filtran siempre por ``story_id``
(``modelo-datos.md`` §4.1).
"""

from __future__ import annotations

import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.nodes.models import (
    Fandom,
    FandomCharacter,
    FandomRelationship,
    FandomSource,
    StoryCharacter,
    StoryFandom,
    StoryRelationship,
)

# --- Fandoms (nodo de referencia) -------------------------------------------


async def add_fandom(session: AsyncSession, fandom: Fandom) -> Fandom:
    session.add(fandom)
    await session.flush()
    return fandom


async def get_fandom(session: AsyncSession, fandom_id: uuid.UUID) -> Fandom | None:
    return await session.get(Fandom, fandom_id)


async def list_fandoms(
    session: AsyncSession,
    *,
    status: str | None = None,
    query: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[Fandom], int]:
    statement = select(Fandom)
    if status is not None:
        statement = statement.where(Fandom.status == status)
    if query:
        statement = statement.where(Fandom.name.ilike(f"%{query}%"))
    total = int(
        (await session.execute(select(func.count()).select_from(statement.subquery())))
        .scalar_one()
    )
    statement = statement.order_by(Fandom.name.asc()).limit(limit).offset(offset)
    result = await session.execute(statement)
    return list(result.scalars().all()), total


async def add_fandom_source(session: AsyncSession, source: FandomSource) -> FandomSource:
    session.add(source)
    await session.flush()
    return source


async def list_fandom_sources(session: AsyncSession, fandom_id: uuid.UUID) -> list[FandomSource]:
    result = await session.execute(
        select(FandomSource).where(FandomSource.fandom_id == fandom_id)
    )
    return list(result.scalars().all())


async def add_fandom_character(
    session: AsyncSession, character: FandomCharacter
) -> FandomCharacter:
    session.add(character)
    await session.flush()
    return character


async def get_fandom_character(
    session: AsyncSession, character_id: uuid.UUID
) -> FandomCharacter | None:
    return await session.get(FandomCharacter, character_id)


async def list_fandom_characters(
    session: AsyncSession,
    *,
    fandom_id: uuid.UUID | None = None,
    status: str | None = None,
    query: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[FandomCharacter], int]:
    statement = select(FandomCharacter)
    if fandom_id is not None:
        statement = statement.where(FandomCharacter.fandom_id == fandom_id)
    if status is not None:
        statement = statement.where(FandomCharacter.status == status)
    if query:
        statement = statement.where(
            or_(FandomCharacter.name.ilike(f"%{query}%"), FandomCharacter.notes.ilike(f"%{query}%"))
        )
    total = int(
        (await session.execute(select(func.count()).select_from(statement.subquery())))
        .scalar_one()
    )
    statement = statement.order_by(FandomCharacter.name.asc()).limit(limit).offset(offset)
    result = await session.execute(statement)
    return list(result.scalars().all()), total


async def add_fandom_relationship(
    session: AsyncSession, relationship: FandomRelationship
) -> FandomRelationship:
    session.add(relationship)
    await session.flush()
    return relationship


async def get_fandom_relationship(
    session: AsyncSession, relationship_id: uuid.UUID
) -> FandomRelationship | None:
    return await session.get(FandomRelationship, relationship_id)


async def list_fandom_relationships(
    session: AsyncSession, fandom_id: uuid.UUID
) -> list[FandomRelationship]:
    result = await session.execute(
        select(FandomRelationship).where(FandomRelationship.fandom_id == fandom_id)
    )
    return list(result.scalars().all())


async def reassign_fandom_characters(
    session: AsyncSession, *, from_fandom_id: uuid.UUID, to_fandom_id: uuid.UUID
) -> int:
    """Reasigna todas las fichas base de un fandom a otro (fusión, RF-05.1)."""
    result = await session.execute(
        select(FandomCharacter).where(FandomCharacter.fandom_id == from_fandom_id)
    )
    characters = list(result.scalars().all())
    for character in characters:
        character.fandom_id = to_fandom_id
    return len(characters)


async def reassign_fandom_relationships(
    session: AsyncSession, *, from_fandom_id: uuid.UUID, to_fandom_id: uuid.UUID
) -> int:
    """Reasigna todas las relaciones canónicas de un fandom a otro (fusión)."""
    result = await session.execute(
        select(FandomRelationship).where(FandomRelationship.fandom_id == from_fandom_id)
    )
    relationships = list(result.scalars().all())
    for relationship in relationships:
        relationship.fandom_id = to_fandom_id
    return len(relationships)


async def reassign_fandom_sources(
    session: AsyncSession, *, from_fandom_id: uuid.UUID, to_fandom_id: uuid.UUID
) -> int:
    """Reasigna todas las fuentes de un fandom a otro (fusión)."""
    result = await session.execute(
        select(FandomSource).where(FandomSource.fandom_id == from_fandom_id)
    )
    sources = list(result.scalars().all())
    for source in sources:
        source.fandom_id = to_fandom_id
    return len(sources)


async def list_story_fandoms_by_fandom_id(
    session: AsyncSession, fandom_id: uuid.UUID
) -> list[StoryFandom]:
    """Vínculos a este fandom dentro de **un** nodo de Historia ya abierto.

    Usada para la consulta cruzada entre nodos de RF-05.1 ("mostrar Historias
    asociadas" / comprobar dependencias antes de borrar): se llama una vez
    por cada nodo activo, nunca cruza nodos por sí sola.
    """
    result = await session.execute(
        select(StoryFandom).where(StoryFandom.fandom_id == fandom_id)
    )
    return list(result.scalars().all())


# --- Asociación e historias (nodo de la Historia) ---------------------------


async def add_story_fandom(session: AsyncSession, link: StoryFandom) -> StoryFandom:
    session.add(link)
    await session.flush()
    return link


async def get_story_fandom(
    session: AsyncSession, story_id: uuid.UUID, link_id: uuid.UUID
) -> StoryFandom | None:
    result = await session.execute(
        select(StoryFandom).where(StoryFandom.id == link_id, StoryFandom.story_id == story_id)
    )
    return result.scalar_one_or_none()


async def get_story_fandom_by_fandom_id(
    session: AsyncSession, story_id: uuid.UUID, fandom_id: uuid.UUID
) -> StoryFandom | None:
    result = await session.execute(
        select(StoryFandom).where(
            StoryFandom.story_id == story_id, StoryFandom.fandom_id == fandom_id
        )
    )
    return result.scalar_one_or_none()


async def list_story_fandoms(session: AsyncSession, story_id: uuid.UUID) -> list[StoryFandom]:
    result = await session.execute(select(StoryFandom).where(StoryFandom.story_id == story_id))
    return list(result.scalars().all())


async def delete_story_fandom(session: AsyncSession, link: StoryFandom) -> None:
    await session.delete(link)


async def add_story_character(session: AsyncSession, character: StoryCharacter) -> StoryCharacter:
    session.add(character)
    await session.flush()
    return character


async def get_story_character(
    session: AsyncSession, story_id: uuid.UUID, character_id: uuid.UUID
) -> StoryCharacter | None:
    result = await session.execute(
        select(StoryCharacter).where(
            StoryCharacter.id == character_id, StoryCharacter.story_id == story_id
        )
    )
    return result.scalar_one_or_none()


async def list_story_characters(
    session: AsyncSession,
    story_id: uuid.UUID,
    *,
    kind: str | None = None,
    status: str | None = None,
    query: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[StoryCharacter], int]:
    statement = select(StoryCharacter).where(StoryCharacter.story_id == story_id)
    if kind is not None:
        statement = statement.where(StoryCharacter.kind == kind)
    if status is not None:
        statement = statement.where(StoryCharacter.status == status)
    if query:
        statement = statement.where(StoryCharacter.name.ilike(f"%{query}%"))
    total = int(
        (await session.execute(select(func.count()).select_from(statement.subquery())))
        .scalar_one()
    )
    statement = statement.order_by(StoryCharacter.name.asc()).limit(limit).offset(offset)
    result = await session.execute(statement)
    return list(result.scalars().all()), total


async def add_story_relationship(
    session: AsyncSession, relationship: StoryRelationship
) -> StoryRelationship:
    session.add(relationship)
    await session.flush()
    return relationship


async def get_story_relationship(
    session: AsyncSession, story_id: uuid.UUID, relationship_id: uuid.UUID
) -> StoryRelationship | None:
    result = await session.execute(
        select(StoryRelationship).where(
            StoryRelationship.id == relationship_id, StoryRelationship.story_id == story_id
        )
    )
    return result.scalar_one_or_none()


async def list_story_relationships(
    session: AsyncSession,
    story_id: uuid.UUID,
    *,
    character_id: uuid.UUID | None = None,
) -> list[StoryRelationship]:
    statement = select(StoryRelationship).where(StoryRelationship.story_id == story_id)
    if character_id is not None:
        statement = statement.where(
            or_(
                StoryRelationship.from_character_id == character_id,
                StoryRelationship.to_character_id == character_id,
            )
        )
    result = await session.execute(statement)
    return list(result.scalars().all())


__all__ = [
    "add_fandom",
    "add_fandom_character",
    "add_fandom_relationship",
    "add_fandom_source",
    "add_story_character",
    "add_story_fandom",
    "add_story_relationship",
    "delete_story_fandom",
    "get_fandom",
    "get_fandom_character",
    "get_fandom_relationship",
    "get_story_character",
    "get_story_fandom",
    "get_story_fandom_by_fandom_id",
    "get_story_relationship",
    "list_fandom_characters",
    "list_fandom_relationships",
    "list_fandom_sources",
    "list_fandoms",
    "list_story_characters",
    "list_story_fandoms",
    "list_story_fandoms_by_fandom_id",
    "list_story_relationships",
    "reassign_fandom_characters",
    "reassign_fandom_relationships",
    "reassign_fandom_sources",
]
