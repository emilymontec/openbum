"""Endpoints del editor narrativo: libros, capítulos, escenas y versiones (Fase 6).

Todo opera contra el nodo de la propia Historia (``modelo-datos.md`` §4.1):
nunca existe una ruta de manuscrito que no cuelgue de ``/stories/{story_id}``.
"""

from __future__ import annotations

import contextlib
import uuid
from collections.abc import AsyncIterator

from fastapi import APIRouter, Query
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import AccountGuard, ConfirmationDep, ControlSessionDep
from app.api.schemas.manuscripts import (
    BookRead,
    ChapterRead,
    CompareVersionsResponse,
    CreateBookInput,
    CreateChapterInput,
    CreateSceneInput,
    DiffLineRead,
    RestoreVersionInput,
    SaveSceneContentInput,
    SaveSceneContentResponse,
    SceneRead,
    SceneSearchHit,
    TextVersionDetailRead,
    TextVersionRead,
    UpdateBookInput,
    UpdateChapterInput,
    UpdateSceneMetaInput,
)
from app.api.services import manuscript_service
from app.core.exceptions import NotFoundError, ValidationError, VersionConflictError
from app.database import router as storage_router
from app.database.nodes.models import Book, Chapter, Scene, TextVersion
from app.database.repositories import manuscripts as manuscripts_repo
from app.database.repositories import stories as stories_repo
from app.shared.utils import new_uuid, utc_now

router = APIRouter(
    prefix="/stories/{story_id}/manuscript", tags=["manuscrito"], dependencies=[AccountGuard]
)


@contextlib.asynccontextmanager
async def _story_node_session(
    session: AsyncSession, story_id: uuid.UUID
) -> AsyncIterator[AsyncSession]:
    _node, connection = await storage_router.resolve_story_connection(session, story_id)
    async with storage_router.open_node_session(connection) as node_session:
        yield node_session


async def _ensure_story_exists(session: AsyncSession, story_id: uuid.UUID) -> None:
    """Falla pronto y con un error claro si la Historia no existe."""
    async with _story_node_session(session, story_id) as node_session:
        story = await stories_repo.get_story(node_session, story_id)
    if story is None:
        raise NotFoundError("La Historia indicada no existe", details={"story_id": str(story_id)})


# ---------------------------------------------------------------------------
# Libros
# ---------------------------------------------------------------------------


@router.get(
    "/books",
    response_model=list[BookRead],
    summary="Lista los libros/partes de la Historia",
)
async def list_books_endpoint(
    story_id: uuid.UUID, session: ControlSessionDep, status: str | None = None
) -> list[BookRead]:
    async with _story_node_session(session, story_id) as node_session:
        books = await manuscripts_repo.list_books(node_session, story_id, status=status)
    return [BookRead.model_validate(book) for book in books]


@router.post("/books", response_model=BookRead, summary="Crea un libro/parte")
async def create_book_endpoint(
    story_id: uuid.UUID, payload: CreateBookInput, session: ControlSessionDep
) -> BookRead:
    async with _story_node_session(session, story_id) as node_session:
        book = Book(
            id=new_uuid(), story_id=story_id, title=payload.title, position=payload.position
        )
        await manuscripts_repo.add_book(node_session, book)
        await node_session.commit()
        await node_session.refresh(book)
        return BookRead.model_validate(book)


async def _load_book(node_session: AsyncSession, story_id: uuid.UUID, book_id: uuid.UUID) -> Book:
    book = await manuscripts_repo.get_book(node_session, story_id, book_id)
    if book is None:
        raise NotFoundError("El libro indicado no existe", details={"book_id": str(book_id)})
    return book


@router.patch("/books/{book_id}", response_model=BookRead, summary="Edita un libro/parte")
async def update_book_endpoint(
    story_id: uuid.UUID, book_id: uuid.UUID, payload: UpdateBookInput, session: ControlSessionDep
) -> BookRead:
    async with _story_node_session(session, story_id) as node_session:
        book = await _load_book(node_session, story_id, book_id)
        data = payload.model_dump(exclude_unset=True)
        for field_name, value in data.items():
            setattr(book, field_name, value)
        book.updated_at = utc_now()
        await node_session.commit()
        await node_session.refresh(book)
        return BookRead.model_validate(book)


