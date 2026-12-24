"""Prueba de integración de copias de seguridad (Fase 10.3, criterio de salida).

Ejercita contra PostgreSQL real el ciclo completo: crear una Historia, crear una
copia cifrada, verificar su integridad, eliminar la Historia y restaurarla desde
la copia. Se omite si no hay Control Database y nodo de pruebas accesibles (ver
``conftest.storage_client``).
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
        "name": f"nodo-backup-{uuid.uuid4().hex[:8]}",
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


def test_copia_se_crea_verifica_y_restaura(storage_urls, storage_client) -> None:
    """Crea una copia, la verifica, elimina la Historia y la restaura."""
    _, node_url = storage_urls
    node = _create_active_node(storage_client, node_url)

    created = storage_client.post(
        f"{_API}/stories",
        json={"title": "Historia restaurable", "language": "es", "node_id": node["id"]},
        headers={"Idempotency-Key": str(uuid.uuid4())},
    )
    assert created.status_code == 201, created.text
    story_id = created.json()["story"]["id"]

    backup_result = storage_client.post(
        f"{_API}/backups",
        json={"scope": "story", "story_ids": [story_id]},
        headers={"Idempotency-Key": str(uuid.uuid4())},
    )
    assert backup_result.status_code == 200, backup_result.text
    backup = backup_result.json()
    assert backup["status"] == "completed"
    assert backup["encrypted"] is True
    assert backup["payload_sha256"]

    verified = storage_client.post(f"{_API}/backups/{backup['id']}/verify")
    assert verified.status_code == 200, verified.text
    assert verified.json()["ok"] is True
    assert verified.json()["manifest"]["encrypted"] is True

    deleted = storage_client.delete(f"{_API}/stories/{story_id}?confirm=true")
    assert deleted.status_code == 204
    assert storage_client.get(f"{_API}/stories/{story_id}").status_code == 404

    restored = storage_client.post(f"{_API}/backups/{backup['id']}/restore?confirm=true")
    assert restored.status_code == 200, restored.text
    assert story_id in restored.json()["restored_story_ids"]

    fetched = storage_client.get(f"{_API}/stories/{story_id}")
    assert fetched.status_code == 200, fetched.text
    assert fetched.json()["title"] == "Historia restaurable"
