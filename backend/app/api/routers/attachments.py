"""Endpoints de archivos y referencias (Fase 9, sección 6.9).

Un adjunto cuelga siempre de `/stories/{story_id}` o de
`/fandoms/{fandom_id}`, nunca de una ruta global sin alcance explícito
(``modelo-datos.md`` §4.1, y la regla de "evitar consultas indiscriminadas a
todos los nodos cuando no sean necesarias", sección 5.3.11).
"""

from __future__ import annotations

import contextlib
import uuid
from collections.abc import AsyncIterator

from fastapi import APIRouter, File, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import AccountGuard, ConfirmationDep, ControlSessionDep
from app.api.schemas.attachments import (
    AttachmentChunkRead,
    AttachmentRead,
    AttachmentsAiConsentRead,
    AttachmentsAiConsentUpdate,
    AttachmentSearchHit,
)
from app.api.schemas.common import Page
from app.api.services import attachments_service, fandom_service
from app.core.exceptions import NotFoundError
from app.database import router as storage_router
from app.database.nodes.models import Attachment, StorySettings
from app.database.repositories import attachments as attachments_repo
from app.database.repositories import stories as stories_repo
from app.shared.utils import utc_now

router = APIRouter(
    prefix="/stories/{story_id}/attachments", tags=["adjuntos"], dependencies=[AccountGuard]
)
fandom_router = APIRouter(
    prefix="/fandoms/{fandom_id}/attachments", tags=["adjuntos"], dependencies=[AccountGuard]
)


@contextlib.asynccontextmanager
async def _story_node_session(
    session: AsyncSession, story_id: uuid.UUID
) -> AsyncIterator[AsyncSession]:
    _node, connection = await storage_router.resolve_story_connection(session, story_id)
    async with storage_router.open_node_session(connection) as node_session:
        yield node_session


@contextlib.asynccontextmanager
async def _reference_node_session(
    control_session: AsyncSession,
) -> AsyncIterator[AsyncSession]:
    node_id = await fandom_service.ensure_reference_node_id(control_session)
    _node, connection = await storage_router.resolve_node_connection_by_id(control_session, node_id)
    async with storage_router.open_node_session(connection) as node_session:
        yield node_session


async def _ensure_story_exists(session: AsyncSession, story_id: uuid.UUID) -> None:
    story = await stories_repo.get_story(session, story_id)
    if story is None:
        raise NotFoundError("La Historia indicada no existe", details={"story_id": str(story_id)})


def _attachment_read(attachment: Attachment) -> AttachmentRead:
    return AttachmentRead.model_validate(attachment)


async def _get_scoped_attachment(
    node_session: AsyncSession,
    attachment_id: uuid.UUID,
    *,
    story_id: uuid.UUID | None = None,
    fandom_id: uuid.UUID | None = None,
) -> Attachment:
    attachment = await attachments_repo.get_attachment(
        node_session, attachment_id, story_id=story_id, fandom_id=fandom_id
    )
    if attachment is None:
        raise NotFoundError(
            "El adjunto indicado no existe en este alcance",
            details={"attachment_id": str(attachment_id)},
        )
    return attachment


async def _read_upload(upload_file: UploadFile) -> attachments_service.AttachmentUpload:
    data = await upload_file.read()
    return attachments_service.AttachmentUpload(
        filename=upload_file.filename or "adjunto",
        data=data,
        declared_mime_type=upload_file.content_type,
    )


# ---------------------------------------------------------------------------
# Adjuntos de una Historia
# ---------------------------------------------------------------------------


@router.post(
    "",
    response_model=AttachmentRead,
    status_code=201,
    summary="Sube un adjunto a una Historia (o a una de sus conversaciones)",
)
async def upload_story_attachment_endpoint(
    story_id: uuid.UUID,
    session: ControlSessionDep,
    file: UploadFile = File(...),
    conversation_id: uuid.UUID | None = Query(default=None),
) -> AttachmentRead:
    async with _story_node_session(session, story_id) as node_session:
        await _ensure_story_exists(node_session, story_id)
        upload = await _read_upload(file)
        attachment = await attachments_service.upload_attachment(
            node_session,
            story_id=story_id,
            fandom_id=None,
            conversation_id=conversation_id,
            upload=upload,
        )
    return _attachment_read(attachment)


