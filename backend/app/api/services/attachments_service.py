"""Gestión y procesamiento de adjuntos (Fase 9, secciones 6.9 y 9.1/9.2).

Orquesta lo que ``app.modules.attachments`` deja como funciones puras
(detección de formato, extracción de texto, fragmentación) y
``app.database.repositories.attachments`` deja como acceso a datos: validar,
calcular el hash, deduplicar, guardar los bytes en el ``BlobStore``
configurado, procesar el texto y guardar sus fragmentos.
"""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import NotFoundError, ValidationError
from app.database.nodes.models import Attachment, AttachmentChunk
from app.database.repositories import attachments as attachments_repo
from app.modules.attachments import processing
from app.modules.attachments.blob_store import get_blob_store
from app.shared.utils import new_uuid, utc_now

#: Prefijo de la clave de almacenamiento: separa adjuntos de Historia y de
#: fandom aunque compartan el mismo ``BlobStore``, y evita colisiones de
#: nombre entre adjuntos distintos (la clave siempre incluye el id propio).
_STORY_PREFIX = "stories"
_FANDOM_PREFIX = "fandoms"


@dataclass(slots=True)
class AttachmentUpload:
    """Entrada de una subida o un reemplazo de adjunto."""

    filename: str
    data: bytes
    declared_mime_type: str | None = None


def _storage_key(*, scope_prefix: str, scope_id: uuid.UUID, attachment_id: uuid.UUID) -> str:
    return f"{scope_prefix}/{scope_id}/attachments/{attachment_id}"


def _validate_size(data: bytes) -> None:
    settings = get_settings()
    if len(data) > settings.attachments_max_size_bytes:
        max_mb = settings.attachments_max_size_bytes / (1024 * 1024)
        raise ValidationError(
            f"El archivo supera el tamaño máximo permitido ({max_mb:.1f} MB)",
            details={"max_size_bytes": settings.attachments_max_size_bytes},
        )


def _process_content(attachment: Attachment, data: bytes) -> list[AttachmentChunk]:
    """Procesa el contenido (si el formato lo permite) y arma sus fragmentos.

    Función pura: solo actualiza ``attachment.status``/``error_message`` en
    memoria y devuelve los fragmentos a persistir; no toca la base de datos
    ni el ``BlobStore``, para poder probarla sin ninguno de los dos.

    No lanza si falla la extracción: deja el adjunto en ``status="failed"``
    con ``error_message`` (sección 9.2: "informar cuando un formato no pueda
    procesarse"), en vez de interrumpir la subida — el archivo ya se guardó
    y sigue siendo recuperable (descarga, reemplazo) aunque no se haya podido
    indexar su contenido.
    """
    if not processing.is_processable(attachment.format):  # type: ignore[arg-type]
        attachment.status = "processed"
        attachment.error_message = None
        return []
    try:
        extracted = processing.extract_text(data, attachment.format)  # type: ignore[arg-type]
    except Exception as exc:
        attachment.status = "failed"
        attachment.error_message = f"No se pudo extraer el texto: {exc}"
        return []

    attachment.status = "processed"
    attachment.error_message = None
    return [
        AttachmentChunk(
            id=new_uuid(),
            attachment_id=attachment.id,
            chunk_index=index,
            content=fragment.content,
            char_start=fragment.char_start,
            char_end=fragment.char_end,
            page_number=fragment.page_number,
        )
        for index, fragment in enumerate(extracted.fragments)
    ]


async def _finalize_processing(
    session: AsyncSession, attachment: Attachment, data: bytes
) -> None:
    chunks = _process_content(attachment, data)
    await attachments_repo.replace_chunks(session, attachment.id, chunks)


