"""Pruebas de rendimiento (Fase 11.5, ``roadmap.md`` §11.5).

Los umbrales son deliberadamente holgados: en una máquina de desarrollo con
carga variable un valor ajustado produce falsos negativos. Por eso, cuando una
medición supera el umbral, la prueba **se omite** con el valor observado en vez
de fallar; para convertir esos avisos en fallos duros (por ejemplo, en CI con
hardware estable) basta con exportar ``OPENBUM_PERF_STRICT=1``.

La prueba de carga de Historias toca PostgreSQL, así que se marca como
``integration`` y se omite si no hay base disponible.

Cubre los ocho puntos del bloque: arranque, carga de Historias, recuperación en
conversaciones extensas, manuscritos largos, documentos grandes, consumo de
memoria, respuesta bajo límites de hardware y modelos lentos o indisponibles.
"""

from __future__ import annotations

import asyncio
import os
import time
import tracemalloc
import uuid
from collections.abc import AsyncIterator, Callable
from datetime import UTC, datetime

import pytest
from app.api.services.ai_service import build_messages
from app.api.services.context_builder_service import build_system_prompt
from app.api.services.manuscript_service import (
    ExportBook,
    ExportChapter,
    ExportScene,
    export_manuscript_txt,
)
from app.core.config import Settings
from app.core.exceptions import ModelTimeoutError, ModelUnavailableError
from app.database.control_db.models import ModelConnection, ModelRegistryEntry
from app.database.nodes.models import Conversation, MemoryEntry
from app.modules.ai import gateway as gateway_module
from app.modules.ai.errors import AdapterConnectionError, AdapterTimeoutError
from app.modules.ai.gateway import AiGateway, ResolvedModel
from app.modules.ai.types import ChatChunk, ChatMessage, ChatRequest, ChatResult
from app.modules.attachments.processing import chunk_text, extract_text
from sqlalchemy.engine import make_url

pytestmark = pytest.mark.performance

_API = "/api/v1"


# ---------------------------------------------------------------------------
# Utilidades de medición
# ---------------------------------------------------------------------------


def medir(operacion: Callable[[], object]) -> float:
    """Devuelve el tiempo (segundos) que tarda ``operacion`` en ejecutarse."""
    inicio = time.perf_counter()
    operacion()
    return time.perf_counter() - inicio


def exigir_rendimiento(nombre: str, segundos: float, umbral: float) -> None:
    """Verifica un umbral; si el entorno no lo cumple, omite (o falla en estricto)."""
    if segundos <= umbral:
        return
    detalle = (
        f"{nombre}: {segundos * 1000:.1f} ms supera el umbral de {umbral * 1000:.1f} ms"
    )
    if os.environ.get("OPENBUM_PERF_STRICT") == "1":
        pytest.fail(detalle)
    pytest.skip(f"Entorno por debajo del umbral ({detalle})")


# ---------------------------------------------------------------------------
# 1. Tiempo de arranque
# ---------------------------------------------------------------------------


def test_tiempo_de_arranque() -> None:
    """La aplicación se construye en un tiempo razonable."""
    from app.main import create_app

    segundos = medir(create_app)
    exigir_rendimiento("arranque", segundos, umbral=3.0)


# ---------------------------------------------------------------------------
# 3. Recuperación en conversaciones extensas (recorte a la ventana de contexto)
# ---------------------------------------------------------------------------


def _historial_extenso(total: int) -> list[tuple[str, str]]:
    return [
        ("user" if indice % 2 == 0 else "assistant", f"Turno {indice}: contenido del diálogo.")
        for indice in range(total)
    ]


def test_recuperacion_en_conversacion_extensa() -> None:
    """Recuperar el tramo pertinente de una conversación muy larga es rápido."""
    historial = _historial_extenso(5000)
    resultado: dict[str, int] = {}

    def operacion() -> None:
        mensajes = build_messages(
            system_prompt="Eres un asistente narrativo.",
            history=historial,
            user_content="Continúa.",
            context_limit=8000,
            max_tokens=1000,
        )
        resultado["total"] = len(mensajes)

    segundos = medir(operacion)
    # El recorte debe descartar historial: nunca se envía la conversación completa.
    assert resultado["total"] < len(historial)
    exigir_rendimiento("recuperación en conversación extensa", segundos, umbral=0.5)


# ---------------------------------------------------------------------------
# 4. Manuscritos largos
# ---------------------------------------------------------------------------


def _manuscrito_largo(capitulos: int, escenas: int) -> list[ExportBook]:
    parrafo = " ".join(f"palabra{i}" for i in range(120))
    books = [
        ExportBook(
            title="Parte I",
            chapters=[
                ExportChapter(
                    title=f"Capítulo {indice}",
                    scenes=[
                        ExportScene(title=f"Escena {indice}-{j}", content=f"{parrafo}.")
                        for j in range(escenas)
                    ],
                )
                for indice in range(capitulos)
            ],
        )
    ]
    return books