@router.get("", response_model=Page[AttachmentRead], summary="Lista los adjuntos de una Historia")
async def list_story_attachments_endpoint(
    story_id: uuid.UUID,
    session: ControlSessionDep,
    conversation_id: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> Page[AttachmentRead]:
    async with _story_node_session(session, story_id) as node_session:
        attachments, total = await attachments_repo.list_attachments(
            node_session,
            story_id=story_id,
            conversation_id=conversation_id,
            limit=limit,
            offset=offset,
        )
    return Page[AttachmentRead](
        items=[_attachment_read(attachment) for attachment in attachments],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/search",
    response_model=list[AttachmentSearchHit],
    summary="Busca texto completo en los adjuntos procesados de una Historia",
)
async def search_story_attachments_endpoint(
    story_id: uuid.UUID,
    session: ControlSessionDep,
    q: str = Query(min_length=1),
    conversation_id: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=10, ge=1, le=50),
) -> list[AttachmentSearchHit]:
    async with _story_node_session(session, story_id) as node_session:
        hits = await attachments_repo.search_chunks(
            node_session,
            query=q,
            story_id=story_id,
            conversation_id=conversation_id,
            limit=limit,
        )
        return [
            AttachmentSearchHit(
                attachment=_attachment_read(attachment),
                chunk=AttachmentChunkRead.model_validate(chunk),
            )
            for chunk, attachment in hits
        ]


@router.get(
    "/ai-consent",
    response_model=AttachmentsAiConsentRead,
    summary="Consulta si la Historia autoriza enviar fragmentos de adjuntos a la IA",
)
async def get_attachments_ai_consent_endpoint(
    story_id: uuid.UUID, session: ControlSessionDep
) -> AttachmentsAiConsentRead:
    """Sección 9.2: sin esta autorización, el Context Builder nunca envía adjuntos.

    Registrado antes de ``/{attachment_id}`` a propósito: de lo contrario
    FastAPI intentaría interpretar ``ai-consent`` como un ``attachment_id``
    (UUID) y devolvería 422 en vez de resolver esta ruta.
    """
    async with _story_node_session(session, story_id) as node_session:
        await _ensure_story_exists(node_session, story_id)
        settings = await stories_repo.get_story_settings(node_session, story_id)
        consent = (
            bool((settings.ai_config or {}).get("attachments_ai_consent"))
            if settings is not None
            else False
        )
    return AttachmentsAiConsentRead(story_id=story_id, attachments_ai_consent=consent)


@router.put(
    "/ai-consent",
    response_model=AttachmentsAiConsentRead,
    summary="Autoriza o revoca el envío de fragmentos de adjuntos a la IA",
)
async def update_attachments_ai_consent_endpoint(
    story_id: uuid.UUID, payload: AttachmentsAiConsentUpdate, session: ControlSessionDep
) -> AttachmentsAiConsentRead:
    """Actualiza únicamente la clave ``attachments_ai_consent`` de ``ai_config``.

    Conserva el resto de ``ai_config`` tal cual (fusiona en vez de
    sobrescribir), a diferencia de ``PATCH /stories/{id}/settings``, que
    reemplaza el diccionario entero: este endpoint es el único lugar pensado
    para tocar esta clave, así que no debe arriesgarse a pisar otra
    configuración de IA ya guardada.
    """
    async with _story_node_session(session, story_id) as node_session:
        await _ensure_story_exists(node_session, story_id)
        settings = await stories_repo.get_story_settings(node_session, story_id)
        if settings is None:
            settings = StorySettings(story_id=story_id)
            await stories_repo.add_story_settings(node_session, settings)
        ai_config = dict(settings.ai_config or {})
        ai_config["attachments_ai_consent"] = payload.attachments_ai_consent
        settings.ai_config = ai_config
        settings.updated_at = utc_now()
        await node_session.commit()
        await node_session.refresh(settings)
    return AttachmentsAiConsentRead(
        story_id=story_id, attachments_ai_consent=payload.attachments_ai_consent
    )


