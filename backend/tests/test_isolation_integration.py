"""Pruebas de integración de aislamiento y continuidad (Fase 11.3).

Ejercitan contra PostgreSQL real (Multi-DB) el aislamiento por Historia y por
conversación de la memoria narrativa, y el ciclo de vida de propuestas y
entradas descartadas. Se omiten si no hay Control Database y nodo de pruebas
accesibles (ver ``conftest.storage_client``); los casos equivalentes en la capa
de lógica pura viven en ``test_isolation.py``.
"""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy.engine import make_url

pytestmark = pytest.mark.integration

_API = "/api/v1"


def _node_payload(node_url: str) -> dict[str, object]:
    url = make_url(node_url)
    return {
        "name": f"nodo-aislamiento-{uuid.uuid4().hex[:8]}",
        "provider": "postgres",
        "service_type": "self_hosted",
        "host": url.host or "127.0.0.1",
        "port": url.port or 5432,
        "database_name": url.database or "openbum_node",
        "username": url.username or "openbum",
        "password": url.password or "openbum",
        "ssl_mode": "prefer",
        "priority": 100,
    }


def _create_active_node(client, node_url: str) -> dict:
    created = client.post(
        f"{_API}/nodes",
        json=_node_payload(node_url),
        headers={"Idempotency-Key": str(uuid.uuid4())},
    )
    assert created.status_code == 201, created.text
    node = created.json()
    setup = client.post(f"{_API}/nodes/{node['id']}/setup")
    assert setup.status_code == 200, setup.text
    return node


def _create_story(client, node_id: str, title: str) -> str:
    created = client.post(
        f"{_API}/stories",
        json={"title": title, "language": "es", "node_id": node_id},
        headers={"Idempotency-Key": str(uuid.uuid4())},
    )
    assert created.status_code == 201, created.text
    return created.json()["story"]["id"]


def _create_conversation(client, story_id: str, title: str) -> str:
    created = client.post(
        f"{_API}/stories/{story_id}/conversations",
        json={"title": title},
    )
    assert created.status_code == 201, created.text
    return created.json()["conversation"]["id"]


def _list_memory(client, story_id: str, **params: str) -> list[dict]:
    response = client.get(f"{_API}/stories/{story_id}/memory", params=params)
    assert response.status_code == 200, response.text
    return response.json()["items"]


def test_dos_historias_no_comparten_memoria(storage_urls, storage_client) -> None:
    """Caso 11.3.1: la memoria de una Historia nunca aparece en otra."""
    _, node_url = storage_urls
    node = _create_active_node(storage_client, node_url)
    story_a = _create_story(storage_client, node["id"], "Historia A")
    story_b = _create_story(storage_client, node["id"], "Historia B")

    created = storage_client.post(
        f"{_API}/stories/{story_a}/memory",
        json={"content": "El AU transcurre en 1922.", "entry_type": "fact"},
    )
    assert created.status_code == 200, created.text
    assert created.json()["entry"]["status"] == "stable"

    items_a = _list_memory(storage_client, story_a)
    assert len(items_a) == 1
    assert items_a[0]["content"] == "El AU transcurre en 1922."
    assert items_a[0]["story_id"] == story_a

    # La Historia B no ve la memoria de la Historia A.
    assert _list_memory(storage_client, story_b) == []


def test_una_conversacion_no_recibe_notas_de_otra(storage_urls, storage_client) -> None:
    """Casos 11.3.2 y 11.3.3: memoria de conversación aislada; la compartida, no."""
    _, node_url = storage_urls
    node = _create_active_node(storage_client, node_url)
    story_id = _create_story(storage_client, node["id"], "Historia con chats")
    conversation_1 = _create_conversation(storage_client, story_id, "Chat 1")
    conversation_2 = _create_conversation(storage_client, story_id, "Chat 2")

    nota = storage_client.post(
        f"{_API}/stories/{story_id}/conversations/{conversation_1}/memory",
        json={"content": "En el chat 1 se rompió la espada.", "entry_type": "event"},
    )
    assert nota.status_code == 200, nota.text
    # La nota de conversación queda como tentativa (nunca canon).
    assert nota.json()["entry"]["status"] == "contextual"

    # El chat 2 no recibe la nota del chat 1 (aislamiento por conversación).
    assert (
        _list_memory(storage_client, story_id, scope="conversation", conversation_id=conversation_2)
        == []
    )
    items_1 = _list_memory(
        storage_client, story_id, scope="conversation", conversation_id=conversation_1
    )
    assert len(items_1) == 1

    # La memoria compartida de Historia sí se consulta sin depender de la
    # conversación (no lleva ``conversation_id``).
    compartida = storage_client.post(
        f"{_API}/stories/{story_id}/memory",
        json={"content": "El AU transcurre en 1922.", "entry_type": "fact"},
    )
    assert compartida.status_code == 200, compartida.text
    shared_items = _list_memory(storage_client, story_id, scope="story")
    assert any(item["content"] == "El AU transcurre en 1922." for item in shared_items)
    assert all(item["conversation_id"] is None for item in shared_items)


def test_una_propuesta_rechazada_no_se_usa_como_hecho(storage_urls, storage_client) -> None:
    """Caso 11.3.6: rechazar una propuesta no la convierte en información activa."""
    _, node_url = storage_urls
    node = _create_active_node(storage_client, node_url)
    story_id = _create_story(storage_client, node["id"], "Historia con propuesta")

    propuesta = storage_client.post(
        f"{_API}/stories/{story_id}/memory",
        json={
            "content": "Lucía tiene un hermano menor.",
            "entry_type": "fact",
            "author": "ai",
        },
    )
    assert propuesta.status_code == 200, propuesta.text
    body = propuesta.json()
    assert body["classification"]["decision"] == "propose"
    assert body["entry"]["status"] == "pending_approval"
    entry_id = body["entry"]["id"]

    rejected = storage_client.post(
        f"{_API}/stories/{story_id}/memory/{entry_id}/reject",
        json={"reason": "No encaja con el AU"},
    )
    assert rejected.status_code == 200, rejected.text
    assert rejected.json()["status"] == "discarded"

    # No aparece entre la información confirmada/estable.
    assert _list_memory(storage_client, story_id, status="stable") == []
    # Pero se conserva, con su historial, para auditoría.
    assert any(item["id"] == entry_id for item in _list_memory(storage_client, story_id))


def test_una_entrada_descartada_no_reaparece_activa(storage_urls, storage_client) -> None:
    """Caso 11.3.7: descartar una entrada la retira de la información activa."""
    _, node_url = storage_urls
    node = _create_active_node(storage_client, node_url)
    story_id = _create_story(storage_client, node["id"], "Historia con descarte")

    created = storage_client.post(
        f"{_API}/stories/{story_id}/memory",
        json={"content": "El castillo tiene tres torres.", "entry_type": "fact"},
    )
    assert created.status_code == 200, created.text
    entry_id = created.json()["entry"]["id"]
    assert _list_memory(storage_client, story_id, status="stable")

    discarded = storage_client.delete(f"{_API}/stories/{story_id}/memory/{entry_id}?confirm=true")
    assert discarded.status_code == 200, discarded.text
    assert discarded.json()["status"] == "discarded"

    # Ya no se ofrece como información activa/estable.
    assert _list_memory(storage_client, story_id, status="stable") == []
    assert _list_memory(storage_client, story_id, status="discarded")