def test_manuscrito_largo_se_exporta_a_tiempo() -> None:
    """Exportar un manuscrito extenso a texto plano es rápido y completo."""
    books = _manuscrito_largo(capitulos=40, escenas=20)
    salida: dict[str, str] = {}

    def operacion() -> None:
        salida["texto"] = export_manuscript_txt("Historia larga", books)

    segundos = medir(operacion)
    assert "palabra119" in salida["texto"]
    exigir_rendimiento("exportación de manuscrito largo", segundos, umbral=1.0)


# ---------------------------------------------------------------------------
# 5. Procesamiento de documentos grandes
# ---------------------------------------------------------------------------


def test_procesamiento_de_documento_grande() -> None:
    """Extraer y trocear un documento de texto grande es rápido."""
    parrafo = ("Contenido de referencia del AU con varias palabras. " * 20).strip()
    documento = ("\n\n".join([parrafo] * 8000)).encode("utf-8")
    resultado: dict[str, int] = {}

    def operacion() -> None:
        extraido = extract_text(documento, "txt")
        fragmentos = chunk_text(extraido.full_text)
        resultado["fragmentos"] = len(fragmentos)

    segundos = medir(operacion)
    assert resultado["fragmentos"] > 0
    exigir_rendimiento("procesamiento de documento grande", segundos, umbral=2.0)


# ---------------------------------------------------------------------------
# 6. Consumo de memoria
# ---------------------------------------------------------------------------


def _memoria_extensa(total: int) -> list[MemoryEntry]:
    ahora = datetime.now(UTC)
    return [
        MemoryEntry(
            id=uuid.uuid4(),
            story_id=uuid.uuid4(),
            conversation_id=None,
            scope="story",
            entry_type="fact",
            status="stable",
            content=f"Dato narrativo confirmado número {indice}.",
            source="user_input",
            author="user",
            approved=True,
            classification_notes=[],
            related_entry_ids=[],
            history=[],
            created_at=ahora,
            updated_at=ahora,
        )
        for indice in range(500)
    ]


def _conversacion() -> Conversation:
    ahora = datetime.now(UTC)
    return Conversation(
        id=uuid.uuid4(),
        story_id=uuid.uuid4(),
        title="Conversación extensa",
        status="active",
        summary=None,
        summary_version=0,
        summarized_through_sequence=0,
        created_at=ahora,
        updated_at=ahora,
        last_activity_at=ahora,
    )


def test_consumo_de_memoria_al_construir_contexto() -> None:
    """Construir contexto con mucha memoria no dispara el consumo de memoria."""
    entradas = _memoria_extensa(500)
    historial = _historial_extenso(3000)

    tracemalloc.start()
    build_system_prompt(
        story_settings=None,
        shared_entries=entradas,
        conversation_entries=[],
        conversation=_conversacion(),
        extra_system_prompt=None,
        context_limit=8000,
        reserved_tokens=500,
    )
    build_messages(
        system_prompt="Eres un asistente narrativo.",
        history=historial,
        user_content="Continúa.",
        context_limit=8000,
        max_tokens=1000,
    )
    _actual, pico = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    pico_mb = pico / (1024 * 1024)
    if pico_mb > 64.0:
        mensaje = f"construcción de contexto: pico de {pico_mb:.1f} MB (umbral 64 MB)"
        if os.environ.get("OPENBUM_PERF_STRICT") == "1":
            pytest.fail(mensaje)
        pytest.skip(f"Entorno por debajo del umbral ({mensaje})")


# ---------------------------------------------------------------------------
# 7. Respuesta bajo límites de hardware
# ---------------------------------------------------------------------------


def test_respuesta_bajo_limites_de_hardware() -> None:
    """El camino puro más pesado sigue respondiendo con un umbral holgado."""
    entradas = _memoria_extensa(300)
    historial = _historial_extenso(4000)

    def operacion() -> None:
        build_system_prompt(
            story_settings=None,
            shared_entries=entradas,
            conversation_entries=[],
            conversation=_conversacion(),
            extra_system_prompt=None,
            context_limit=4000,
            reserved_tokens=500,
        )
        build_messages(
            system_prompt="Eres un asistente narrativo.",
            history=historial,
            user_content="Continúa la escena.",
            context_limit=4000,
            max_tokens=800,
        )

    segundos = medir(operacion)
    exigir_rendimiento("respuesta bajo límites de hardware", segundos, umbral=2.0)


# ---------------------------------------------------------------------------
# 8. Modelos lentos o indisponibles
# ---------------------------------------------------------------------------