@router.post("/books/{book_id}/archive", response_model=BookRead, summary="Archiva un libro/parte")
async def archive_book_endpoint(
    story_id: uuid.UUID, book_id: uuid.UUID, session: ControlSessionDep, confirm: ConfirmationDep
) -> BookRead:
    """Archiva (no borra) un libro. Sus capítulos quedan sin agrupar (RF-06.1)."""
    async with _story_node_session(session, story_id) as node_session:
        book = await _load_book(node_session, story_id, book_id)
        book.status = "archived"
        book.archived_at = utc_now()
        await node_session.commit()
        await node_session.refresh(book)
        return BookRead.model_validate(book)


@router.post("/books/{book_id}/restore", response_model=BookRead, summary="Restaura un libro/parte")
async def restore_book_endpoint(
    story_id: uuid.UUID, book_id: uuid.UUID, session: ControlSessionDep
) -> BookRead:
    async with _story_node_session(session, story_id) as node_session:
        book = await _load_book(node_session, story_id, book_id)
        book.status = "active"
        book.archived_at = None
        await node_session.commit()
        await node_session.refresh(book)
        return BookRead.model_validate(book)


# ---------------------------------------------------------------------------
# Capítulos
# ---------------------------------------------------------------------------


@router.get(
    "/chapters",
    response_model=list[ChapterRead],
    summary="Lista los capítulos de la Historia",
)
async def list_chapters_endpoint(
    story_id: uuid.UUID,
    session: ControlSessionDep,
    book_id: uuid.UUID | None = None,
    status: str | None = None,
) -> list[ChapterRead]:
    async with _story_node_session(session, story_id) as node_session:
        chapters = await manuscripts_repo.list_chapters(
            node_session, story_id, book_id=book_id, status=status
        )
    return [ChapterRead.model_validate(chapter) for chapter in chapters]


@router.post("/chapters", response_model=ChapterRead, summary="Crea un capítulo")
async def create_chapter_endpoint(
    story_id: uuid.UUID, payload: CreateChapterInput, session: ControlSessionDep
) -> ChapterRead:
    async with _story_node_session(session, story_id) as node_session:
        if payload.book_id is not None:
            await _load_book(node_session, story_id, payload.book_id)
        chapter = Chapter(
            id=new_uuid(),
            story_id=story_id,
            book_id=payload.book_id,
            title=payload.title,
            position=payload.position,
        )
        await manuscripts_repo.add_chapter(node_session, chapter)
        await node_session.commit()
        await node_session.refresh(chapter)
        return ChapterRead.model_validate(chapter)


async def _load_chapter(
    node_session: AsyncSession, story_id: uuid.UUID, chapter_id: uuid.UUID
) -> Chapter:
    chapter = await manuscripts_repo.get_chapter(node_session, story_id, chapter_id)
    if chapter is None:
        raise NotFoundError(
            "El capítulo indicado no existe", details={"chapter_id": str(chapter_id)}
        )
    return chapter


@router.patch("/chapters/{chapter_id}", response_model=ChapterRead, summary="Edita un capítulo")
async def update_chapter_endpoint(
    story_id: uuid.UUID,
    chapter_id: uuid.UUID,
    payload: UpdateChapterInput,
    session: ControlSessionDep,
) -> ChapterRead:
    async with _story_node_session(session, story_id) as node_session:
        chapter = await _load_chapter(node_session, story_id, chapter_id)
        data = payload.model_dump(exclude_unset=True)
        if "book_id" in data and data["book_id"] is not None:
            await _load_book(node_session, story_id, data["book_id"])
        for field_name, value in data.items():
            setattr(chapter, field_name, value)
        chapter.updated_at = utc_now()
        await node_session.commit()
        await node_session.refresh(chapter)
        return ChapterRead.model_validate(chapter)


@router.post(
    "/chapters/{chapter_id}/archive", response_model=ChapterRead, summary="Archiva un capítulo"
)
async def archive_chapter_endpoint(
    story_id: uuid.UUID,
    chapter_id: uuid.UUID,
    session: ControlSessionDep,
    confirm: ConfirmationDep,
) -> ChapterRead:
    """Archiva (no borra) un capítulo; sus escenas se conservan intactas."""
    async with _story_node_session(session, story_id) as node_session:
        chapter = await _load_chapter(node_session, story_id, chapter_id)
        chapter.status = "archived"
        chapter.archived_at = utc_now()
        await node_session.commit()
        await node_session.refresh(chapter)
        return ChapterRead.model_validate(chapter)


