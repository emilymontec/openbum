"""Pruebas unitarias de las políticas de asignación de nodos.

``app.database.placement.policies`` es un módulo puro: recibe candidatos y
devuelve una decisión, sin tocar la base de datos ni la red.
"""

from __future__ import annotations

import uuid

import pytest
from app.database.placement.policies import (
    POLICY_AUTOMATIC,
    POLICY_CAPACITY_BALANCED,
    POLICY_LOAD_BALANCED,
    POLICY_MANUAL,
    POLICY_PRIORITY,
    SUPPORTED_POLICIES,
    NodeCandidate,
    compute_available,
    resolve_preferred,
    select_node,
)


def _candidate(
    *,
    name: str,
    state: str = "active",
    priority: int = 100,
    stories_count: int = 0,
    capacity_bytes: int | None = None,
    used_bytes: int | None = None,
    available_bytes: int | None = None,
) -> NodeCandidate:
    return NodeCandidate(
        node_id=uuid.uuid4(),
        name=name,
        state=state,
        priority=priority,
        stories_count=stories_count,
        capacity_bytes=capacity_bytes,
        used_bytes=used_bytes,
        available_bytes=available_bytes,
    )


def test_politicas_soportadas() -> None:
    """El conjunto de políticas soportadas es el documentado."""
    assert {
        POLICY_CAPACITY_BALANCED,
        POLICY_LOAD_BALANCED,
        POLICY_MANUAL,
        POLICY_PRIORITY,
        POLICY_AUTOMATIC,
    } == SUPPORTED_POLICIES


def test_compute_available_prioriza_valor_declarado() -> None:
    """``available_bytes`` declarado tiene prioridad."""
    candidate = _candidate(
        name="a", capacity_bytes=1000, used_bytes=400, available_bytes=123
    )
    assert compute_available(candidate) == 123


def test_compute_available_deriva_de_capacidad_y_uso() -> None:
    """Sin valor declarado, se deriva de capacidad menos uso."""
    candidate = _candidate(name="a", capacity_bytes=1000, used_bytes=400)
    assert compute_available(candidate) == 600


def test_compute_available_sin_datos() -> None:
    """Sin capacidad conocida, la disponibilidad es indeterminada."""
    assert compute_available(_candidate(name="a")) is None


def test_compute_available_nunca_negativo() -> None:
    """El uso por encima de la capacidad no produce valores negativos."""
    candidate = _candidate(name="a", capacity_bytes=100, used_bytes=500)
    assert compute_available(candidate) == 0


def test_sin_candidatos_no_hay_seleccion() -> None:
    """Sin nodos elegibles no se selecciona ninguno."""
    decision = select_node([], policy=POLICY_CAPACITY_BALANCED)
    assert decision.selected_node_id is None
    assert decision.candidates == []


def test_solo_los_nodos_activos_son_elegibles() -> None:
    """Un nodo no activo queda descartado con la razón de estado."""
    offline = _candidate(name="offline", state="offline")
    active = _candidate(name="active", state="active")
    decision = select_node(
        [offline, active], policy=POLICY_LOAD_BALANCED
    )
    assert decision.selected_node_id == active.node_id
    by_id = {item.node_id: item for item in decision.candidates}
    assert by_id[offline.node_id].eligible is False
    assert "estado" in by_id[offline.node_id].reason


def test_todos_inactivos_devuelve_none() -> None:
    """Si ningún nodo está activo, la decisión no selecciona nodo."""
    decision = select_node(
        [_candidate(name="a", state="offline"), _candidate(name="b", state="full")],
        policy=POLICY_CAPACITY_BALANCED,
    )
    assert decision.selected_node_id is None
    assert all(item.eligible is False for item in decision.candidates)


def test_capacidad_insuficiente_descarta_el_nodo() -> None:
    """Un nodo sin bytes suficientes no es elegible cuando se exige espacio."""
    small = _candidate(name="small", capacity_bytes=100, used_bytes=0)
    big = _candidate(name="big", capacity_bytes=10_000, used_bytes=0)
    decision = select_node(
        [small, big], policy=POLICY_CAPACITY_BALANCED, requested_bytes=1000
    )
    assert decision.selected_node_id == big.node_id
    by_id = {item.node_id: item for item in decision.candidates}
    assert by_id[small.node_id].eligible is False
    assert by_id[small.node_id].reason == "capacidad insuficiente"