@router.get(
    "/{attachment_id}",
    response_model=AttachmentRead,
    summary="Consulta la metadata de un adjunto de una Historia",
)
async def get_story_attachment_endpoint(
    story_id: uuid.UUID, attachment_id: uuid.UUID, session: ControlSessionDep
) -> AttachmentRead:
    async with _story_node_session(session, story_id) as node_session:
        attachment = await _get_scoped_attachment(node_session, attachment_id, story_id=story_id)
    return _attachment_read(attachment)


@router.get(
    "/{attachment_id}/chunks",
    response_model=list[AttachmentChunkRead],
    summary="Consulta los fragmentos indexados de un adjunto de una Historia",
)
async def list_story_attachment_chunks_endpoint(
    story_id: uuid.UUID, attachment_id: uuid.UUID, session: ControlSessionDep
) -> list[AttachmentChunkRead]:
    async with _story_node_session(session, story_id) as node_session:
        await _get_scoped_attachment(node_session, attachment_id, story_id=story_id)
        chunks = await attachments_repo.list_chunks(node_session, attachment_id)
    return [AttachmentChunkRead.model_validate(chunk) for chunk in chunks]


@router.get(
    "/{attachment_id}/download",
    summary="Descarga el contenido original de un adjunto de una Historia",
)
async def download_story_attachment_endpoint(
    story_id: uuid.UUID, attachment_id: uuid.UUID, session: ControlSessionDep
) -> Response:
    async with _story_node_session(session, story_id) as node_session:
        attachment = await _get_scoped_attachment(node_session, attachment_id, story_id=story_id)
        data = await attachments_service.download_attachment(attachment)
    return Response(
        content=data,
        media_type=attachment.declared_mime_type or "application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{attachment.filename}"'},
    )


@router.put(
    "/{attachment_id}/replace",
    response_model=AttachmentRead,
    summary="Reemplaza el contenido de un adjunto de una Historia",
)
async def replace_story_attachment_endpoint(
    story_id: uuid.UUID,
    attachment_id: uuid.UUID,
    session: ControlSessionDep,
    file: UploadFile = File(...),
) -> AttachmentRead:
    async with _story_node_session(session, story_id) as node_session:
        attachment = await _get_scoped_attachment(node_session, attachment_id, story_id=story_id)
        upload = await _read_upload(file)
        attachment = await attachments_service.replace_attachment(
            node_session, attachment, upload=upload
        )
    return _attachment_read(attachment)


@router.delete(
    "/{attachment_id}", status_code=204, summary="Elimina un adjunto de una Historia"
)
async def delete_story_attachment_endpoint(
    story_id: uuid.UUID, attachment_id: uuid.UUID, session: ControlSessionDep, _: ConfirmationDep
) -> Response:
    async with _story_node_session(session, story_id) as node_session:
        attachment = await _get_scoped_attachment(node_session, attachment_id, story_id=story_id)
        await attachments_service.delete_attachment_with_blob(node_session, attachment)
    return Response(status_code=204)


# ---------------------------------------------------------------------------
# Adjuntos de un fandom
# ---------------------------------------------------------------------------


@fandom_router.post(
    "", response_model=AttachmentRead, status_code=201, summary="Sube un adjunto a un fandom"
)
async def upload_fandom_attachment_endpoint(
    fandom_id: uuid.UUID, session: ControlSessionDep, file: UploadFile = File(...)
) -> AttachmentRead:
    async with _reference_node_session(session) as node_session:
        upload = await _read_upload(file)
        attachment = await attachments_service.upload_attachment(
            node_session,
            story_id=None,
            fandom_id=fandom_id,
            conversation_id=None,
            upload=upload,
        )
    return _attachment_read(attachment)


