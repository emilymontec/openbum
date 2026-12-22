"""Pruebas del Mejorador de prompts (Fase 7.2).

Igual que ``test_orchestrator.py``, se ejerce con un Gateway de prueba que
devuelve respuestas guionizadas: este módulo no debe depender de un proveedor
real ni de PostgreSQL.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field

import pytest
from app.api.services import prompt_improver_service
from app.database.control_db.models import ModelConnection
from app.modules.ai.gateway import ResolvedModel
from app.modules.ai.types import ChatMessage, ChatResult


def _make_model() -> ResolvedModel:
    return ResolvedModel(
        model_id=uuid.uuid4(),
        model_name="test-model",
        display_name="Test",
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
    scripted_content: str
    calls: list[list[ChatMessage]] = field(default_factory=list)

    async def chat(
        self,
        model: ResolvedModel,
        messages: list[ChatMessage],
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> ChatResult:
        self.calls.append(messages)
        return ChatResult(content=self.scripted_content, model="test-model", provider="test")


def test_build_system_prompt_sin_contexto() -> None:
    prompt = prompt_improver_service.build_system_prompt(context_mode="none", story_context=None)
    assert "Mejorador de prompts" in prompt
    assert "### Prompt mejorado" in prompt


def test_build_system_prompt_con_contexto_de_historia() -> None:
    prompt = prompt_improver_service.build_system_prompt(
        context_mode="story", story_context="Reglas del AU: es un AU de universidad."
    )
    assert "Contexto de la Historia" in prompt
    assert "universidad" in prompt


def test_build_system_prompt_con_contexto_seleccionado() -> None:
    prompt = prompt_improver_service.build_system_prompt(
        context_mode="selected", story_context="Ficha de personaje X."
    )
    assert "Contexto seleccionado manualmente" in prompt


def test_parse_improvement_response_separa_las_tres_secciones() -> None:
    raw = (
        "### Objetivos y restricciones detectados\n"
        "- Quiere una escena romántica\n"
        "- Debe ser de noche\n\n"
        "### Contradicciones o ambigüedades\n"
        "- No especifica quién inicia la conversación\n\n"
        "### Prompt mejorado\n"
        "Escribe una escena nocturna donde A y B hablan a solas tras la fiesta."
    )
    result = prompt_improver_service.parse_improvement_response(raw)

    assert result.improved_prompt == (
        "Escribe una escena nocturna donde A y B hablan a solas tras la fiesta."
    )
    assert result.requirements == ("Quiere una escena romántica", "Debe ser de noche")
    assert result.contradictions == ("No especifica quién inicia la conversación",)


def test_parse_improvement_response_ninguna_contradiccion_detectada() -> None:
    raw = (
        "### Objetivos y restricciones detectados\n"
        "- Quiere continuar la escena anterior\n\n"
        "### Contradicciones o ambigüedades\n"
        "Ninguna detectada\n\n"
        "### Prompt mejorado\n"
        "Continúa la escena anterior."
    )
    result = prompt_improver_service.parse_improvement_response(raw)
    assert result.contradictions == ()


def test_parse_improvement_response_formato_no_respetado_usa_texto_completo() -> None:
    raw = "Aquí tienes tu prompt mejorado sin seguir el formato pedido."
    result = prompt_improver_service.parse_improvement_response(raw)
    assert result.improved_prompt == raw
    assert result.requirements == ()
    assert result.contradictions == ()
    assert result.raw_response == raw


@pytest.mark.asyncio
async def test_improve_prompt_usa_el_gateway_y_devuelve_resultado_parseado() -> None:
    gateway = FakeGateway(
        scripted_content=(
            "### Objetivos y restricciones detectados\n"
            "- Escena de reconciliación\n\n"
            "### Contradicciones o ambigüedades\n"
            "Ninguna detectada\n\n"
            "### Prompt mejorado\n"
            "Escribe la escena de reconciliación entre A y B."
        )
    )
    model = _make_model()

    parsed, result = await prompt_improver_service.improve_prompt(
        gateway,
        model,
        request_text="quiero que se reconcilien",
        context_mode="none",
        story_context=None,
    )

    assert parsed.improved_prompt == "Escribe la escena de reconciliación entre A y B."
    assert result.content == gateway.scripted_content
    assert len(gateway.calls) == 1
    sent_messages = gateway.calls[0]
    assert sent_messages[0].role == "system"
    assert sent_messages[1] == ChatMessage(role="user", content="quiero que se reconcilien")
