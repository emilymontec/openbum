"""Pruebas de la parte pura de ``attachments_service`` (sin base de datos).

``upload_attachment``/``replace_attachment``/``delete_attachment_with_blob``
necesitan una sesión de un Storage Node real (PostgreSQL), así que quedan
fuera de esta suite, igual que el resto de repositorios de nodo en las fases
anteriores: no hay PostgreSQL disponible en este entorno de desarrollo.
"""

from __future__ import annotations

import uuid

from app.api.services.attachments_service import _process_content, _storage_key
from app.database.nodes.models import Attachment


def _make_attachment(fmt: str) -> Attachment:
    return Attachment(
        id=uuid.uuid4(),
        story_id=uuid.uuid4(),
        filename="nota.txt",
        format=fmt,
        size_bytes=10,
        sha256="x" * 64,
        storage_backend="local_fs",
        storage_key="stories/x/attachments/y",
        status="uploaded",
        extension_mismatch=False,
        version=1,
    )


def test_process_content_formato_procesable_devuelve_fragmentos() -> None:
    attachment = _make_attachment("txt")
    chunks = _process_content(attachment, b"Primer parrafo.\n\nSegundo parrafo.")

    assert attachment.status == "processed"
    assert attachment.error_message is None
    assert len(chunks) >= 1
    assert all(chunk.attachment_id == attachment.id for chunk in chunks)


def test_process_content_formato_no_procesable_se_marca_processed_sin_fragmentos() -> None:
    attachment = _make_attachment("image")
    chunks = _process_content(attachment, b"\x89PNG\r\n\x1a\n")

    assert attachment.status == "processed"
    assert chunks == []


def test_process_content_extraccion_fallida_marca_failed_sin_interrumpir() -> None:
    # Un PDF declarado pero con bytes que no son realmente un PDF válido:
    # la extracción falla, pero el adjunto no se pierde ni se lanza excepción.
    attachment = _make_attachment("pdf")
    chunks = _process_content(attachment, b"esto no es un pdf valido")

    assert attachment.status == "failed"
    assert attachment.error_message is not None
    assert chunks == []


def test_storage_key_incluye_alcance_y_id_del_adjunto() -> None:
    scope_id = uuid.uuid4()
    attachment_id = uuid.uuid4()
    key = _storage_key(scope_prefix="stories", scope_id=scope_id, attachment_id=attachment_id)

    assert key == f"stories/{scope_id}/attachments/{attachment_id}"