@router.post(
    "/chapters/{chapter_id}/restore", response_model=ChapterRead, summary="Restaura un capítulo"
)
async def restore_chapter_endpoint(
    story_id: uuid.UUID, chapter_id: uuid.UUID, session: ControlSessionDep
) -> ChapterRead:
    async with _story_node_session(session, story_id) as node_session:
        chapter = await _load_chapter(node_session, story_id, chapter_id)
        chapter.status = "active"
        chapter.archived_at = None
        await node_session.commit()
        await node_session.refresh(chapter)
        return ChapterRead.model_validate(chapter)


# ---------------------------------------------------------------------------
# Escenas
# ---------------------------------------------------------------------------


@router.get(
    "/chapters/{chapter_id}/scenes",
    response_model=list[SceneRead],
    summary="Lista las escenas de un capítulo",
)
async def list_scenes_endpoint(
    story_id: uuid.UUID,
    chapter_id: uuid.UUID,
    session: ControlSessionDep,
    status: str | None = None,
) -> list[SceneRead]:
    async with _story_node_session(session, story_id) as node_session:
        await _load_chapter(node_session, story_id, chapter_id)
        scenes = await manuscripts_repo.list_scenes(
            node_session, story_id, chapter_id=chapter_id, status=status
        )
    return [SceneRead.model_validate(scene) for scene in scenes]


@router.post(
    "/chapters/{chapter_id}/scenes", response_model=SceneRead, summary="Crea una escena"
)
async def create_scene_endpoint(
    story_id: uuid.UUID,
    chapter_id: uuid.UUID,
    payload: CreateSceneInput,
    session: ControlSessionDep,
) -> SceneRead:
    async with _story_node_session(session, story_id) as node_session:
        await _load_chapter(node_session, story_id, chapter_id)
        scene = Scene(
            id=new_uuid(),
            story_id=story_id,
            chapter_id=chapter_id,
            title=payload.title,
            content=payload.content,
            position=payload.position,
            word_count=manuscript_service.compute_word_count(payload.content),
            notes=payload.notes,
            source_conversation_id=payload.source_conversation_id,
        )
        await manuscripts_repo.add_scene(node_session, scene)
        await node_session.commit()
        await node_session.refresh(scene)
        if scene.content:
            # La escena nace con contenido (p. ej. insertada desde una
            # conversación, RF-06.2): registra un primer checkpoint para que
            # exista una versión de partida que comparar/restaurar.
            version = TextVersion(
                id=new_uuid(),
                story_id=story_id,
                scene_id=scene.id,
                content=scene.content,
                checksum=manuscript_service.compute_checksum(scene.content),
                version_type="manual",
                label="Versión inicial",
            )
            await manuscripts_repo.add_text_version(node_session, version)
            await node_session.commit()
        return SceneRead.model_validate(scene)


async def _load_scene(
    node_session: AsyncSession, story_id: uuid.UUID, scene_id: uuid.UUID
) -> Scene:
    scene = await manuscripts_repo.get_scene(node_session, story_id, scene_id)
    if scene is None:
        raise NotFoundError("La escena indicada no existe", details={"scene_id": str(scene_id)})
    return scene


@router.get("/scenes/{scene_id}", response_model=SceneRead, summary="Consulta una escena")
async def get_scene_endpoint(
    story_id: uuid.UUID, scene_id: uuid.UUID, session: ControlSessionDep
) -> SceneRead:
    async with _story_node_session(session, story_id) as node_session:
        scene = await _load_scene(node_session, story_id, scene_id)
        return SceneRead.model_validate(scene)


@router.patch(
    "/scenes/{scene_id}",
    response_model=SceneRead,
    summary="Edita los metadatos de una escena (nunca el contenido)",
)
async def update_scene_meta_endpoint(
    story_id: uuid.UUID,
    scene_id: uuid.UUID,
    payload: UpdateSceneMetaInput,
    session: ControlSessionDep,
) -> SceneRead:
    async with _story_node_session(session, story_id) as node_session:
        scene = await _load_scene(node_session, story_id, scene_id)
        data = payload.model_dump(exclude_unset=True)
        for field_name, value in data.items():
            setattr(scene, field_name, value)
        scene.updated_at = utc_now()
        await node_session.commit()
        await node_session.refresh(scene)
        return SceneRead.model_validate(scene)


