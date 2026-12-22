"""Pruebas de la corrección manual de resúmenes (Fase 4.4, ``roadmap.md`` §4.4).

Son pruebas unitarias puras: ``Conversation`` se instancia directamente (sin
sesión) solo como contenedor de datos para ejercitar ``apply_manual_correction``.
"""

from __future__ import annotations

import uuid

from app.api.services.summary_service import apply_manual_correction, apply_summary
from app.database.nodes.models import Conversation


def _conversation(**overrides: object) -> Conversation:
    defaults: dict[str, object] = {
        "id": uuid.uuid4(),
        "story_id": uuid.uuid4(),
        "title": "Conversación de prueba",
        "purpose": None,
        "status": "active",
        "summary": None,
        "summary_version": 0,
        "summarized_through_sequence": 0,
        "summary_updated_at": None,
    }
    defaults.update(overrides)
    return Conversation(**defaults)  # type: ignore[arg-type]


def test_apply_manual_correction_actualiza_texto_y_version() -> None:
    conversation = _conversation(
        summary="Resumen con un error.", summary_version=2, summarized_through_sequence=10
    )

    apply_manual_correction(conversation, summary="Resumen corregido por el usuario.")

    assert conversation.summary == "Resumen corregido por el usuario."
    assert conversation.summary_version == 3
    assert conversation.summary_updated_at is not None


def test_apply_manual_correction_no_avanza_mensajes_cubiertos() -> None:
    """Corregir el texto no implica haber procesado mensajes nuevos."""
    conversation = _conversation(summarized_through_sequence=42)

    apply_manual_correction(conversation, summary="Texto corregido.")

    assert conversation.summarized_through_sequence == 42


def test_apply_summary_si_avanza_mensajes_cubiertos() -> None:
    """Contraste: la generación automática sí avanza el cursor de mensajes."""
    conversation = _conversation(summarized_through_sequence=5)

    apply_summary(conversation, summary="Nuevo resumen generado.", through_sequence=9)

    assert conversation.summarized_through_sequence == 9
    assert conversation.summary == "Nuevo resumen generado."
