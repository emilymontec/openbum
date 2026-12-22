"""Pruebas de la detección híbrida y la propuesta de configuración (RF-02.3/02.4).

Son pruebas unitarias puras: no requieren base de datos. Verifican que la
detección recomienda asignar, preguntar o crear una Historia nueva según los
indicios del texto, y que la propuesta separa explícito, inferido y sugerido sin
aplicar nada automáticamente.
"""

from __future__ import annotations

import uuid

from app.api.services.detection_service import analyze, build_config_proposal


def _candidate(title: str) -> tuple[uuid.UUID, str]:
    """Par ``(story_id, title)`` con identificador aleatorio."""
    return uuid.uuid4(), title


def test_sin_candidatas_propone_crear_historia() -> None:
    """Sin Historias con las que comparar, se propone crear una nueva."""
    result = analyze("Un texto cualquiera sobre magia.", [])
    assert result.recommended_action == "create_new"
    assert result.confidence == "low"
    assert result.candidates == []
    assert result.notes  # siempre incluye la nota de "propuesta, no hecho"


def test_mencion_explicita_recomienda_asignar() -> None:
    """Mencionar el título exacto es un indicio explícito y claro."""
    story_id, title = _candidate("Harry Potter")
    result = analyze("Quiero seguir la historia de Harry Potter.", [(story_id, title)])
    assert result.recommended_action == "assign"
    assert result.confidence == "high"
    assert result.candidates[0].story_id == story_id
    assert result.candidates[0].basis == "explicit"
    assert result.candidates[0].score == 1.0


def test_coincidencia_parcial_pide_confirmacion() -> None:
    """Una coincidencia parcial (solo parte del título) exige preguntar."""
    story_id, title = _candidate("Harry Potter")
    result = analyze("Continúa con Harry en la próxima escena.", [(story_id, title)])
    assert result.recommended_action == "ask"
    assert result.confidence == "medium"
    assert result.candidates[0].basis == "inferred"


def test_coincidencia_debil_propone_crear_historia() -> None:
    """Una coincidencia por debajo del umbral sugiere una Historia nueva."""
    story_id, title = _candidate("Las Crónicas del Reino Perdido")
    result = analyze("Hoy haremos algo distinto.", [(story_id, title)])
    assert result.recommended_action == "create_new"
    assert result.confidence == "low"


def test_ambiguedad_entre_dos_historias_pide_confirmacion() -> None:
    """Dos Historias plausibles y próximas obligan a preguntar."""
    first = _candidate("Harry Potter")
    second = _candidate("Harry Weasley")
    result = analyze("Harry y sus amigos.", [first, second])
    assert result.recommended_action == "ask"
    assert len(result.candidates) == 2


def test_detecta_marcadores_de_universo_alternativo() -> None:
    """Los marcadores explícitos de AU se recogen en los indicios."""
    result = analyze("Esto es un universo alternativo sin magia.", [])
    assert "universo alternativo" in result.indicators.au_markers


def test_detecta_personajes_probables_sin_inicio_de_frase() -> None:
    """Se infieren nombres propios, ignorando la palabra inicial de la frase."""
    result = analyze("Draco y Hermione caminan juntos.", [])
    assert "Hermione" in result.indicators.character_mentions
    assert "Draco" not in result.indicators.character_mentions


def test_historia_activa_se_refleja_en_el_resultado() -> None:
    """La Historia activa indicada se conserva y se menciona en los motivos."""
    active = uuid.uuid4()
    result = analyze("Un texto suelto.", [], active_story_id=active)
    assert result.active_story_id == active
    assert any("Historia activa" in reason for reason in result.reasons)


def test_propuesta_separa_explicito_inferido_y_sugerido() -> None:
    """La propuesta clasifica los datos y exige aprobación explícita."""
    proposal = build_config_proposal(
        "Historia en un universo alternativo protagonizada por Hermione."
    )
    assert proposal.requires_approval is True
    assert proposal.explicit["au_markers"] == ["universo alternativo"]
    assert proposal.inferred["language"] == "es"
    assert "Hermione" in proposal.inferred["characters"]
    assert "general_instructions" in proposal.suggested


def test_propuesta_no_inventa_marcadores_inexistentes() -> None:
    """Sin marcadores explícitos, no se añaden al bloque de datos explícitos."""
    proposal = build_config_proposal("Una escena cotidiana en la cafetería.")
    assert "au_markers" not in proposal.explicit
    assert proposal.requires_approval is True
