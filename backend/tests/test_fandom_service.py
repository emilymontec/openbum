"""Pruebas de las heurísticas de fandoms y personajes (RF-05.1/05.3/05.4).

Pruebas unitarias puras: no requieren base de datos. ``FandomCharacter`` se
instancia directamente (sin sesión) solo como contenedor de datos para
ejercitar ``detect_duplicate_characters`` y ``merge_character_view``.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from app.api.services.fandom_service import (
    detect_duplicate_characters,
    detect_duplicate_fandoms,
    history_snapshot,
    merge_character_view,
)
from app.database.nodes.models import Fandom, FandomCharacter


def _fandom(name: str, *, status: str = "active") -> Fandom:
    now = datetime.now(UTC)
    return Fandom(
        id=uuid.uuid4(),
        name=name,
        description=None,
        notes=None,
        status=status,
        merged_into_id=None,
        created_at=now,
        updated_at=now,
        archived_at=None,
    )


def _character(
    name: str, *, aliases: list[str] | None = None, status: str = "active"
) -> FandomCharacter:
    now = datetime.now(UTC)
    return FandomCharacter(
        id=uuid.uuid4(),
        fandom_id=uuid.uuid4(),
        name=name,
        aliases=aliases or [],
        profile={},
        notes=None,
        origin="user_input",
        status=status,
        merged_into_id=None,
        history=[],
        created_at=now,
        updated_at=now,
    )


def test_nombres_muy_similares_se_marcan_como_posible_duplicado() -> None:
    """RF-05.3: nombres casi idénticos deben señalarse para revisión humana."""
    existing = [_character("Hermione Granger")]
    candidates = detect_duplicate_characters("Hermione Granger", [], existing)
    assert len(candidates) == 1
    assert candidates[0].name == "Hermione Granger"
    assert candidates[0].similarity == 1.0


def test_nombres_distintos_no_se_marcan() -> None:
    existing = [_character("Hermione Granger")]
    candidates = detect_duplicate_characters("Draco Malfoy", [], existing)
    assert candidates == []


def test_alias_compartido_detecta_duplicado() -> None:
    """Un alias coincidente debe contribuir a la similitud, no solo el nombre."""
    existing = [_character("Hermione Jean Granger", aliases=["Mione"])]
    candidates = detect_duplicate_characters("Hermione Granger", ["Mione"], existing)
    assert len(candidates) == 1


def test_personaje_ya_fusionado_se_excluye() -> None:
    """Un duplicado ya fusionado (``status="merged"``) no debe volver a señalarse."""
    existing = [_character("Hermione Granger", status="merged")]
    candidates = detect_duplicate_characters("Hermione Granger", [], existing)
    assert candidates == []


def test_exclude_id_omite_el_propio_personaje() -> None:
    existing = [_character("Hermione Granger")]
    candidates = detect_duplicate_characters(
        "Hermione Granger", [], existing, exclude_id=existing[0].id
    )
    assert candidates == []


def test_candidatos_ordenados_por_similitud_descendente() -> None:
    existing = [
        _character("Hermione Granger"),
        _character("Hermione Jean Granger"),
    ]
    candidates = detect_duplicate_characters("Hermione Granger", [], existing)
    assert len(candidates) == 2
    assert candidates[0].similarity >= candidates[1].similarity


def test_fandoms_con_nombres_muy_similares_se_marcan_como_posible_duplicado() -> None:
    """RF-05.1: duplicados a nivel de fandom, no solo de personaje."""
    existing = [_fandom("Harry Potter")]
    candidates = detect_duplicate_fandoms("Harry Potter", existing)
    assert len(candidates) == 1
    assert candidates[0].similarity == 1.0


def test_fandoms_con_nombres_distintos_no_se_marcan() -> None:
    existing = [_fandom("El Señor de los Anillos")]
    assert detect_duplicate_fandoms("Harry Potter", existing) == []


def test_fandom_ya_fusionado_se_excluye() -> None:
    existing = [_fandom("Harry Potter", status="merged")]
    assert detect_duplicate_fandoms("Harry Potter", existing) == []


def test_detect_duplicate_fandoms_exclude_id_omite_el_propio_fandom() -> None:
    fandom = _fandom("Harry Potter")
    assert detect_duplicate_fandoms("Harry Potter", [fandom], exclude_id=fandom.id) == []


def test_merge_character_view_combina_base_y_overrides_sin_mutar_la_base() -> None:
    """Fase 5, criterio de salida: la vista efectiva nunca persiste ni modifica la base."""
    base_profile: dict[str, object] = {"personalidad": "estudiosa", "casa": "Gryffindor"}
    overrides: dict[str, object] = {"casa": "Slytherin", "edad": 17}

    view = merge_character_view(base_profile=base_profile, overrides=overrides)

    assert view.base == {"personalidad": "estudiosa", "casa": "Gryffindor"}
    assert view.overrides == overrides
    assert view.effective == {
        "personalidad": "estudiosa",
        "casa": "Slytherin",
        "edad": 17,
    }
    # La ficha base original permanece intacta tras combinarla.
    assert base_profile == {"personalidad": "estudiosa", "casa": "Gryffindor"}


def test_merge_character_view_sin_base_usa_solo_overrides() -> None:
    """Un personaje original (sin ``base_character_id``) no tiene ficha base."""
    view = merge_character_view(base_profile=None, overrides={"nombre": "Original"})
    assert view.base is None
    assert view.effective == {"nombre": "Original"}


def test_history_snapshot_conserva_procedencia() -> None:
    snapshot = history_snapshot(
        change="merge:1234", by="user", previous={"aliases": ["Mione"]}
    )
    assert snapshot["change"] == "merge:1234"
    assert snapshot["by"] == "user"
    assert snapshot["previous"] == {"aliases": ["Mione"]}
    assert "at" in snapshot