async def upload_attachment(
    session: AsyncSession,
    *,
    story_id: uuid.UUID | None,
    fandom_id: uuid.UUID | None,
    conversation_id: uuid.UUID | None,
    upload: AttachmentUpload,
) -> Attachment:
    """Sube un adjunto nuevo a una Historia o a un fandom (RF-09.1).

    Si ya existe un adjunto con el mismo contenido (mismo hash) en el mismo
    alcance, se devuelve el existente en vez de crear un duplicado (RF-09.1:
    "calcular identificador/hash para detectar duplicados").
    """
    if (story_id is None) == (fandom_id is None):
        raise ValidationError(
            "Un adjunto debe pertenecer exactamente a una Historia o a un fandom"
        )
    _validate_size(upload.data)

    digest = hashlib.sha256(upload.data).hexdigest()
    existing = await attachments_repo.find_by_hash(
        session,
        sha256=digest,
        story_id=story_id,
        fandom_id=fandom_id,
        conversation_id=conversation_id,
    )
    if existing is not None:
        return existing

    try:
        detected_format = processing.sniff_format(upload.data, declared_filename=upload.filename)
    except processing.RejectedAttachmentContentError as exc:
        raise ValidationError(str(exc)) from exc
    except processing.UnsupportedAttachmentFormatError as exc:
        raise ValidationError(str(exc)) from exc

    attachment_id = new_uuid()
    scope_prefix = _STORY_PREFIX if story_id is not None else _FANDOM_PREFIX
    scope_id = story_id if story_id is not None else fandom_id
    assert scope_id is not None
    storage_key = _storage_key(
        scope_prefix=scope_prefix, scope_id=scope_id, attachment_id=attachment_id
    )

    settings = get_settings()
    blob_store = get_blob_store()
    blob_store.put(storage_key, upload.data)

    attachment = Attachment(
        id=attachment_id,
        story_id=story_id,
        fandom_id=fandom_id,
        conversation_id=conversation_id,
        filename=upload.filename,
        declared_mime_type=upload.declared_mime_type,
        format=detected_format,
        size_bytes=len(upload.data),
        sha256=digest,
        storage_backend=settings.attachments_storage_backend,
        storage_key=storage_key,
        status="processing",
        extension_mismatch=not processing.extension_matches_format(
            upload.filename, detected_format
        ),
        version=1,
    )
    await attachments_repo.add_attachment(session, attachment)
    await _finalize_processing(session, attachment, upload.data)
    await session.commit()
    await session.refresh(attachment)
    return attachment


async def replace_attachment(
    session: AsyncSession,
    attachment: Attachment,
    *,
    upload: AttachmentUpload,
) -> Attachment:
    """Reemplaza el contenido de un adjunto existente (RF-09.1: "permitir reemplazar").

    Conserva el ``id`` del adjunto (y por tanto cualquier referencia externa a
    él) y guarda el nuevo contenido antes de eliminar el anterior, para no
    quedarse sin ninguno de los dos si algo falla a mitad de camino.
    """
    _validate_size(upload.data)
    try:
        detected_format = processing.sniff_format(upload.data, declared_filename=upload.filename)
    except (
        processing.RejectedAttachmentContentError,
        processing.UnsupportedAttachmentFormatError,
    ) as exc:
        raise ValidationError(str(exc)) from exc

    old_storage_key = attachment.storage_key
    scope_prefix = _STORY_PREFIX if attachment.story_id is not None else _FANDOM_PREFIX
    scope_id = attachment.story_id if attachment.story_id is not None else attachment.fandom_id
    assert scope_id is not None
    new_version = attachment.version + 1
    new_storage_key = _storage_key(
        scope_prefix=scope_prefix, scope_id=scope_id, attachment_id=attachment.id
    ) + f".v{new_version}"

    blob_store = get_blob_store()
    blob_store.put(new_storage_key, upload.data)

    attachment.filename = upload.filename
    attachment.declared_mime_type = upload.declared_mime_type
    attachment.format = detected_format
    attachment.size_bytes = len(upload.data)
    attachment.sha256 = hashlib.sha256(upload.data).hexdigest()
    attachment.storage_key = new_storage_key
    attachment.version = new_version
    attachment.status = "processing"
    attachment.error_message = None
    attachment.extension_mismatch = not processing.extension_matches_format(
        upload.filename, detected_format
    )
    attachment.updated_at = utc_now()

    await _finalize_processing(session, attachment, upload.data)
    await session.commit()
    await session.refresh(attachment)
    # Solo se borra el contenido anterior tras confirmar que el nuevo quedó
    # guardado y la fila actualizada (nunca al revés: si algo de lo anterior
    # falla, el contenido previo sigue intacto y recuperable).
    blob_store.delete(old_storage_key)
    return attachment


async def delete_attachment_with_blob(session: AsyncSession, attachment: Attachment) -> None:
    """Elimina un adjunto y sus bytes (RF-09.1: "permitir eliminar")."""
    storage_key = attachment.storage_key
    await attachments_repo.delete_attachment(session, attachment)
    await session.commit()
    get_blob_store().delete(storage_key)


async def download_attachment(attachment: Attachment) -> bytes:
    """Bytes originales del adjunto (RF-09.1: "guardar originales")."""
    try:
        return get_blob_store().get(attachment.storage_key)
    except Exception as exc:
        raise NotFoundError(
            "El contenido del adjunto no está disponible en el almacenamiento configurado",
            details={"attachment_id": str(attachment.id)},
        ) from exc


__all__ = [
    "AttachmentUpload",
    "delete_attachment_with_blob",
    "download_attachment",
    "replace_attachment",
    "upload_attachment",
]
