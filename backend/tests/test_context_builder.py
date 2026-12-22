"""Pruebas del Context Builder (RF-04.5).

Pruebas unitarias puras: ejercitan ``build_system_prompt`` con objetos en
memoria, sin sesión de base de datos.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from app.api.services.context_builder_service import (
    _detect_cross_contradictions,
    _filter_relevant_relationships,
    _match_characters_by_name,
    build_system_prompt,
)
from app.database.nodes.models import Conversation, MemoryEntry, StoryCharacter, StoryRelationship


def _entry(content: str, *, status: str, scope: str = "story") -> MemoryEntry:
    now = datetime.now(UTC)
    return MemoryEntry(
        id=uuid.uuid4(),
        story_id=uuid.uuid4(),
        conversation_id=None,
        scope=scope,
        entry_type="fact",
        status=status,
        content=content,
        source="user_input",
        author="user",
        approved=status != "pending_approval",
        classification_notes=[],
        related_entry_ids=[],
        history=[],
        created_at=now,
        updated_at=now,
    )


def _conversation(*, summary: str | None = None) -> Conversation:
    now = datetime.now(UTC)
    return Conversation(
        id=uuid.uuid4(),
        story_id=uuid.uuid4(),
        title="Capítulo 3",
        status="active",
        summary=summary,
        summary_version=1 if summary else 0,
        created_at=now,
        updated_at=now,
        last_activity_at=now,
        summarized_through_sequence=0,
    )


def test_memoria_confirmada_se_incluye_sin_etiqueta() -> None:
    entries = [_entry("Lucía es enfermera en Barranquilla.", status="stable")]
    built = build_system_prompt(
        story_settings=None,
        shared_entries=entries,
        conversation_entries=[],
        conversation=_conversation(),
        extra_system_prompt=None,
        context_limit=8000,
        reserved_tokens=500,
    )
    assert "Lucía es enfermera en Barranquilla." in built.system_prompt
    assert "[hipótesis" not in built.system_prompt
    assert any(ref.kind == "memory_entry" for ref in built.references)


def test_hipotesis_se_marca_como_no_confirmada() -> None:
    """La IA no debe ver una hipótesis como un hecho (RF-04.1)."""
    entries = [_entry("Puede que Marco traicione al grupo.", status="hypothesis")]
    built = build_system_prompt(
        story_settings=None,
        shared_entries=entries,
        conversation_entries=[],
        conversation=_conversation(),
        extra_system_prompt=None,
        context_limit=8000,
        reserved_tokens=500,
    )
    assert "[hipótesis, no confirmada] Puede que Marco traicione al grupo." in built.system_prompt


def test_memoria_pendiente_de_aprobacion_nunca_se_envia() -> None:
    """Una propuesta sin aprobar no debe filtrarse al contexto enviado al modelo."""
    entries = [_entry("Propuesta sin revisar.", status="pending_approval")]
    built = build_system_prompt(
        story_settings=None,
        shared_entries=entries,
        conversation_entries=[],
        conversation=_conversation(),
        extra_system_prompt=None,
        context_limit=8000,
        reserved_tokens=500,
    )
    assert "Propuesta sin revisar." not in built.system_prompt


def test_resumen_de_conversacion_se_incluye_y_se_referencia() -> None:
    built = build_system_prompt(
        story_settings=None,
        shared_entries=[],
        conversation_entries=[],
        conversation=_conversation(summary="Lucía y Marco se conocieron en el hospital."),
        extra_system_prompt=None,
        context_limit=8000,
        reserved_tokens=500,
    )
    assert "Lucía y Marco se conocieron en el hospital." in built.system_prompt
    assert any(ref.kind == "conversation_summary" for ref in built.references)


def _character(name: str, *, kind: str = "original", notes: str | None = None) -> StoryCharacter:
    now = datetime.now(UTC)
    return StoryCharacter(
        id=uuid.uuid4(),
        story_id=uuid.uuid4(),
        base_character_id=None,
        name=name,
        kind=kind,
        profile={},
        overrides={},
        notes=notes,
        origin="user_input",
        status="active",
        created_at=now,
        updated_at=now,
    )


def _relationship(
    from_character: StoryCharacter,
    to_character: StoryCharacter,
    *,
    kind: str = "friendship",
    confirmation_state: str = "canon",
    perspective: dict[str, object] | None = None,
    notes: str | None = None,
) -> StoryRelationship:
    now = datetime.now(UTC)
    return StoryRelationship(
        id=uuid.uuid4(),
        story_id=from_character.story_id,
        from_character_id=from_character.id,
        to_character_id=to_character.id,
        kind=kind,
        perspective=perspective or {},
        confirmation_state=confirmation_state,
        notes=notes,
        created_at=now,
        updated_at=now,
    )


def test_match_characters_by_name_distingue_coincidencias_de_palabra_completa() -> None:
    lucia = _character("Lucía")
    marco = _character("Marco")
    anita = _character("Ana")  # no debe confundirse con "Anabel" en el texto.
    matched = _match_characters_by_name(
        [lucia, marco, anita], "Lucía y Marco discuten en el hospital; Anabel no aparece."
    )
    assert matched == [lucia, marco]


def test_match_characters_by_name_respeta_el_limite() -> None:
    characters = [_character(f"Personaje{i}") for i in range(10)]
    content = " ".join(character.name for character in characters)
    matched = _match_characters_by_name(characters, content, limit=3)
    assert len(matched) == 3


def test_filter_relevant_relationships_exige_ambos_extremos_mencionados() -> None:
    lucia = _character("Lucía")
    marco = _character("Marco")
    ajeno = _character("Pedro")
    rel_incluida = _relationship(lucia, marco)
    rel_excluida = _relationship(lucia, ajeno)
    result = _filter_relevant_relationships(
        [rel_incluida, rel_excluida], {lucia.id, marco.id}
    )
    assert result == [rel_incluida]


def test_build_system_prompt_incluye_personajes_y_relaciones_pertinentes() -> None:
    lucia = _character("Lucía", kind="adaptation", notes="Enfermera jefa.")
    marco = _character("Marco", notes="Su mejor amigo.")
    marco.story_id = lucia.story_id
    relationship = _relationship(
        lucia, marco, perspective={"from_to": "lo admira", "to_from": "la protege"}
    )
    built = build_system_prompt(
        story_settings=None,
        shared_entries=[],
        conversation_entries=[],
        conversation=_conversation(),
        extra_system_prompt=None,
        context_limit=8000,
        reserved_tokens=500,
        relevant_characters=[lucia, marco],
        relevant_relationships=[relationship],
    )
    assert "Lucía" in built.system_prompt
    assert "lo admira" in built.system_prompt
    assert any(ref.kind == "story_character" for ref in built.references)
    assert any(ref.kind == "story_relationship" for ref in built.references)


def test_detect_cross_contradictions_marca_pares_divergentes() -> None:
    entry_a = _entry("Lucía vive en Barranquilla y trabaja como enfermera.", status="stable")
    entry_b = _entry(
        "Lucía vive en Bogotá y estudia medicina en la universidad nacional.", status="stable"
    )
    pairs = _detect_cross_contradictions([entry_a, entry_b])
    assert pairs == [(entry_a, entry_b)]


def test_build_system_prompt_senala_contradicciones_entre_entradas() -> None:
    entry_a = _entry("Lucía vive en Barranquilla y trabaja como enfermera.", status="stable")
    entry_b = _entry(
        "Lucía vive en Bogotá y estudia medicina en la universidad nacional.", status="stable"
    )
    built = build_system_prompt(
        story_settings=None,
        shared_entries=[entry_a, entry_b],
        conversation_entries=[],
        conversation=_conversation(),
        extra_system_prompt=None,
        context_limit=8000,
        reserved_tokens=500,
    )
    assert "Posibles contradicciones" in built.system_prompt
    assert any(ref.kind == "memory_contradiction" for ref in built.references)


def test_presupuesto_de_contexto_recorta_memoria_mas_antigua() -> None:
    """Con una ventana de contexto diminuta, no toda la memoria debe entrar."""
    many_entries = [
        _entry(f"Dato narrativo número {i} sobre el AU.", status="stable") for i in range(200)
    ]
    built = build_system_prompt(
        story_settings=None,
        shared_entries=many_entries,
        conversation_entries=[],
        conversation=_conversation(),
        extra_system_prompt=None,
        context_limit=400,
        reserved_tokens=0,
    )
    included = sum(1 for ref in built.references if ref.kind == "memory_entry")
    assert 0 < included < len(many_entries)
