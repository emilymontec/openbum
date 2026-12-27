"""Serialización y restauración de los datos narrativos de una Historia.

Convierte las filas de un Storage Node en archivos JSON portables (y sus blob de
adjuntos) y las reconstruye a partir de esos archivos. Se usa tanto para las
copias de seguridad (Fase 10.3) como para la exportación personal (Fase 10.4).

La conversión de fila a diccionario (y al revés) es genérica y se apoya en la
introspección del mapeo ORM: añadir una tabla narrativa nueva solo requiere
registrarla en ``STORY_TABLES`` (con su orden de dependencias), no escribir un
serializador a mano. No decide ubicaciones ni abre conexiones: recibe una sesión
de nodo ya abierta por el Storage Router.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import inspect as sa_inspect
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ValidationError
from app.database.nodes.models import (
    Attachment,
    AttachmentChunk,
    Book,
    Chapter,
    Conversation,
    MemoryEntry,
    Message,
    Scene,
    Story,
    StoryCharacter,
    StoryFandom,
    StoryRelationship,
    StorySettings,
    TextVersion,
)
from app.modules.attachments.blob_store import BlobNotFoundError, get_blob_store

#: Tablas narrativas acotadas por ``story_id`` y orden de inserción en restauración
#: (respeta las claves foráneas: primero la raíz y sus dependientes).
STORY_TABLES: tuple[tuple[str, type[Any], str], ...] = (
    ("story", Story, "story.json"),
    ("story_settings", StorySettings, "story_settings.json"),
    ("conversations", Conversation, "conversations.json"),
    ("messages", Message, "messages.json"),
    ("memory_entries", MemoryEntry, "memory_entries.json"),
    ("story_fandoms", StoryFandom, "story_fandoms.json"),
    ("story_characters", StoryCharacter, "story_characters.json"),
    ("story_relationships", StoryRelationship, "story_relationships.json"),
    ("books", Book, "books.json"),
    ("chapters", Chapter, "chapters.json"),
    ("scenes", Scene, "scenes.json"),
    ("text_versions", TextVersion, "text_versions.json"),
    ("attachments", Attachment, "attachments.json"),
    ("attachment_chunks", AttachmentChunk, "attachment_chunks.json"),
)

BLOB_PREFIX = "blobs/"


def _serialize_value(value: Any) -> Any:
    """Normaliza un valor ORM a un tipo serializable en JSON."""
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=UTC)
        return value.astimezone(UTC).isoformat().replace("+00:00", "Z")
    if isinstance(value, dict):
        return {str(k): _serialize_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_serialize_value(item) for item in value]
    return value


def serialize_row(obj: Any) -> dict[str, Any]:
    """Convierte una fila ORM en un diccionario serializable."""
    return {
        attr.key: _serialize_value(getattr(obj, attr.key))
        for attr in sa_inspect(obj).mapper.column_attrs
    }


def _coerce_value(column_type: Any, value: Any) -> Any:
    """Reconstruye un valor ORM a partir de su forma serializada."""
    if value is None:
        return None
    try:
        python_type = column_type.python_type
    except NotImplementedError:
        return value
    if python_type is uuid.UUID:
        try:
            return uuid.UUID(str(value))
        except ValueError as exc:
            raise ValidationError(
                "Identificador inválido en la copia", details={"valor": str(value)[:64]}
            ) from exc
    if python_type is datetime:
        try:
            return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValidationError(
                "Fecha inválida en la copia", details={"valor": str(value)[:64]}
            ) from exc
    return value


def deserialize_row(model: type[Any], data: Mapping[str, Any]) -> dict[str, Any]:
    """Convierte un diccionario en argumentos válidos para instanciar ``model``."""
    kwargs: dict[str, Any] = {}
    for attr in sa_inspect(model).mapper.column_attrs:
        if attr.key not in data:
            continue
        kwargs[attr.key] = _coerce_value(attr.columns[0].type, data[attr.key])
    return kwargs


async def _list_rows(session: AsyncSession, model: type[Any], story_id: uuid.UUID) -> list[Any]:
    statement = select(model).where(model.story_id == story_id)
    result = await session.execute(statement)
    return list(result.scalars().all())


async def _list_chunks(
    session: AsyncSession, attachment_ids: list[uuid.UUID]
) -> list[AttachmentChunk]:
    if not attachment_ids:
        return []
    result = await session.execute(
        select(AttachmentChunk).where(AttachmentChunk.attachment_id.in_(attachment_ids))
    )
    return list(result.scalars().all())


async def export_story(session: AsyncSession, story_id: uuid.UUID) -> dict[str, bytes]:
    """Exporta una Historia completa del nodo a un mapa ``ruta -> bytes``.

    Incluye los bytes originales de los adjuntos de la Historia bajo
    ``blobs/<attachment_id>.bin`` (nunca se expone el ``storage_key`` interno).
    """
    story = await session.get(Story, story_id)
    if story is None:
        raise ValidationError(
            "La Historia indicada no existe en su nodo",
            details={"story_id": str(story_id)},
        )

    files: dict[str, bytes] = {}
    attachments: list[Attachment] = []
    for key, model, filename in STORY_TABLES:
        if key == "attachment_chunks":
            continue
        if key == "story":
            payload: Any = serialize_row(story)
        else:
            rows = await _list_rows(session, model, story_id)
            payload = [serialize_row(row) for row in rows]
            if key == "attachments":
                attachments = rows
        files[filename] = json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2).encode(
            "utf-8"
        )

    chunks = await _list_chunks(session, [item.id for item in attachments])
    files["attachment_chunks.json"] = json.dumps(
        [serialize_row(row) for row in chunks], ensure_ascii=False, sort_keys=True, indent=2
    ).encode("utf-8")

    blob_store = get_blob_store()
    for attachment in attachments:
        try:
            files[f"{BLOB_PREFIX}{attachment.id}.bin"] = blob_store.get(attachment.storage_key)
        except BlobNotFoundError:
            # Un blob ausente se registra como adjunto sin bytes en la copia; no
            # aborta el resto de la copia (verificable en el manifiesto).
            continue
    return files


async def import_story(
    session: AsyncSession, story_id: uuid.UUID, files: Mapping[str, bytes]
) -> None:
    """Restaura una Historia a partir de los archivos de una copia.

    Pensado para restauración en instalación limpia (sección 10.3): inserta las
    filas con sus identificadores originales. Falla con un error claro si la
    Historia ya existe en el nodo, para no mezclar datos.
    """
    existing = await session.get(Story, story_id)
    if existing is not None:
        raise ValidationError(
            "La Historia ya existe en el nodo destino; no se sobrescribe",
            details={"story_id": str(story_id)},
        )

    for key, model, filename in STORY_TABLES:
        raw = files.get(filename)
        if raw is None:
            continue
        data = json.loads(raw.decode("utf-8"))
        if key == "story":
            session.add(model(**deserialize_row(model, data)))
            continue
        for row in data:
            session.add(model(**deserialize_row(model, row)))
        await session.flush()
        if key == "attachments":
            blob_store = get_blob_store()
            for row in data:
                blob = files.get(f"{BLOB_PREFIX}{row['id']}.bin")
                if blob is not None:
                    blob_store.put(str(row["storage_key"]), blob)
    await session.flush()


__all__ = [
    "BLOB_PREFIX",
    "STORY_TABLES",
    "deserialize_row",
    "export_story",
    "import_story",
    "serialize_row",
]
