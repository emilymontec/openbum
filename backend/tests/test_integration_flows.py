"""Pruebas de integración entre capas (Fase 11.2).

Recorre los escenarios de integración del bloque 11.2 del roadmap en dos
niveles:

* **Sin base de datos** (siempre se ejecutan): streaming y cancelación a través
  del AI Gateway y el chat contra un proveedor (local o remoto) mediante un
  adaptador de prueba. Ejercitan la integración Gateway↔Adaptador sin red ni
  PostgreSQL.
* **Con PostgreSQL real** (marcados ``integration`` y omitidos si no hay base
  disponible, ver ``conftest.storage_client``): migraciones Multi-DB,
  asociación fandom-Historia, editor y versiones, propuestas y aprobación de
  memoria, resúmenes automáticos e importación de archivos.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator

import pytest
from app.api.services import ai_service
from app.core.config import Settings
from app.core.exceptions import ModelTimeoutError, RemoteConsentRequiredError
from app.database.control_db.models import ModelConnection, ModelRegistryEntry
from app.modules.ai import gateway as gateway_module
from app.modules.ai.errors import AdapterTimeoutError
from app.modules.ai.gateway import AiGateway, ResolvedModel
from app.modules.ai.types import (
    ChatChunk,
    ChatMessage,
    ChatRequest,
    ChatResult,
)
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

_API = "/api/v1"


# ---------------------------------------------------------------------------
# Helpers: modelos y adaptadores de prueba (sin base de datos ni red)
# ---------------------------------------------------------------------------


def _connection(*, is_local: bool = True, consent: bool = False) -> ModelConnection:
    """Conexión de prueba (sin persistir)."""
    return ModelConnection(
        name=f"conn-{uuid.uuid4().hex[:8]}",
        provider="openai_compatible",
        base_url="http://127.0.0.1:11434",
        is_local=is_local,
        enabled=True,
        remote_consent_granted=consent,
    )


def _entry() -> ModelRegistryEntry:
    """Modelo registrado de prueba (sin persistir)."""
    return ModelRegistryEntry(
        connection_id=uuid.uuid4(),
        model_name="llama3",
        display_name="Llama 3",
        context_window=None,
        enabled=True,
    )


def _resolved(*, is_local: bool = True, consent: bool = False) -> ResolvedModel:
    """Modelo resuelto de prueba, con la ventana de contexto por defecto."""
    return ResolvedModel.from_records(_entry(), _connection(is_local=is_local, consent=consent))


class _StreamingAdapter:
    """Adaptador que produce un flujo de fragmentos y registra su cierre."""

    def __init__(self, deltas: list[str], *, error: Exception | None = None) -> None:
        self._deltas = deltas
        self._error = error
        self.closed = False
        self.consumed = 0

    def stream(self, request: ChatRequest) -> AsyncIterator[ChatChunk]:
        del request
        return self._generate()

    async def _generate(self) -> AsyncIterator[ChatChunk]:
        try:
            for delta in self._deltas:
                self.consumed += 1
                yield ChatChunk(delta=delta)
            if self._error is not None:
                raise self._error
            yield ChatChunk(delta="", done=True, finish_reason="stop")
        finally:
            # La cancelación del cliente debe llegar hasta el proveedor.
            self.closed = True

    async def chat(self, request: ChatRequest) -> ChatResult:  # pragma: no cover - no usado
        raise AssertionError("chat no debería invocarse en una prueba de streaming")

    async def list_models(self) -> list[object]:  # pragma: no cover - no usado
        return []


class _ChatAdapter:
    """Adaptador que devuelve una respuesta completa y registra las solicitudes."""

    def __init__(self, result: ChatResult) -> None:
        self._result = result
        self.requests: list[ChatRequest] = []

    async def chat(self, request: ChatRequest) -> ChatResult:
        self.requests.append(request)
        return self._result

    def stream(self, request: ChatRequest) -> AsyncIterator[ChatChunk]:  # pragma: no cover
        raise AssertionError("stream no debería invocarse en una prueba de chat")

    async def list_models(self) -> list[object]:  # pragma: no cover - no usado
        return []


# ---------------------------------------------------------------------------
# Streaming y cancelación a través del Gateway (sin base de datos)
# ---------------------------------------------------------------------------


async def test_stream_entrega_fragmentos_en_orden(monkeypatch) -> None:
    """``AiGateway.stream`` propaga los fragmentos del proveedor en orden."""
    adapter = _StreamingAdapter(["Hola", ", ", "mundo"])
    monkeypatch.setattr(gateway_module, "build_adapter", lambda config: adapter)
    gateway = AiGateway(Settings())

    chunks = [
        chunk
        async for chunk in gateway.stream(_resolved(), [ChatMessage(role="user", content="saluda")])
    ]

    assert [chunk.delta for chunk in chunks] == ["Hola", ", ", "mundo", ""]
    assert chunks[-1].done is True
    assert adapter.closed is True


async def test_stream_propaga_la_cancelacion_sin_capturarla(monkeypatch) -> None:
    """La cancelación no se captura: llega hasta el adaptador del proveedor."""
    adapter = _StreamingAdapter(["uno"], error=asyncio.CancelledError())
    monkeypatch.setattr(gateway_module, "build_adapter", lambda config: adapter)
    stream = AiGateway(Settings()).stream(_resolved(), [ChatMessage(role="user", content="cuenta")])

    with pytest.raises(asyncio.CancelledError):
        async for _chunk in stream:
            pass

    assert adapter.closed is True


async def test_stream_normaliza_el_error_del_proveedor(monkeypatch) -> None:
    """Un error del adaptador durante el flujo se traduce a un error de aplicación."""
    adapter = _StreamingAdapter(["parcial"], error=AdapterTimeoutError("sin respuesta"))
    monkeypatch.setattr(gateway_module, "build_adapter", lambda config: adapter)
    stream = AiGateway(Settings()).stream(_resolved(), [ChatMessage(role="user", content="cuenta")])

    received: list[str] = []
    with pytest.raises(ModelTimeoutError):
        async for chunk in stream:
            received.append(chunk.delta)

    assert received == ["parcial"]
    assert adapter.closed is True


# ---------------------------------------------------------------------------
# Chat con un proveedor (local o remoto) a través del Gateway
# ---------------------------------------------------------------------------


async def test_chat_remoto_envia_tras_obtener_consentimiento(monkeypatch) -> None:
    """Con consentimiento explícito, el chat remoto se envía y normaliza."""
    result = ChatResult(content="respuesta", model="gpt-x", provider="openai_compatible")
    adapter = _ChatAdapter(result)
    monkeypatch.setattr(gateway_module, "build_adapter", lambda config: adapter)
    gateway = AiGateway(Settings(ai_allow_remote=True))

    outcome = await gateway.chat(
        _resolved(is_local=False, consent=True),
        [ChatMessage(role="user", content="hola")],
    )

    assert outcome.content == "respuesta"
    assert len(adapter.requests) == 1
    assert adapter.requests[0].stream is False


async def test_chat_remoto_sin_consentimiento_no_llega_al_proveedor(monkeypatch) -> None:
    """Sin consentimiento, el chat remoto se rechaza y no se envía nada."""
    adapter = _ChatAdapter(
        ChatResult(content="no debería ocurrir", model="gpt-x", provider="openai_compatible")
    )
    monkeypatch.setattr(gateway_module, "build_adapter", lambda config: adapter)
    gateway = AiGateway(Settings(ai_allow_remote=True))

    with pytest.raises(RemoteConsentRequiredError):
        await gateway.chat(
            _resolved(is_local=False, consent=False),
            [ChatMessage(role="user", content="hola")],
        )

    assert adapter.requests == []


# ---------------------------------------------------------------------------
# Helpers: escenarios contra PostgreSQL real (Multi-DB)
# ---------------------------------------------------------------------------


def _node_payload(node_url: str) -> dict[str, object]:
    """Cuerpo de ``POST /nodes`` a partir de la URL del nodo de pruebas."""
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
    return created.json()["story"]["id"]


def _create_conversation(client, story_id: str, title: str) -> str:
    """Crea una conversación dentro de la Historia."""
    created = client.post(
        f"{_API}/stories/{story_id}/conversations",
        json={"title": title},
    )
    assert created.status_code == 201, created.text
    return created.json()["conversation"]["id"]


def _alembic_revisions(database_url: str) -> list[str]:
    """Revisiones aplicadas en una base (tabla ``alembic_version``)."""

    async def _read() -> list[str]:
        engine = create_async_engine(database_url, poolclass=None)
        try:
            async with engine.connect() as connection:
                result = await connection.execute(text("SELECT version_num FROM alembic_version"))
                return [row[0] for row in result]
        finally:
            await engine.dispose()

    return asyncio.run(_read())


# ---------------------------------------------------------------------------
# Escenarios contra PostgreSQL real (Multi-DB)
# ---------------------------------------------------------------------------


@pytest.mark.integration
def test_migraciones_marcan_ambas_bases(storage_urls, storage_client) -> None:
    """Ambos conjuntos de migraciones (control y nodo) quedan aplicados."""
    control_url, node_url = storage_urls
    _create_active_node(storage_client, node_url)

    # La Control Database se marca en la cabeza al aplicar sus migraciones.
    assert _alembic_revisions(control_url)
    # El nodo narrativo aplica su propia cadena de revisiones al configurarse.
    assert _alembic_revisions(node_url)


@pytest.mark.integration
def test_asociacion_fandom_historia(storage_urls, storage_client) -> None:
    """Asocia y desasocia un fandom de una Historia sin tocar la ficha base."""
    _, node_url = storage_urls
    node = _create_active_node(storage_client, node_url)
    story_id = _create_story(storage_client, node["id"], "Historia con fandom")

    created_fandom = storage_client.post(f"{_API}/fandoms", json={"name": "Fandom compartido"})
    assert created_fandom.status_code == 200, created_fandom.text
    fandom_id = created_fandom.json()["fandom"]["id"]

    linked = storage_client.post(
        f"{_API}/stories/{story_id}/fandoms", json={"fandom_id": fandom_id}
    )
    assert linked.status_code == 200, linked.text
    link_id = linked.json()["id"]
    assert linked.json()["fandom"]["id"] == fandom_id

    listed = storage_client.get(f"{_API}/stories/{story_id}/fandoms")
    assert listed.status_code == 200
    assert [item["fandom_id"] for item in listed.json()] == [fandom_id]

    # La desasociación es reversible y no afecta a la ficha base del fandom.
    unlinked = storage_client.delete(f"{_API}/stories/{story_id}/fandoms/{link_id}?confirm=true")
    assert unlinked.status_code == 204
    assert storage_client.get(f"{_API}/stories/{story_id}/fandoms").json() == []
    assert storage_client.get(f"{_API}/fandoms/{fandom_id}").status_code == 200


@pytest.mark.integration
def test_editor_versionado_y_restauracion(storage_urls, storage_client) -> None:
    """Escribe una escena, crea versiones y restaura una anterior sin perder historial."""
    _, node_url = storage_urls
    node = _create_active_node(storage_client, node_url)
    story_id = _create_story(storage_client, node["id"], "Historia editable")
    manuscript = f"{_API}/stories/{story_id}/manuscript"

    book = storage_client.post(f"{manuscript}/books", json={"title": "Parte I"})
    assert book.status_code == 200, book.text
    chapter = storage_client.post(
        f"{manuscript}/chapters", json={"title": "Capítulo 1", "book_id": book.json()["id"]}
    )
    assert chapter.status_code == 200, chapter.text
    scene = storage_client.post(
        f"{manuscript}/chapters/{chapter.json()['id']}/scenes",
        json={"title": "Escena 1", "content": "Versión original."},
    )
    assert scene.status_code == 200, scene.text
    scene_id = scene.json()["id"]

    # El contenido inicial queda registrado como primera versión.
    versions = storage_client.get(f"{manuscript}/scenes/{scene_id}/versions")
    assert versions.status_code == 200
    initial = versions.json()[0]
    assert initial["version_type"] == "manual"

    # Guardado manual del contenido: crea un punto de control.
    saved = storage_client.put(
        f"{manuscript}/scenes/{scene_id}/content",
        json={
            "content": "Versión editada.",
            "version": scene.json()["version"],
            "checkpoint": True,
        },
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["checkpoint_created"] is True

    # Restaurar la versión inicial sobrescribe el contenido vigente (con
    # confirmación) y añade una versión nueva: nunca borra el historial.
    restored = storage_client.post(
        f"{manuscript}/scenes/{scene_id}/versions/{initial['id']}/restore?confirm=true",
        json={},
    )
    assert restored.status_code == 200, restored.text
    assert restored.json()["scene"]["content"] == "Versión original."
    assert restored.json()["version_id"] != initial["id"]

    after = storage_client.get(f"{manuscript}/scenes/{scene_id}/versions")
    assert {version["version_type"] for version in after.json()} >= {"manual", "restore"}


@pytest.mark.integration
def test_propuesta_de_memoria_se_aprueba(storage_urls, storage_client) -> None:
    """Una propuesta de IA pasa por aprobación explícita antes de ser estable."""
    _, node_url = storage_urls
    node = _create_active_node(storage_client, node_url)
    story_id = _create_story(storage_client, node["id"], "Historia con propuesta")

    proposal = storage_client.post(
        f"{_API}/stories/{story_id}/memory",
        json={"content": "El AU usa magia de sangre.", "entry_type": "fact", "author": "ai"},
    )
    assert proposal.status_code == 200, proposal.text
    assert proposal.json()["entry"]["status"] == "pending_approval"
    entry_id = proposal.json()["entry"]["id"]

    approved = storage_client.post(f"{_API}/stories/{story_id}/memory/{entry_id}/approve", json={})
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "stable"
    assert approved.json()["approved"] is True


@pytest.mark.integration
def test_resumen_automatico_se_regenera(storage_urls, storage_client, monkeypatch) -> None:
    """El resumen se regenera bajo demanda a partir de los mensajes pendientes."""
    _, node_url = storage_urls
    node = _create_active_node(storage_client, node_url)
    story_id = _create_story(storage_client, node["id"], "Historia con resumen")
    conversation_id = _create_conversation(storage_client, story_id, "Chat largo")

    for index in range(3):
        created = storage_client.post(
            f"{_API}/stories/{story_id}/conversations/{conversation_id}/messages",
            json={"role": "user", "content": f"Turno {index}"},
        )
        assert created.status_code == 201, created.text

    model = _resolved(is_local=True)
    adapter = _ChatAdapter(
        ChatResult(content="Resumen fiel.", model="llama3", provider="openai_compatible")
    )
    monkeypatch.setattr(gateway_module, "build_adapter", lambda config: adapter)

    async def _resolve(*_args: object, **_kwargs: object) -> ResolvedModel:
        return model

    monkeypatch.setattr(ai_service, "resolve_model", _resolve)
    monkeypatch.setattr("app.api.routers.memory.get_gateway", lambda: AiGateway(Settings()))

    response = storage_client.post(
        f"{_API}/stories/{story_id}/conversations/{conversation_id}/summary/regenerate",
        json={},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["summary"] == "Resumen fiel."
    assert body["summarized_through_sequence"] >= 3


@pytest.mark.integration
def test_importacion_de_archivo(storage_urls, storage_client) -> None:
    """Sube un archivo de referencia a una Historia y lo recupera en el listado."""
    _, node_url = storage_urls
    node = _create_active_node(storage_client, node_url)
    story_id = _create_story(storage_client, node["id"], "Historia con archivo")

    uploaded = storage_client.post(
        f"{_API}/stories/{story_id}/attachments",
        files={"file": ("notas.txt", b"Contenido de referencia del AU.", "text/plain")},
    )
    assert uploaded.status_code == 201, uploaded.text
    assert uploaded.json()["filename"] == "notas.txt"

    listed = storage_client.get(f"{_API}/stories/{story_id}/attachments")
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
