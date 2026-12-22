"""Prueba de integración Multi-DB (Fase 1.3).

Ejercita el flujo completo contra PostgreSQL real: alta y activación de un nodo
narrativo, creación de una Historia con confirmación de persistencia, lectura,
edición con control de concurrencia y borrado. Se omite si no hay una Control
Database y un nodo de pruebas accesibles (ver ``conftest.storage_client``).
"""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy.engine import make_url

pytestmark = pytest.mark.integration

_API = "/api/v1"


def _node_payload(node_url: str) -> dict[str, object]:
    """Construye el cuerpo de ``POST /nodes`` a partir de la URL del nodo."""
    url = make_url(node_url)
    return {
        "name": f"nodo-integracion-{uuid.uuid4().hex[:8]}",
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


def _create_active_node(storage_client, node_url: str) -> dict:
    """Registra un nodo y lo activa aplicando el esquema narrativo."""
    created = storage_client.post(
        f"{_API}/nodes",
        json=_node_payload(node_url),
        headers={"Idempotency-Key": str(uuid.uuid4())},
    )
    assert created.status_code == 201, created.text
    node = created.json()
    assert node["state"] == "pending_setup"

    setup = storage_client.post(f"{_API}/nodes/{node['id']}/setup")
    assert setup.status_code == 200, setup.text
    assert setup.json()["state"] == "active"
    return node


def test_flujo_completo_de_historia(storage_urls, storage_client) -> None:
    """Crea, lee, edita, archiva y elimina una Historia cruzando ambas bases."""
    _, node_url = storage_urls
    node = _create_active_node(storage_client, node_url)

    # Creación con idempotencia y confirmación de persistencia (ADR-0008).
    # Se indica el nodo explícitamente para que la asignación sea determinista
    # aunque existan otros nodos activos de corridas previas.
    created = storage_client.post(
        f"{_API}/stories",
        json={
            "title": "Historia de integración",
            "language": "es",
            "node_id": node["id"],
        },
        headers={"Idempotency-Key": str(uuid.uuid4())},
    )
    assert created.status_code == 201, created.text
    body = created.json()
    story = body["story"]
    assert body["persistence"]["confirmed"] is True
    assert body["persistence"]["node_id"] == node["id"]
    assert body["assignment"]["node_id"] == node["id"]
    story_id = story["id"]

    # Lectura desde su nodo.
    fetched = storage_client.get(f"{_API}/stories/{story_id}")
    assert fetched.status_code == 200
    assert fetched.json()["title"] == "Historia de integración"

    # El catálogo refleja la Historia asignada al nodo.
    node_after = storage_client.get(f"{_API}/nodes/{node['id']}")
    assert node_after.status_code == 200
    assert node_after.json()["stories_count"] == 1

    # Edición con concurrencia optimista (ADR-0017).
    updated = storage_client.patch(
        f"{_API}/stories/{story_id}",
        json={"title": "Historia editada", "version": 1},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["version"] == 2
    assert updated.json()["persistence"]["confirmed"] is True

    # Una versión obsoleta produce conflicto.
    conflict = storage_client.patch(
        f"{_API}/stories/{story_id}",
        json={"title": "Otra vez", "version": 1},
    )
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "VERSION_CONFLICT"

    # Archivado reversible.
    archived = storage_client.post(f"{_API}/stories/{story_id}/archive")
    assert archived.status_code == 200
    assert archived.json()["status"] == "archived"

    # Borrado con confirmación destructiva.
    deleted = storage_client.delete(f"{_API}/stories/{story_id}?confirm=true")
    assert deleted.status_code == 204

    missing = storage_client.get(f"{_API}/stories/{story_id}")
    assert missing.status_code == 404


def test_creacion_idempotente_no_duplica(storage_urls, storage_client) -> None:
    """Repetir la creación con la misma ``Idempotency-Key`` no crea otra Historia."""
    _, node_url = storage_urls
    node = _create_active_node(storage_client, node_url)
    key = str(uuid.uuid4())
    payload = {"title": "Idempotente", "node_id": node["id"]}

    first = storage_client.post(
        f"{_API}/stories",
        json=payload,
        headers={"Idempotency-Key": key},
    )
    assert first.status_code == 201, first.text

    second = storage_client.post(
        f"{_API}/stories",
        json=payload,
        headers={"Idempotency-Key": key},
    )
    assert second.status_code == 201, second.text

    assert first.json()["story"]["id"] == second.json()["story"]["id"]