@fandom_router.get(
    "", response_model=Page[AttachmentRead], summary="Lista los adjuntos de un fandom"
)
async def list_fandom_attachments_endpoint(
    fandom_id: uuid.UUID,
    session: ControlSessionDep,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> Page[AttachmentRead]:
    async with _reference_node_session(session) as node_session:
        attachments, total = await attachments_repo.list_attachments(
            node_session, fandom_id=fandom_id, limit=limit, offset=offset
        )
    return Page[AttachmentRead](
        items=[_attachment_read(attachment) for attachment in attachments],
        total=total,
        limit=limit,
        offset=offset,
    )


@fandom_router.get(
    "/search",
    response_model=list[AttachmentSearchHit],
    summary="Busca texto completo en los adjuntos procesados de un fandom",
)
async def search_fandom_attachments_endpoint(
    fandom_id: uuid.UUID,
    session: ControlSessionDep,
    q: str = Query(min_length=1),
    limit: int = Query(default=10, ge=1, le=50),
) -> list[AttachmentSearchHit]:
    async with _reference_node_session(session) as node_session:
        hits = await attachments_repo.search_chunks(
            node_session, query=q, fandom_id=fandom_id, limit=limit
        )
        return [
            AttachmentSearchHit(
                attachment=_attachment_read(attachment),
                chunk=AttachmentChunkRead.model_validate(chunk),
            )
            for chunk, attachment in hits
        ]


@fandom_router.get(
    "/{attachment_id}", response_model=AttachmentRead, summary="Consulta un adjunto de un fandom"
)
async def get_fandom_attachment_endpoint(
    fandom_id: uuid.UUID, attachment_id: uuid.UUID, session: ControlSessionDep
) -> AttachmentRead:
    async with _reference_node_session(session) as node_session:
        attachment = await _get_scoped_attachment(node_session, attachment_id, fandom_id=fandom_id)
    return _attachment_read(attachment)


@fandom_router.get(
    "/{attachment_id}/chunks",
    response_model=list[AttachmentChunkRead],
    summary="Consulta los fragmentos indexados de un adjunto de un fandom",
)
async def list_fandom_attachment_chunks_endpoint(
    fandom_id: uuid.UUID, attachment_id: uuid.UUID, session: ControlSessionDep
) -> list[AttachmentChunkRead]:
    async with _reference_node_session(session) as node_session:
        await _get_scoped_attachment(node_session, attachment_id, fandom_id=fandom_id)
        chunks = await attachments_repo.list_chunks(node_session, attachment_id)
    return [AttachmentChunkRead.model_validate(chunk) for chunk in chunks]


@fandom_router.get(
    "/{attachment_id}/download", summary="Descarga el contenido original de un adjunto de un fandom"
)
async def download_fandom_attachment_endpoint(
    fandom_id: uuid.UUID, attachment_id: uuid.UUID, session: ControlSessionDep
) -> Response:
    async with _reference_node_session(session) as node_session:
        attachment = await _get_scoped_attachment(node_session, attachment_id, fandom_id=fandom_id)
        data = await attachments_service.download_attachment(attachment)
    return Response(
        content=data,
        media_type=attachment.declared_mime_type or "application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{attachment.filename}"'},
    )


@fandom_router.put(
    "/{attachment_id}/replace",
    response_model=AttachmentRead,
    summary="Reemplaza el contenido de un adjunto de un fandom",
)
async def replace_fandom_attachment_endpoint(
    fandom_id: uuid.UUID,
    attachment_id: uuid.UUID,
    session: ControlSessionDep,
    file: UploadFile = File(...),
) -> AttachmentRead:
    async with _reference_node_session(session) as node_session:
        attachment = await _get_scoped_attachment(node_session, attachment_id, fandom_id=fandom_id)
        upload = await _read_upload(file)
        attachment = await attachments_service.replace_attachment(
            node_session, attachment, upload=upload
        )
    return _attachment_read(attachment)


@fandom_router.delete(
    "/{attachment_id}", status_code=204, summary="Elimina un adjunto de un fandom"
)
async def delete_fandom_attachment_endpoint(
    fandom_id: uuid.UUID, attachment_id: uuid.UUID, session: ControlSessionDep, _: ConfirmationDep
) -> Response:
    async with _reference_node_session(session) as node_session:
        attachment = await _get_scoped_attachment(node_session, attachment_id, fandom_id=fandom_id)
        await attachments_service.delete_attachment_with_blob(node_session, attachment)
    return Response(status_code=204)


__all__ = ["fandom_router", "router"]