@router.put(
    "/scenes/{scene_id}/content",
    response_model=SaveSceneContentResponse,
    summary="Guarda el contenido de una escena (autoguardado o manual, ADR-0017)",
)
async def save_scene_content_endpoint(
    story_id: uuid.UUID,
    scene_id: uuid.UUID,
    payload: SaveSceneContentInput,
    session: ControlSessionDep,
) -> SaveSceneContentResponse:
    async with _story_node_session(session, story_id) as node_session:
        scene = await _load_scene(node_session, story_id, scene_id)
        if scene.version != payload.version:
            raise VersionConflictError(
                "La escena fue modificada por otra operación",
                details={"current_version": scene.version, "sent_version": payload.version},
            )

        latest = await manuscripts_repo.get_latest_text_version(node_session, scene_id)
        now = utc_now()
        wants_checkpoint = payload.checkpoint or manuscript_service.should_checkpoint(
            latest_version_created_at=latest.created_at if latest else None,
            latest_version_content=latest.content if latest else None,
            new_content=payload.content,
            now=now,
        )
        # Si el contenido es idéntico al último checkpoint, nunca se duplica
        # aunque el cliente pida un punto de control manual explícito.
        if latest is not None and latest.content == payload.content:
            wants_checkpoint = False

        version_id: uuid.UUID | None = None
        if wants_checkpoint:
            version = TextVersion(
                id=new_uuid(),
                story_id=story_id,
                scene_id=scene_id,
                content=payload.content,
                checksum=manuscript_service.compute_checksum(payload.content),
                version_type="manual" if payload.checkpoint else "auto",
                label=payload.label,
                parent_version_id=latest.id if latest else None,
            )
            await manuscripts_repo.add_text_version(node_session, version)
            version_id = version.id

        scene.content = payload.content
        scene.word_count = manuscript_service.compute_word_count(payload.content)
        scene.version += 1
        scene.updated_at = now
        await node_session.commit()
        await node_session.refresh(scene)
        return SaveSceneContentResponse(
            scene=SceneRead.model_validate(scene),
            checkpoint_created=wants_checkpoint,
            version_id=version_id,
        )


@router.post("/scenes/{scene_id}/archive", response_model=SceneRead, summary="Archiva una escena")
async def archive_scene_endpoint(
    story_id: uuid.UUID,
    scene_id: uuid.UUID,
    session: ControlSessionDep,
    confirm: ConfirmationDep,
) -> SceneRead:
    """Archiva (no borra) una escena; sus versiones se conservan."""
    async with _story_node_session(session, story_id) as node_session:
        scene = await _load_scene(node_session, story_id, scene_id)
        scene.status = "archived"
        scene.archived_at = utc_now()
        await node_session.commit()
        await node_session.refresh(scene)
        return SceneRead.model_validate(scene)


@router.post("/scenes/{scene_id}/restore", response_model=SceneRead, summary="Restaura una escena")
async def restore_scene_endpoint(
    story_id: uuid.UUID, scene_id: uuid.UUID, session: ControlSessionDep
) -> SceneRead:
    async with _story_node_session(session, story_id) as node_session:
        scene = await _load_scene(node_session, story_id, scene_id)
        scene.status = "active"
        scene.archived_at = None
        await node_session.commit()
        await node_session.refresh(scene)
        return SceneRead.model_validate(scene)


# ---------------------------------------------------------------------------
# Búsqueda
# ---------------------------------------------------------------------------


@router.get(
    "/search",
    response_model=list[SceneSearchHit],
    summary="Busca un fragmento de texto dentro del manuscrito de la Historia",
)
async def search_manuscript_endpoint(
    story_id: uuid.UUID, session: ControlSessionDep, q: str
) -> list[SceneSearchHit]:
    if not q.strip():
        raise ValidationError("El término de búsqueda no puede estar vacío")
    async with _story_node_session(session, story_id) as node_session:
        scenes = await manuscripts_repo.search_scenes(node_session, story_id, query=q.strip())
    return [
        SceneSearchHit(
            scene=SceneRead.model_validate(scene),
            excerpt=manuscript_service.build_search_excerpt(scene.content, q.strip()),
        )
        for scene in scenes
    ]


# ---------------------------------------------------------------------------
# Versiones
# ---------------------------------------------------------------------------


@router.get(
    "/scenes/{scene_id}/versions",
    response_model=list[TextVersionRead],
    summary="Lista las versiones guardadas de una escena",
)
async def list_text_versions_endpoint(
    story_id: uuid.UUID, scene_id: uuid.UUID, session: ControlSessionDep
) -> list[TextVersionRead]:
    async with _story_node_session(session, story_id) as node_session:
        await _load_scene(node_session, story_id, scene_id)
        versions = await manuscripts_repo.list_text_versions(node_session, scene_id)
    return [TextVersionRead.model_validate(version) for version in versions]