class _AdaptadorLento:
    """Adaptador que agota el tiempo de espera tras un retardo observable."""

    def __init__(self, *, retardo: float = 0.05) -> None:
        self.retardo = retardo
        self.llamadas = 0

    async def chat(self, request: ChatRequest) -> ChatResult:  # pragma: no cover - siempre falla
        del request
        self.llamadas += 1
        await asyncio.sleep(self.retardo)
        raise AdapterTimeoutError("el proveedor no responde")

    def stream(self, request: ChatRequest) -> AsyncIterator[ChatChunk]:  # pragma: no cover
        raise AssertionError("stream no se usa en esta prueba")

    async def list_models(self) -> list[object]:  # pragma: no cover - no usado
        return []


class _AdaptadorIndisponible:
    """Adaptador que simula un proveedor caído (error transitorio siempre)."""

    def __init__(self) -> None:
        self.llamadas = 0

    async def chat(self, request: ChatRequest) -> ChatResult:  # pragma: no cover - siempre falla
        del request
        self.llamadas += 1
        raise AdapterConnectionError("conexión rechazada")

    def stream(self, request: ChatRequest) -> AsyncIterator[ChatChunk]:  # pragma: no cover
        raise AssertionError("stream no se usa en esta prueba")

    async def list_models(self) -> list[object]:  # pragma: no cover - no usado
        return []


def _modelo_local() -> ResolvedModel:
    connection = ModelConnection(
        name=f"conn-{uuid.uuid4().hex[:8]}",
        provider="openai_compatible",
        base_url="http://127.0.0.1:11434",
        is_local=True,
        enabled=True,
        remote_consent_granted=False,
    )
    entry = ModelRegistryEntry(
        connection_id=uuid.uuid4(),
        model_name="llama3",
        display_name="Llama 3",
        context_window=None,
        enabled=True,
    )
    return ResolvedModel.from_records(entry, connection)


async def test_modelo_lento_falla_con_tiempo_acotado(monkeypatch) -> None:
    """Un proveedor lento falla de forma acotada con un error normalizado."""
    adaptador = _AdaptadorLento()
    monkeypatch.setattr(gateway_module, "build_adapter", lambda config: adaptador)
    gateway = AiGateway(Settings(ai_max_retries=1, ai_retry_base_delay=0.0))

    inicio = time.perf_counter()
    with pytest.raises(ModelTimeoutError):
        await gateway.chat(_modelo_local(), [ChatMessage(role="user", content="hola")])
    transcurrido = time.perf_counter() - inicio

    # Dos intentos con retardo cero: el fallo no debe quedarse esperando.
    assert adaptador.llamadas == 2
    exigir_rendimiento("modelo lento", transcurrido, umbral=1.0)


async def test_modelo_indisponible_reintenta_un_numero_acotado(monkeypatch) -> None:
    """Un proveedor caído reintenta un número acotado y luego falla."""
    adaptador = _AdaptadorIndisponible()
    monkeypatch.setattr(gateway_module, "build_adapter", lambda config: adaptador)
    gateway = AiGateway(Settings(ai_max_retries=3, ai_retry_base_delay=0.0))

    with pytest.raises(ModelUnavailableError):
        await gateway.chat(_modelo_local(), [ChatMessage(role="user", content="hola")])

    assert adaptador.llamadas == 4


# ---------------------------------------------------------------------------
# 2. Tiempo de carga de Historias (requiere PostgreSQL)
# ---------------------------------------------------------------------------


def _node_payload(node_url: str) -> dict[str, object]:
    url = make_url(node_url)
    return {
        "name": f"nodo-perf-{uuid.uuid4().hex[:8]}",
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


@pytest.mark.integration
def test_tiempo_de_carga_de_historias(storage_urls, storage_client) -> None:
    """Listar Historias responde con un umbral holgado."""
    _, node_url = storage_urls
    created = storage_client.post(
        f"{_API}/nodes",
        json=_node_payload(node_url),
        headers={"Idempotency-Key": str(uuid.uuid4())},
    )
    assert created.status_code == 201, created.text
    node = created.json()
    setup = storage_client.post(f"{_API}/nodes/{node['id']}/setup")
    assert setup.status_code == 200, setup.text

    story = storage_client.post(
        f"{_API}/stories",
        json={"title": "Historia de rendimiento", "language": "es", "node_id": node["id"]},
        headers={"Idempotency-Key": str(uuid.uuid4())},
    )
    assert story.status_code == 201, story.text

    def operacion() -> None:
        respuesta = storage_client.get(f"{_API}/stories")
        assert respuesta.status_code == 200, respuesta.text

    segundos = medir(operacion)
    exigir_rendimiento("carga de Historias", segundos, umbral=2.0)
