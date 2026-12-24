"""Recorrido completo de aceptación (Fase 11.7, ``roadmap.md`` §11.7).

Ejecuta el recorrido end-to-end de los 14 pasos del criterio de aceptación
contra PostgreSQL real (Control Database + nodo narrativo). Se omite si no hay
bases de pruebas disponibles (ver ``conftest.storage_client``).

El objetivo no es volver a probar cada módulo por separado —eso lo cubren los
bloques 11.1 a 11.6— sino verificar que el flujo completo de un autor funciona
de principio a fin y que **la continuidad no se pierde** entre chats, entre
versiones del manuscrito y tras restaurar una copia de seguridad.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator

import pytest
from app.api.services import ai_service
from app.database.control_db.models import ModelConnection, ModelRegistryEntry
from app.modules.ai import gateway as gateway_module
from app.modules.ai.gateway import ResolvedModel
from app.modules.ai.types import ChatChunk, ChatRequest, ChatResult
from sqlalchemy.engine import make_url

pytestmark = pytest.mark.integration

_API = "/api/v1"
#: Texto de la solicitud inicial del autor (paso 1).
_SOLICITUD = (
    "Quiero una historia AU donde los personajes viajan al pasado y deben "
    "ocultar su origen a todo el mundo."
)


# ---------------------------------------------------------------------------
# Helpers: nodo, Historia y conversación contra PostgreSQL real
# ---------------------------------------------------------------------------


def _node_payload(node_url: str) -> dict[str, object]:
    """Cuerpo de ``POST /nodes`` a partir de la URL del nodo de pruebas."""
    url = make_url(node_url)
    return {
        "name": f"nodo-aceptacion-{uuid.uuid4().hex[:8]}",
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
    """Registra un nodo y lo activa aplicando el esquema narrativo."""
    created = client.post(
        f"{_API}/nodes",
        json=_node_payload(node_url),
        headers={"Idempotency-Key": str(uuid.uuid4())},
    )
    assert created.status_code == 201, created.text
    node = created.json()
    setup = client.post(f"{_API}/nodes/{node['id']}/setup")
    assert setup.status_code == 200, setup.text
    assert setup.json()["state"] == "active"
    return node


def _create_story(client, node_id: str, title: str) -> str:
    """Crea una Historia asignada explícitamente al nodo indicado."""
    created = client.post(
        f"{_API}/stories",
        json={"title": title, "language": "es", "node_id": node_id},
        headers={"Idempotency-Key": str(uuid.uuid4())},
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["persistence"]["confirmed"] is True
    return body["story"]["id"]


def _create_conversation(client, story_id: str, title: str) -> str:
    """Crea una conversación dentro de la Historia."""
    created = client.post(
        f"{_API}/stories/{story_id}/conversations",
        json={"title": title},
    )
    assert created.status_code == 201, created.text
    return created.json()["conversation"]["id"]


# ---------------------------------------------------------------------------
# Helpers: modelos y adaptador de IA de prueba (sin red)
# ---------------------------------------------------------------------------


def _resolved(model_name: str) -> ResolvedModel:
    """Modelo resuelto local de prueba, listo para el chat."""
    connection = ModelConnection(
        id=uuid.uuid4(),
        name=f"conn-{model_name}",
        provider="openai_compatible",
        base_url="http://127.0.0.1:11434",
        is_local=True,
        enabled=True,
        remote_consent_granted=False,
    )
    entry = ModelRegistryEntry(
        id=uuid.uuid4(),
        connection_id=connection.id,
        model_name=model_name,
        display_name=model_name,
        context_window=8192,
        enabled=True,
    )
    return ResolvedModel.from_records(entry, connection)


class _ChatAdapter:
    """Adaptador de chat de prueba que devuelve un texto fijo y registra envíos."""

    def __init__(self, content: str) -> None:
        self._content = content
        self.requests: list[ChatRequest] = []

    async def chat(self, request: ChatRequest) -> ChatResult:
        self.requests.append(request)
        return ChatResult(
            content=self._content,
            model=request.model,
            provider="openai_compatible",
        )

    def stream(self, request: ChatRequest) -> AsyncIterator[ChatChunk]:
        raise AssertionError("el recorrido de aceptación no usa streaming")

    async def list_models(self) -> list[object]:
        return []


# ---------------------------------------------------------------------------
# Recorrido de aceptación
# ---------------------------------------------------------------------------


def test_recorrido_completo_de_aceptacion(storage_urls, storage_client, monkeypatch) -> None:
    """Recorre los 14 pasos del criterio de aceptación (§11.7)."""
    _, node_url = storage_urls
    node = _create_active_node(storage_client, node_url)

    # 1) Crear una Historia nueva desde una solicitud.
    analysis = storage_client.post(f"{_API}/detection/analyze", json={"text": _SOLICITUD})
    assert analysis.status_code == 200, analysis.text
    assert analysis.json()["recommended_action"] in {"assign", "ask", "create_new"}

    proposal = storage_client.post(
        f"{_API}/detection/config-proposal", json={"text": _SOLICITUD}
    )
    assert proposal.status_code == 200, proposal.text
    body = proposal.json()
    assert body["requires_approval"] is True  # nada se aplica sin aprobación

    story_id = _create_story(storage_client, node["id"], "Historia de aceptación")

    # 2) Aprobar la propuesta de AU: se aplica a los ajustes de la Historia.
    applied = storage_client.patch(
        f"{_API}/stories/{story_id}/settings",
        json={
            "general_instructions": {
                "source": "solicitud",
                "summary": _SOLICITUD,
                "approved_by_user": True,
            }
        },
    )
    assert applied.status_code == 200, applied.text
    assert applied.json()["persistence"]["confirmed"] is True
    settings = storage_client.get(f"{_API}/stories/{story_id}/settings")
    assert settings.status_code == 200, settings.text
    assert settings.json()["general_instructions"]["summary"] == _SOLICITUD

    # 3) Asociar un fandom.
    fandom = storage_client.post(
        f"{_API}/fandoms", json={"name": f"Fandom-{uuid.uuid4().hex[:6]}"}
    )
    assert fandom.status_code == 200, fandom.text
    linked = storage_client.post(
        f"{_API}/stories/{story_id}/fandoms",
        json={"fandom_id": fandom.json()["fandom"]["id"]},
    )
    assert linked.status_code == 200, linked.text

    # 4) Crear varios chats.
    chat_a = _create_conversation(storage_client, story_id, "Chat de escritura")
    chat_b = _create_conversation(storage_client, story_id, "Chat de continuación")
    assert chat_a != chat_b

    # 5) Escribir una escena.
    manuscript = f"{_API}/stories/{story_id}/manuscript"
    book = storage_client.post(f"{manuscript}/books", json={"title": "Parte I"})
    assert book.status_code == 200, book.text
    chapter = storage_client.post(
        f"{manuscript}/chapters",
        json={"title": "Capítulo 1", "book_id": book.json()["id"]},
    )
    assert chapter.status_code == 200, chapter.text
    scene = storage_client.post(
        f"{manuscript}/chapters/{chapter.json()['id']}/scenes",
        json={"title": "Escena 1", "content": "Contenido inicial de la escena."},
    )
    assert scene.status_code == 200, scene.text
    scene_id = scene.json()["id"]

    # 6) Actualizar memoria (memoria compartida de la Historia).
    memory = storage_client.post(
        f"{_API}/stories/{story_id}/memory",
        json={"content": "El tono combina drama y humor como alivio.", "entry_type": "rule"},
    )
    assert memory.status_code == 200, memory.text
    assert memory.json()["entry"]["story_id"] == story_id

    # 7) Aprobar un cambio importante: una propuesta de la IA exige aprobación.
    change = storage_client.post(
        f"{_API}/stories/{story_id}/memory",
        json={
            "content": "Regla firme: nunca revelan su origen temporal.",
            "entry_type": "rule",
            "author": "ai",
        },
    )
    assert change.status_code == 200, change.text
    assert change.json()["entry"]["status"] == "pending_approval"
    approved = storage_client.post(
        f"{_API}/stories/{story_id}/memory/{change.json()['entry']['id']}/approve",
        json={},
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["approved"] is True

    # Preparar la IA de prueba (Gateway ↔ adaptador) para los pasos 8 y 14.
    adapter = _ChatAdapter("El viaje comienza cuando despiertan en el pasado.")
    monkeypatch.setattr(gateway_module, "build_adapter", lambda config: adapter)
    model_a = _resolved("modelo-a")
    model_b = _resolved("modelo-b")

    async def _resolve(_session: object, model_id: object) -> ResolvedModel:
        return model_b if model_id == model_b.model_id else model_a

    monkeypatch.setattr(ai_service, "resolve_model", _resolve)

    # 8) Continuar la historia en otro chat (chat narrativo con IA).
    first = storage_client.post(
        f"{_API}/ai/chat",
        json={
            "story_id": story_id,
            "conversation_id": chat_a,
            "content": "Escribe el primer párrafo de la escena.",
            "model_id": str(model_a.model_id),
        },
    )
    assert first.status_code == 200, first.text
    assert first.json()["model"]["model_name"] == "modelo-a"
    assert first.json()["assistant_message"]["content"] == adapter._content

    # 9) Consultar un archivo de referencia.
    uploaded = storage_client.post(
        f"{_API}/stories/{story_id}/attachments",
        files={"file": ("referencia.txt", b"Notas de referencia del AU.", "text/plain")},
    )
    assert uploaded.status_code == 201, uploaded.text
    listed = storage_client.get(f"{_API}/stories/{story_id}/attachments")
    assert listed.status_code == 200, listed.text
    assert listed.json()["total"] >= 1
    attachment_id = uploaded.json()["id"]
    detail = storage_client.get(f"{_API}/stories/{story_id}/attachments/{attachment_id}")
    assert detail.status_code == 200, detail.text

    # 10) Editar el manuscrito y restaurar una versión anterior.
    versions = storage_client.get(f"{manuscript}/scenes/{scene_id}/versions")
    assert versions.status_code == 200, versions.text
    initial = versions.json()[0]

    saved = storage_client.put(
        f"{manuscript}/scenes/{scene_id}/content",
        json={
            "content": "Contenido editado tras la relectura.",
            "version": scene.json()["version"],
            "checkpoint": True,
        },
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["checkpoint_created"] is True

    restored_version = storage_client.post(
        f"{manuscript}/scenes/{scene_id}/versions/{initial['id']}/restore?confirm=true",
        json={},
    )
    assert restored_version.status_code == 200, restored_version.text
    assert restored_version.json()["scene"]["content"] == "Contenido inicial de la escena."

    # 11) Crear un backup de la Historia.
    backup = storage_client.post(
        f"{_API}/backups",
        json={"scope": "story", "story_ids": [story_id]},
        headers={"Idempotency-Key": str(uuid.uuid4())},
    )
    assert backup.status_code == 200, backup.text
    backup_body = backup.json()
    assert backup_body["status"] == "completed"
    assert backup_body["encrypted"] is True

    verified = storage_client.post(f"{_API}/backups/{backup_body['id']}/verify")
    assert verified.status_code == 200, verified.text
    assert verified.json()["ok"] is True

    # 12) Restaurar el backup tras simular la pérdida de la Historia.
    deleted = storage_client.delete(f"{_API}/stories/{story_id}?confirm=true")
    assert deleted.status_code == 204
    assert storage_client.get(f"{_API}/stories/{story_id}").status_code == 404

    restored_backup = storage_client.post(
        f"{_API}/backups/{backup_body['id']}/restore?confirm=true"
    )
    assert restored_backup.status_code == 200, restored_backup.text
    assert story_id in restored_backup.json()["restored_story_ids"]

    # La continuidad no se pierde: la escena restaurada conserva su contenido.
    scene_after = storage_client.get(f"{manuscript}/scenes/{scene_id}")
    assert scene_after.status_code == 200, scene_after.text
    assert scene_after.json()["content"] == "Contenido inicial de la escena."

    # 13) Exportar el manuscrito.
    exported = storage_client.get(f"{manuscript}/export?format=markdown")
    assert exported.status_code == 200, exported.text
    assert "Historia de aceptación" in exported.text
    assert "Escena 1" in exported.text
    assert "Contenido inicial de la escena." in exported.text

    # 14) Cambiar de modelo y continuar sin perder contexto.
    second = storage_client.post(
        f"{_API}/ai/chat",
        json={
            "story_id": story_id,
            "conversation_id": chat_b,
            "content": "Continúa la escena desde donde quedó.",
            "model_id": str(model_b.model_id),
        },
    )
    assert second.status_code == 200, second.text
    assert second.json()["model"]["model_name"] == "modelo-b"

    # El nuevo modelo recibe el contexto persistente de la Historia (las reglas
    # del AU aprobadas en el paso 2), de modo que el cambio de modelo no pierde
    # la continuidad narrativa.
    system_prompt = adapter.requests[-1].messages[0]
    assert system_prompt.role == "system"
    assert _SOLICITUD in system_prompt.content