async def _load_version(
    node_session: AsyncSession, story_id: uuid.UUID, version_id: uuid.UUID
) -> TextVersion:
    version = await manuscripts_repo.get_text_version(node_session, story_id, version_id)
    if version is None:
        raise NotFoundError(
            "La versión indicada no existe", details={"version_id": str(version_id)}
        )
    return version


@router.get(
    "/scenes/{scene_id}/versions/{version_id}",
    response_model=TextVersionDetailRead,
    summary="Consulta una versión guardada (con su contenido)",
)
async def get_text_version_endpoint(
    story_id: uuid.UUID,
    scene_id: uuid.UUID,
    version_id: uuid.UUID,
    session: ControlSessionDep,
) -> TextVersionDetailRead:
    async with _story_node_session(session, story_id) as node_session:
        version = await _load_version(node_session, story_id, version_id)
        if version.scene_id != scene_id:
            raise NotFoundError(
                "La versión no pertenece a esta escena", details={"version_id": str(version_id)}
            )
        return TextVersionDetailRead.model_validate(version)


@router.get(
    "/scenes/{scene_id}/versions-compare",
    response_model=CompareVersionsResponse,
    summary="Compara dos versiones de una escena línea a línea",
)
async def compare_text_versions_endpoint(
    story_id: uuid.UUID,
    scene_id: uuid.UUID,
    from_version_id: uuid.UUID,
    to_version_id: uuid.UUID,
    session: ControlSessionDep,
) -> CompareVersionsResponse:
    async with _story_node_session(session, story_id) as node_session:
        from_version = await _load_version(node_session, story_id, from_version_id)
        to_version = await _load_version(node_session, story_id, to_version_id)
    if from_version.scene_id != scene_id or to_version.scene_id != scene_id:
        raise ValidationError(
            "Ambas versiones deben pertenecer a la escena indicada",
            details={"scene_id": str(scene_id)},
        )
    lines = manuscript_service.diff_versions(from_version.content, to_version.content)
    return CompareVersionsResponse(
        from_version_id=from_version.id,
        to_version_id=to_version.id,
        lines=[DiffLineRead(op=line.op, text=line.text) for line in lines],
    )


@router.post(
    "/scenes/{scene_id}/versions/{version_id}/restore",
    response_model=SaveSceneContentResponse,
    summary="Restaura una versión anterior (añade una versión nueva, nunca borra historial)",
)
async def restore_text_version_endpoint(
    story_id: uuid.UUID,
    scene_id: uuid.UUID,
    version_id: uuid.UUID,
    payload: RestoreVersionInput,
    session: ControlSessionDep,
    confirm: ConfirmationDep,
) -> SaveSceneContentResponse:
    """Restaurar sobrescribe el contenido *vigente* de la escena (por eso exige
    confirmación), pero nunca el historial: la propia restauración queda
    registrada como una versión más, encadenada a la restaurada."""
    async with _story_node_session(session, story_id) as node_session:
        scene = await _load_scene(node_session, story_id, scene_id)
        source_version = await _load_version(node_session, story_id, version_id)
        if source_version.scene_id != scene_id:
            raise NotFoundError(
                "La versión no pertenece a esta escena", details={"version_id": str(version_id)}
            )

        restored_version = TextVersion(
            id=new_uuid(),
            story_id=story_id,
            scene_id=scene_id,
            content=source_version.content,
            checksum=source_version.checksum,
            version_type="restore",
            label=payload.label or f"Restaurado desde {source_version.created_at:%Y-%m-%d %H:%M}",
            parent_version_id=source_version.id,
        )
        await manuscripts_repo.add_text_version(node_session, restored_version)

        scene.content = source_version.content
        scene.word_count = manuscript_service.compute_word_count(source_version.content)
        scene.version += 1
        scene.updated_at = utc_now()
        await node_session.commit()
        await node_session.refresh(scene)
        return SaveSceneContentResponse(
            scene=SceneRead.model_validate(scene),
            checkpoint_created=True,
            version_id=restored_version.id,
        )


# ---------------------------------------------------------------------------
# Exportación personal
# ---------------------------------------------------------------------------


