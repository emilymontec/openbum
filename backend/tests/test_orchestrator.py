"""Pruebas puras del orquestador multiagente (Fase 8, ADR-0020).

No usan base de datos: ``run_orchestration`` se ejerce con un Gateway de prueba
(``FakeGateway``) que implementa el protocolo ``ChatCapable`` devolviendo
respuestas guionizadas, igual que ``test_manuscript_service.py`` evita la base de
datos para el servicio de manuscritos.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any

from app.database.control_db.models import ModelConnection
from app.modules.ai.gateway import ResolvedModel
from app.modules.ai.orchestrator import (
    AgentRole,
    classify_task_type,
    merge_writing_profile,
    parse_review_verdict,
    render_profile_block,
    run_orchestration,
)
from app.modules.ai.types import ChatMessage, ChatResult


def _make_model(name: str) -> ResolvedModel:
    return ResolvedModel(
        model_id=uuid.uuid4(),
        model_name=name,
        display_name=name,
        connection_id=uuid.uuid4(),
        provider="openai_compatible",
        is_local=False,
        enabled=True,
        context_window=None,
        capabilities={},
        connection=ModelConnection(),
    )


@dataclass
class FakeGateway:
    """Doble de prueba de ``ChatCapable``: una respuesta guionizada por llamada."""

    scripted_contents: list[str]
    calls: list[tuple[AgentRole | None, list[ChatMessage]]] = field(default_factory=list)

    async def chat(
        self,
        model: ResolvedModel,
        messages: list[ChatMessage],
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
        extra: dict[str, Any] | None = None,
    ) -> ChatResult:
        self.calls.append((None, messages))
        content = self.scripted_contents[len(self.calls) - 1]
        return ChatResult(content=content, model=model.model_name, provider=model.provider)


# --- merge_writing_profile -------------------------------------------------


def test_merge_writing_profile_capa_posterior_sobrescribe() -> None:
    merged = merge_writing_profile(
        global_profile={"tone": "sombrío", "pacing": "lento"},
        story_overrides={"tone": "esperanzador"},
        conversation_override=None,
    )
    assert merged == {"tone": "esperanzador", "pacing": "lento"}


def test_merge_writing_profile_capa_vacia_no_borra_lo_heredado() -> None:
    merged = merge_writing_profile(
        global_profile={"tone": "sombrío"},
        story_overrides={},
        conversation_override={"tone": "", "pacing": "ágil"},
    )
    # Una cadena vacía no cuenta como "define el campo": no borra lo heredado.
    assert merged == {"tone": "sombrío", "pacing": "ágil"}


def test_merge_writing_profile_sin_capas_es_vacio() -> None:
    merged = merge_writing_profile(
        global_profile=None, story_overrides=None, conversation_override=None
    )
    assert merged == {}


# --- render_profile_block ---------------------------------------------------


def test_render_profile_block_vacio_es_none() -> None:
    assert render_profile_block({}) is None


def test_render_profile_block_incluye_solo_campos_presentes() -> None:
    block = render_profile_block({"tone": "sombrío", "pacing": "lento"})
    assert block is not None
    assert "Tono: sombrío" in block
    assert "Ritmo: lento" in block
    assert "Punto de vista" not in block


# --- parse_review_verdict ----------------------------------------------------


def test_parse_review_verdict_aceptable() -> None:
    accepted, observations = parse_review_verdict("ACEPTABLE\nTodo coherente.")
    assert accepted is True
    assert observations == "Todo coherente."


def test_parse_review_verdict_requiere_cambios() -> None:
    accepted, observations = parse_review_verdict(
        "REQUIERE_CAMBIOS\nEl personaje llama a su hermana por un nombre equivocado."
    )
    assert accepted is False
    assert "nombre equivocado" in observations


def test_parse_review_verdict_sin_marcador_se_acepta_por_defecto() -> None:
    accepted, observations = parse_review_verdict("Me parece una escena sólida.")
    assert accepted is True
    assert observations == "Me parece una escena sólida."


# --- run_orchestration --------------------------------------------------------


async def test_run_orchestration_sin_razonamiento_ni_revision() -> None:
    gateway = FakeGateway(scripted_contents=["Escena redactada."])
    writing_model = _make_model("writer-1")

    result = await run_orchestration(
        gateway,
        reasoning_model=None,
        writing_model=writing_model,
        review_model=None,
        enable_review=False,
        max_review_iterations=2,
        base_system_prompt="Instrucciones base.",
        profile_block=None,
        user_content="Escribe la escena de la despedida.",
    )

    assert result.final_content == "Escena redactada."
    assert result.agents_used == ["writing"]
    assert result.review_iterations == 0
    assert result.accepted is None
    assert len(gateway.calls) == 1


async def test_run_orchestration_pipeline_completo_sin_necesitar_cambios() -> None:
    gateway = FakeGateway(
        scripted_contents=[
            "Instrucciones de razonamiento: mantener el tono melancólico.",
            "Borrador de la escena.",
            "ACEPTABLE\nLa escena respeta la continuidad.",
        ]
    )
    reasoning_model = _make_model("reasoner-1")
    writing_model = _make_model("writer-1")
    review_model = _make_model("reviewer-1")

    result = await run_orchestration(
        gateway,
        reasoning_model=reasoning_model,
        writing_model=writing_model,
        review_model=review_model,
        enable_review=True,
        max_review_iterations=2,
        base_system_prompt="Instrucciones base.",
        profile_block="Preferencias de estilo para esta escritura:\n- Tono: melancólico",
        user_content="Escribe la escena del reencuentro.",
    )

    assert result.agents_used == ["reasoning", "writing", "review"]
    assert result.final_content == "Borrador de la escena."
    assert result.review_iterations == 1
    assert result.accepted is True
    assert len(gateway.calls) == 3


async def test_run_orchestration_itera_hasta_aceptar() -> None:
    gateway = FakeGateway(
        scripted_contents=[
            "Primer borrador.",
            "REQUIERE_CAMBIOS\nFalta mencionar la cicatriz del personaje.",
            "Segundo borrador, ya con la cicatriz.",
            "ACEPTABLE\nAhora sí es coherente.",
        ]
    )
    writing_model = _make_model("writer-1")
    review_model = _make_model("reviewer-1")

    result = await run_orchestration(
        gateway,
        reasoning_model=None,
        writing_model=writing_model,
        review_model=review_model,
        enable_review=True,
        max_review_iterations=3,
        base_system_prompt="Instrucciones base.",
        profile_block=None,
        user_content="Escribe la escena del combate.",
    )

    assert result.final_content == "Segundo borrador, ya con la cicatriz."
    assert result.review_iterations == 2
    assert result.accepted is True
    assert result.agents_used == ["writing", "review", "writing", "review"]


async def test_run_orchestration_nunca_excede_el_limite_de_iteraciones() -> None:
    # El modelo de revisión nunca da por aceptable el borrador: el bucle debe
    # detenerse de todos modos al alcanzar max_review_iterations, nunca antes
    # devolver un error ni seguir iterando sin límite.
    gateway = FakeGateway(
        scripted_contents=[
            "Borrador 1.",
            "REQUIERE_CAMBIOS\nObservación 1.",
            "Borrador 2.",
            "REQUIERE_CAMBIOS\nObservación 2.",
        ]
    )
    writing_model = _make_model("writer-1")
    review_model = _make_model("reviewer-1")

    result = await run_orchestration(
        gateway,
        reasoning_model=None,
        writing_model=writing_model,
        review_model=review_model,
        enable_review=True,
        max_review_iterations=2,
        base_system_prompt="Instrucciones base.",
        profile_block=None,
        user_content="Escribe la escena final.",
    )

    assert result.review_iterations == 2
    assert result.accepted is False
    assert result.final_content == "Borrador 2."
    assert len(gateway.calls) == 4


# ---------------------------------------------------------------------------
# classify_task_type (Fase 8.1)
# ---------------------------------------------------------------------------


def test_classify_task_type_detecta_continuacion() -> None:
    assert classify_task_type("Continúa la escena desde donde quedó Ana.") == "continuation"


def test_classify_task_type_detecta_reescritura() -> None:
    assert classify_task_type("Reescribe este párrafo con más tensión.") == "rewrite"


def test_classify_task_type_detecta_correccion() -> None:
    assert classify_task_type("Corrige la ortografía de este fragmento.") == "correction"


def test_classify_task_type_detecta_analisis_de_personaje() -> None:
    assert classify_task_type("Analiza a Clara en esta escena.") == "character_analysis"


def test_classify_task_type_detecta_analisis_de_relacion() -> None:
    assert (
        classify_task_type("¿Cómo es la relación entre Marco y Elena?") == "relationship_analysis"
    )


def test_classify_task_type_detecta_resumen() -> None:
    assert classify_task_type("Resume lo ocurrido en este capítulo.") == "summary"


def test_classify_task_type_detecta_revision_de_continuidad() -> None:
    assert classify_task_type("Revisa la continuidad de este capítulo.") == "continuity_review"


def test_classify_task_type_detecta_consulta_de_memoria() -> None:
    assert classify_task_type("¿Qué sabemos de la ciudad de Valdor?") == "memory_query"


def test_classify_task_type_detecta_propuesta_de_memoria() -> None:
    assert classify_task_type("Anota que Clara ahora vive en Valdor.") == "memory_update_proposal"


def test_classify_task_type_por_defecto_es_escritura_de_escena() -> None:
    assert classify_task_type("Clara entra en la taberna y pide un café.") == "scene_writing"


def test_classify_task_type_contenido_vacio_es_general() -> None:
    assert classify_task_type("   ") == "general"


# --- run_orchestration: gestión de fallos parciales (Fase 8.1) --------------


@dataclass
class FlakyGateway:
    """Doble de prueba que falla en llamadas concretas (por índice, 0-based)."""

    scripted_contents: list[str]
    fail_at: set[int]
    calls: list[list[ChatMessage]] = field(default_factory=list)

    async def chat(
        self,
        model: ResolvedModel,
        messages: list[ChatMessage],
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
        extra: dict[str, Any] | None = None,
    ) -> ChatResult:
        call_index = len(self.calls)
        self.calls.append(messages)
        if call_index in self.fail_at:
            raise RuntimeError("el proveedor no respondió")
        content = self.scripted_contents[call_index]
        return ChatResult(content=content, model=model.model_name, provider=model.provider)


async def test_run_orchestration_continua_sin_razonamiento_si_falla() -> None:
    # Llamada 0 (razonamiento) falla; llamada 1 (escritura) funciona.
    gateway = FlakyGateway(scripted_contents=["", "Escena redactada sin plan previo."], fail_at={0})
    reasoning_model = _make_model("reasoner-1")
    writing_model = _make_model("writer-1")

    result = await run_orchestration(
        gateway,
        reasoning_model=reasoning_model,
        writing_model=writing_model,
        review_model=None,
        enable_review=False,
        max_review_iterations=2,
        base_system_prompt="Instrucciones base.",
        profile_block=None,
        user_content="Escribe la escena de la despedida.",
    )

    assert result.agents_used == ["writing"]
    assert result.final_content == "Escena redactada sin plan previo."
    assert len(result.warnings) == 1
    assert "Razonamiento" in result.warnings[0]
    # La escritura recibió la solicitud original, no instrucciones de razonamiento.
    assert gateway.calls[1][-1].content == "Escribe la escena de la despedida."


async def test_run_orchestration_devuelve_borrador_si_falla_la_revision() -> None:
    # Llamada 0 (escritura) funciona; llamada 1 (revisión) falla.
    gateway = FlakyGateway(scripted_contents=["Borrador único.", ""], fail_at={1})
    writing_model = _make_model("writer-1")
    review_model = _make_model("reviewer-1")

    result = await run_orchestration(
        gateway,
        reasoning_model=None,
        writing_model=writing_model,
        review_model=review_model,
        enable_review=True,
        max_review_iterations=2,
        base_system_prompt="Instrucciones base.",
        profile_block=None,
        user_content="Escribe la escena del combate.",
    )

    assert result.final_content == "Borrador único."
    assert result.accepted is None
    assert len(result.warnings) == 1
    assert "Revisión" in result.warnings[0]


async def test_run_orchestration_devuelve_borrador_previo_si_falla_la_reescritura() -> None:
    # 0: escritura ok, 1: revisión pide cambios, 2: reescritura falla.
    gateway = FlakyGateway(
        scripted_contents=[
            "Primer borrador.",
            "REQUIERE_CAMBIOS\nFalta tensión.",
            "",
        ],
        fail_at={2},
    )
    writing_model = _make_model("writer-1")
    review_model = _make_model("reviewer-1")

    result = await run_orchestration(
        gateway,
        reasoning_model=None,
        writing_model=writing_model,
        review_model=review_model,
        enable_review=True,
        max_review_iterations=3,
        base_system_prompt="Instrucciones base.",
        profile_block=None,
        user_content="Escribe la escena del combate.",
    )

    assert result.final_content == "Primer borrador."
    assert result.accepted is None
    assert len(result.warnings) == 1
    assert "Escritura" in result.warnings[0]
