"""Repositorio del manuscrito: libros, capítulos, escenas y versiones (Fase 6).

Todas las entidades viven en el nodo de la Historia y toda consulta filtra
siempre por ``story_id`` (``modelo-datos.md`` §4.1): un manuscrito nunca se
mezcla entre Historias.
"""

from __future__ import annotations

import uuid

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.nodes.models import Book, Chapter, Scene, TextVersion

# --- Libros ------------------------------------------------------------------


async def add_book(session: AsyncSession, book: Book) -> Book:
    session.add(book)
    await session.flush()
    return book


async def get_book(session: AsyncSession, story_id: uuid.UUID, book_id: uuid.UUID) -> Book | None:
    result = await session.execute(
        select(Book).where(Book.id == book_id, Book.story_id == story_id)
    )
    return result.scalar_one_or_none()


async def list_books(
    session: AsyncSession, story_id: uuid.UUID, *, status: str | None = None
) -> list[Book]:
    statement = select(Book).where(Book.story_id == story_id)
    if status is not None:
        statement = statement.where(Book.status == status)
    statement = statement.order_by(Book.position.asc(), Book.created_at.asc())
    result = await session.execute(statement)
    return list(result.scalars().all())


# --- Capítulos -----------------------------------------------------------------


async def add_chapter(session: AsyncSession, chapter: Chapter) -> Chapter:
    session.add(chapter)
    await session.flush()
    return chapter


async def get_chapter(
    session: AsyncSession, story_id: uuid.UUID, chapter_id: uuid.UUID
) -> Chapter | None:
    result = await session.execute(
        select(Chapter).where(Chapter.id == chapter_id, Chapter.story_id == story_id)
    )
    return result.scalar_one_or_none()


async def list_chapters(
    session: AsyncSession,
    story_id: uuid.UUID,
    *,
    book_id: uuid.UUID | None = None,
    status: str | None = None,
) -> list[Chapter]:
    statement = select(Chapter).where(Chapter.story_id == story_id)
    if book_id is not None:
        statement = statement.where(Chapter.book_id == book_id)
    if status is not None:
        statement = statement.where(Chapter.status == status)
    statement = statement.order_by(Chapter.position.asc(), Chapter.created_at.asc())
    result = await session.execute(statement)
    return list(result.scalars().all())


# --- Escenas -------------------------------------------------------------------


async def add_scene(session: AsyncSession, scene: Scene) -> Scene:
    session.add(scene)
    await session.flush()
    return scene


async def get_scene(
    session: AsyncSession, story_id: uuid.UUID, scene_id: uuid.UUID
) -> Scene | None:
    result = await session.execute(
        select(Scene).where(Scene.id == scene_id, Scene.story_id == story_id)
    )
    return result.scalar_one_or_none()


async def list_scenes(
    session: AsyncSession,
    story_id: uuid.UUID,
    *,
    chapter_id: uuid.UUID | None = None,
    status: str | None = None,
) -> list[Scene]:
    statement = select(Scene).where(Scene.story_id == story_id)
    if chapter_id is not None:
        statement = statement.where(Scene.chapter_id == chapter_id)
    if status is not None:
        statement = statement.where(Scene.status == status)
    statement = statement.order_by(Scene.position.asc(), Scene.created_at.asc())
    result = await session.execute(statement)
    return list(result.scalars().all())


async def search_scenes(
    session: AsyncSession, story_id: uuid.UUID, *, query: str, limit: int = 50
) -> list[Scene]:
    """Búsqueda dentro del manuscrito (RF-06.2: "Búsqueda dentro del
    manuscrito"), por título o contenido de escena. Sustitución de subcadena
    (``ILIKE``), no semántica — suficiente para localizar un fragmento dentro
    de una Historia; nunca cruza Historias porque filtra por ``story_id``."""
    pattern = f"%{query}%"
    statement = (
        select(Scene)
        .where(
            Scene.story_id == story_id,
            Scene.status == "active",
            or_(Scene.title.ilike(pattern), Scene.content.ilike(pattern)),
        )
        .order_by(Scene.position.asc(), Scene.created_at.asc())
        .limit(limit)
    )
    result = await session.execute(statement)
    return list(result.scalars().all())


# --- Versiones -----------------------------------------------------------------


async def add_text_version(session: AsyncSession, version: TextVersion) -> TextVersion:
    session.add(version)
    await session.flush()
    return version


async def get_text_version(
    session: AsyncSession, story_id: uuid.UUID, version_id: uuid.UUID
) -> TextVersion | None:
    result = await session.execute(
        select(TextVersion).where(
            TextVersion.id == version_id, TextVersion.story_id == story_id
        )
    )
    return result.scalar_one_or_none()


async def get_latest_text_version(
    session: AsyncSession, scene_id: uuid.UUID
) -> TextVersion | None:
    result = await session.execute(
        select(TextVersion)
        .where(TextVersion.scene_id == scene_id)
        .order_by(TextVersion.created_at.desc())
        .limit(1)
    )
    return result.scalar_one_or_none()


async def list_text_versions(session: AsyncSession, scene_id: uuid.UUID) -> list[TextVersion]:
    result = await session.execute(
        select(TextVersion)
        .where(TextVersion.scene_id == scene_id)
        .order_by(TextVersion.created_at.desc())
    )
    return list(result.scalars().all())


__all__ = [
    "add_book",
    "add_chapter",
    "add_scene",
    "add_text_version",
    "get_book",
    "get_chapter",
    "get_latest_text_version",
    "get_scene",
    "get_text_version",
    "list_books",
    "list_chapters",
    "list_scenes",
    "list_text_versions",
    "search_scenes",
]