_EXPORT_CONTENT_TYPES: dict[manuscript_service.ExportFormat, str] = {
    "markdown": "text/markdown; charset=utf-8",
    "txt": "text/plain; charset=utf-8",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "pdf": "application/pdf",
    "epub": "application/epub+zip",
}
_EXPORT_EXTENSIONS: dict[manuscript_service.ExportFormat, str] = {
    "markdown": "md",
    "txt": "txt",
    "docx": "docx",
    "pdf": "pdf",
    "epub": "epub",
}


@router.get(
    "/export",
    summary=(
        "Exporta el manuscrito (uso personal), completo o una selección parcial, "
        "en Markdown, TXT, DOCX, PDF o EPUB"
    ),
)
async def export_manuscript_endpoint(
    story_id: uuid.UUID,
    session: ControlSessionDep,
    format: manuscript_service.ExportFormat = "markdown",
    chapter_ids: list[uuid.UUID] | None = Query(None),
    scene_ids: list[uuid.UUID] | None = Query(None),
) -> Response:
    """Si ``chapter_ids``/``scene_ids`` se omiten, exporta la Historia completa
    (comportamiento por defecto, RF-06.11). Si se indican, solo esos capítulos
    o esas escenas concretas forman parte del archivo exportado — nunca ambos
    filtros a la vez tienen sentido combinado con sentido distinto: si se
    pasan los dos, una escena debe superar ambos filtros para incluirse."""
    await _ensure_story_exists(session, story_id)
    chapter_filter = set(chapter_ids) if chapter_ids else None
    scene_filter = set(scene_ids) if scene_ids else None
    async with _story_node_session(session, story_id) as node_session:
        story = await stories_repo.get_story(node_session, story_id)
        assert story is not None  # verificado por _ensure_story_exists
        books = await manuscripts_repo.list_books(node_session, story_id, status="active")
        chapters = await manuscripts_repo.list_chapters(node_session, story_id, status="active")
        if chapter_filter is not None:
            chapters = [chapter for chapter in chapters if chapter.id in chapter_filter]
        chapters_by_book: dict[uuid.UUID | None, list[Chapter]] = {}
        for chapter in chapters:
            chapters_by_book.setdefault(chapter.book_id, []).append(chapter)

        export_books: list[manuscript_service.ExportBook] = []

        async def _export_chapter(chapter: Chapter) -> manuscript_service.ExportChapter | None:
            scenes = await manuscripts_repo.list_scenes(
                node_session, story_id, chapter_id=chapter.id, status="active"
            )
            if scene_filter is not None:
                scenes = [scene for scene in scenes if scene.id in scene_filter]
                if not scenes:
                    return None
            return manuscript_service.ExportChapter(
                title=chapter.title,
                scenes=[
                    manuscript_service.ExportScene(title=scene.title, content=scene.content)
                    for scene in scenes
                ],
            )

        for book in books:
            book_chapters = [
                exported
                for chapter in chapters_by_book.get(book.id, [])
                if (exported := await _export_chapter(chapter)) is not None
            ]
            if book_chapters:
                export_books.append(
                    manuscript_service.ExportBook(title=book.title, chapters=book_chapters)
                )
        # Capítulos sin libro: se exportan como un grupo final sin encabezado de libro.
        unbooked = chapters_by_book.get(None, [])
        if unbooked:
            unbooked_chapters = [
                exported
                for chapter in unbooked
                if (exported := await _export_chapter(chapter)) is not None
            ]
            if unbooked_chapters:
                export_books.append(
                    manuscript_service.ExportBook(title=None, chapters=unbooked_chapters)
                )

    content_bytes: bytes
    if format == "markdown":
        content_bytes = manuscript_service.export_manuscript_markdown(
            story.title, export_books
        ).encode("utf-8")
    elif format == "txt":
        content_bytes = manuscript_service.export_manuscript_txt(
            story.title, export_books
        ).encode("utf-8")
    elif format == "docx":
        content_bytes = manuscript_service.export_manuscript_docx(story.title, export_books)
    elif format == "pdf":
        content_bytes = manuscript_service.export_manuscript_pdf(story.title, export_books)
    else:
        content_bytes = manuscript_service.export_manuscript_epub(story.title, export_books)
    slug = story.title.strip().replace(" ", "-").lower() or "historia"
    filename = f"{slug}.{_EXPORT_EXTENSIONS[format]}"
    return Response(
        content=content_bytes,
        media_type=_EXPORT_CONTENT_TYPES[format],
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


__all__ = ["router"]