def test_capacity_balanced_prefiere_mas_espacio() -> None:
    """La política por capacidad elige el nodo con más bytes disponibles."""
    a = _candidate(name="a", capacity_bytes=1000, used_bytes=100)
    b = _candidate(name="b", capacity_bytes=1000, used_bytes=800)
    decision = select_node([a, b], policy=POLICY_CAPACITY_BALANCED)
    assert decision.selected_node_id == a.node_id
    assert decision.policy == POLICY_CAPACITY_BALANCED


def test_load_balanced_prefiere_menos_historias() -> None:
    """La política por carga elige el nodo con menos Historias asignadas."""
    busy = _candidate(name="busy", stories_count=10)
    idle = _candidate(name="idle", stories_count=0)
    decision = select_node([busy, idle], policy=POLICY_LOAD_BALANCED)
    assert decision.selected_node_id == idle.node_id


def test_priority_prefiere_mayor_prioridad() -> None:
    """La política por prioridad elige el mayor valor configurado."""
    low = _candidate(name="low", priority=10)
    high = _candidate(name="high", priority=90)
    decision = select_node([low, high], policy=POLICY_PRIORITY)
    assert decision.selected_node_id == high.node_id


def test_automatic_combina_capacidad_y_carga() -> None:
    """La política automática pondera capacidad (0.6) y carga (0.4)."""
    a = _candidate(name="a", stories_count=0, capacity_bytes=1000, used_bytes=0)
    b = _candidate(name="b", stories_count=5, capacity_bytes=1000, used_bytes=900)
    decision = select_node([a, b], policy=POLICY_AUTOMATIC)
    assert decision.selected_node_id == a.node_id


def test_manual_elige_el_nodo_preferido() -> None:
    """La política manual respeta el nodo indicado si es elegible."""
    preferred = _candidate(name="preferred")
    other = _candidate(name="other")
    decision = select_node(
        [preferred, other], policy=POLICY_MANUAL, preferred_node_id=preferred.node_id
    )
    assert decision.selected_node_id == preferred.node_id
    by_id = {item.node_id: item for item in decision.candidates}
    assert by_id[other.node_id].eligible is False


def test_manual_sin_preferido_no_selecciona() -> None:
    """Sin nodo preferido, la política manual no selecciona nada."""
    decision = select_node([_candidate(name="a")], policy=POLICY_MANUAL)
    assert decision.selected_node_id is None
    assert "preferido" in decision.reason


def test_manual_con_preferido_inactivo_no_selecciona() -> None:
    """Un nodo preferido no elegible no se selecciona."""
    preferred = _candidate(name="preferred", state="offline")
    decision = select_node(
        [preferred], policy=POLICY_MANUAL, preferred_node_id=preferred.node_id
    )
    assert decision.selected_node_id is None


def test_politica_desconocida_cae_a_capacity_balanced() -> None:
    """Una política no soportada se normaliza a la política por defecto."""
    node = _candidate(name="a")
    decision = select_node([node], policy="inexistente")
    assert decision.policy == POLICY_CAPACITY_BALANCED
    assert decision.selected_node_id == node.node_id


def test_resolve_preferred_prioriza_argumento() -> None:
    """El nodo preferido explícito tiene prioridad sobre ``policy_params``."""
    explicit = uuid.uuid4()
    from_params = uuid.uuid4()
    assert (
        resolve_preferred(POLICY_MANUAL, {"node_id": str(from_params)}, explicit)
        == explicit
    )


def test_resolve_preferred_lee_policy_params() -> None:
    """``policy_params['node_id']`` se interpreta como UUID."""
    node_id = uuid.uuid4()
    resolved = resolve_preferred(POLICY_MANUAL, {"node_id": str(node_id)}, None)
    assert resolved == node_id


def test_resolve_preferred_ignora_parametro_invalido() -> None:
    """Un identificador inválido en los parámetros se ignora."""
    assert resolve_preferred(POLICY_MANUAL, {"node_id": "no-es-uuid"}, None) is None
    assert resolve_preferred(POLICY_MANUAL, {}, None) is None
    assert resolve_preferred(POLICY_MANUAL, None, None) is None


@pytest.mark.parametrize(
    "policy",
    [
        POLICY_CAPACITY_BALANCED,
        POLICY_LOAD_BALANCED,
        POLICY_PRIORITY,
        POLICY_AUTOMATIC,
    ],
)
def test_decision_incluye_todos_los_candidatos(policy: str) -> None:
    """La decisión siempre enumera los candidatos evaluados."""
    candidates = [_candidate(name=f"n{i}", stories_count=i) for i in range(3)]
    decision = select_node(candidates, policy=policy)
    assert len(decision.candidates) == 3
    assert {item.node_id for item in decision.candidates} == {
        c.node_id for c in candidates
    }
