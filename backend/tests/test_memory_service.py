"""Pruebas de la clasificación híbrida de memoria (RF-04.1/04.3).

Son pruebas unitarias puras: no requieren base de datos. ``MemoryEntry`` se
instancia directamente (sin sesión) solo como contenedor de datos para
ejercitar las funciones heurísticas de ``memory_service``.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from app.api.services.memory_service import (
    build_entry_from_content,
    classify_candidate,
    detect_contradictions,
    detect_memory_candidates,
)
from app.database.nodes.models import MemoryEntry


def _confirmed(content: str, *, story_id: uuid.UUID) -> MemoryEntry:
    return MemoryEntry(
        id=uuid.uuid4(),
        story_id=story_id,
        conversation_id=None,
        scope="story",
        entry_type="fact",
        status="stable",
        content=content,
        source="user_input",
        author="user",
        approved=True,
        approved_at=datetime.now(UTC),
        classification_notes=[],
        related_entry_ids=[],
        history=[],
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )


def test_dato_corto_explicito_del_usuario_se_incorpora_directamente() -> None:
    """Sin contradicciones y de bajo riesgo: se aplica automáticamente (RF-04.3)."""
    result = classify_candidate(
        "Lucía vive en Barranquilla.",
        scope="story",
        author="user",
        entry_type="fact",
        requested_status=None,
        existing_confirmed=[],
    )
    assert result.decision == "auto_apply"
    assert result.status == "stable"
    assert result.contradictions == []


def test_nota_de_conversacion_bajo_riesgo_queda_contextual() -> None:
    """A nivel de conversación, el estado por defecto es «contextual», no «stable»."""
    result = classify_candidate(
        "Hoy decidieron posponer la boda.",
        scope="conversation",
        author="user",
        entry_type="event",
        requested_status=None,
        existing_confirmed=[],
    )
    assert result.decision == "auto_apply"
    assert result.status == "contextual"


def test_origen_ia_siempre_requiere_aprobacion() -> None:
    """Una sugerencia de IA nunca se convierte en canon sin aprobación (RF-04.1)."""
    result = classify_candidate(
        "Lucía tiene un hermano menor.",
        scope="story",
        author="ai",
        entry_type="fact",
        requested_status=None,
        existing_confirmed=[],
    )
    assert result.decision == "propose"
    assert result.status == "pending_approval"


def test_tipo_regla_siempre_requiere_aprobacion() -> None:
    """Las reglas narrativas importantes no se aplican automáticamente."""
    result = classify_candidate(
        "En este AU la magia requiere sacrificar un recuerdo.",
        scope="story",
        author="user",
        entry_type="rule",
        requested_status=None,
        existing_confirmed=[],
    )
    assert result.decision == "propose"
    assert result.status == "pending_approval"


def test_contenido_largo_requiere_aprobacion() -> None:
    """Superar el umbral de longitud de bajo riesgo exige revisión."""
    result = classify_candidate(
        "Lucía " * 100,
        scope="story",
        author="user",
        entry_type="fact",
        requested_status=None,
        existing_confirmed=[],
    )
    assert result.decision == "propose"


def test_contradiccion_con_entrada_confirmada_exige_aprobacion() -> None:
    """Mismo sujeto, afirmación distinta: no se sobrescribe en silencio (RF-04.3)."""
    story_id = uuid.uuid4()
    existing = [
        _confirmed("Lucía vive en Barranquilla y trabaja como enfermera.", story_id=story_id)
    ]
    candidates = detect_contradictions(
        "Lucía vive en Bogotá y estudia medicina en la universidad nacional.", existing
    )
    assert len(candidates) == 1
    assert "lucía" in candidates[0].shared_subjects

    result = classify_candidate(
        "Lucía vive en Bogotá y estudia medicina en la universidad nacional.",
        scope="story",
        author="user",
        entry_type="fact",
        requested_status=None,
        existing_confirmed=existing,
    )
    assert result.decision == "propose"
    assert result.status == "pending_approval"
    assert result.contradictions


def test_sin_sujeto_compartido_no_hay_contradiccion() -> None:
    """Dos hechos sobre sujetos distintos no deben marcarse como contradicción."""
    story_id = uuid.uuid4()
    existing = [_confirmed("Marco es el villano principal del AU.", story_id=story_id)]
    candidates = detect_contradictions("Lucía adopta un gato llamado Nimbus.", existing)
    assert candidates == []


def test_estado_solicitado_canon_confirmado_exige_aprobacion() -> None:
    """Pedir directamente «canon_confirmed» no evita el flujo de aprobación."""
    result = classify_candidate(
        "Esto es canon.",
        scope="story",
        author="user",
        entry_type="fact",
        requested_status="canon_confirmed",
        existing_confirmed=[],
    )
    assert result.decision == "propose"
    assert result.status == "pending_approval"


# --- detect_memory_candidates (Fase 4.3: detección proactiva) ---------------


def test_detect_memory_candidates_detecta_frase_declarativa() -> None:
    candidates = detect_memory_candidates("Clara vive en Valdor desde hace tres años.")
    assert candidates == ["Clara vive en Valdor desde hace tres años."]


def test_detect_memory_candidates_ignora_preguntas() -> None:
    assert detect_memory_candidates("¿Dónde vive Clara?") == []


def test_detect_memory_candidates_ignora_frases_sin_sujeto_propio() -> None:
    assert detect_memory_candidates("Hace mucho frío hoy.") == []


def test_detect_memory_candidates_respeta_el_maximo() -> None:
    content = (
        "Clara vive en Valdor. Marco nació en Ostia. Elena tiene un hermano llamado Darío. "
        "Sofía es hija de Marco."
    )
    assert len(detect_memory_candidates(content, max_candidates=2)) == 2


def test_detect_memory_candidates_contenido_vacio() -> None:
    assert detect_memory_candidates("") == []


# --- build_entry_from_content ------------------------------------------------


def test_build_entry_from_content_autor_ia_siempre_propone() -> None:
    story_id = uuid.uuid4()
    entry, classification = build_entry_from_content(
        story_id=story_id,
        conversation_id=uuid.uuid4(),
        scope="conversation",
        content="Clara vive en Valdor.",
        entry_type="fact",
        author="ai",
        source="message:1234",
        requested_status=None,
        existing_confirmed=[],
    )
    assert classification.decision == "propose"
    assert entry.status == "pending_approval"
    assert entry.approved is False
    assert entry.author == "ai"
    assert entry.source == "message:1234"


def test_build_entry_from_content_autor_usuario_bajo_riesgo_se_aplica() -> None:
    story_id = uuid.uuid4()
    entry, classification = build_entry_from_content(
        story_id=story_id,
        conversation_id=None,
        scope="story",
        content="El castillo tiene tres torres.",
        entry_type="fact",
        author="user",
        source="user_input",
        requested_status=None,
        existing_confirmed=[],
    )
    assert classification.decision == "auto_apply"
    assert entry.approved is True
    assert entry.status == "stable"
