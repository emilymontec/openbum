"""Mejorador de prompts (Fase 7.2, sección 6.8 de la especificación).

Módulo independiente de la escritura narrativa: su única finalidad es ayudar al
usuario a convertir una petición informal en un prompt más claro y completo,
sin generar por sí solo contenido narrativo y sin cambiar la intención
original. Nunca escribe una escena ni modifica el manuscrito: el resultado es
texto que el usuario decide si envía al chat narrativo (acción explícita y
separada, ver ``POST /ai/chat`` desde el cliente).

El modelo se invoca a través del mismo ``AiGateway`` que el resto del
dominio de IA (Fase 3): este módulo no habla con proveedores directamente.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal, Protocol

from app.modules.ai.gateway import ResolvedModel
from app.modules.ai.types import ChatMessage, ChatResult

#: Modos de contexto del Mejorador de prompts (sección 6.8).
PromptContextMode = Literal["none", "story", "selected"]

#: Instrucción fija del Mejorador: nunca debe generar la escena en sí, solo el
#: prompt mejorado para pedirla después. El formato de salida es fijo y
#: delimitado para poder separar las secciones de forma fiable (``parse_
#: improvement_response``) sin depender de que el modelo use JSON válido.
_BASE_INSTRUCTION = (
    "Eres el Mejorador de prompts de una plataforma de escritura narrativa. No "
    "escribas la escena, el diálogo ni ningún contenido narrativo: tu única tarea "
    "es transformar la petición informal del usuario en un prompt más claro y "
    "completo para pedírselo después al chat narrativo. No cambies la intención "
    "original del usuario ni elimines restricciones que haya mencionado.\n\n"
    "Responde EXACTAMENTE con estas secciones, en este orden, cada una en su "
    "propia línea de encabezado (omite una sección solo si no aplica, pero "
    "mantén siempre '### Prompt mejorado'):\n\n"
    "### Objetivos y restricciones detectados\n"
    "(lista breve de qué pide el usuario y qué restricciones mencionó)\n\n"
    "### Contradicciones o ambigüedades\n"
    "(lista breve, o 'Ninguna detectada')\n\n"
    "### Prompt mejorado\n"
    "(el prompt final, listo para enviarse al chat narrativo)"
)

_REQUIREMENTS_HEADER = "### Objetivos y restricciones detectados"
_CONTRADICTIONS_HEADER = "### Contradicciones o ambigüedades"
_IMPROVED_HEADER = "### Prompt mejorado"

_SECTION_PATTERN = re.compile(
    r"###\s*(Objetivos y restricciones detectados|Contradicciones o ambigüedades|Prompt mejorado)"
    r"\s*\n(.*?)(?=###\s*(?:Objetivos y restricciones detectados|"
    r"Contradicciones o ambigüedades|Prompt mejorado)|\Z)",
    re.IGNORECASE | re.DOTALL,
)

_NONE_DETECTED = {"ninguna detectada", "ninguna", "ninguno", "ninguno detectado", "-"}


@dataclass(frozen=True)
class PromptImprovementResult:
    """Resultado ya separado por secciones de una mejora de prompt."""

    improved_prompt: str
    requirements: tuple[str, ...] = field(default_factory=tuple)
    contradictions: tuple[str, ...] = field(default_factory=tuple)
    #: Texto crudo devuelto por el modelo, por si el formato no se pudo separar
    #: por completo: nunca se descarta información del modelo silenciosamente.
    raw_response: str = ""


def build_system_prompt(
    *, context_mode: PromptContextMode, story_context: str | None
) -> str:
    """Construye el *system prompt* del Mejorador según el modo de contexto.

    - ``"none"``: sin contexto de ninguna Historia, el usuario solo quiere
      mejorar la redacción de su petición.
    - ``"story"``: se añade el contexto ya resuelto de la Historia (reglas del
      AU, memoria pertinente), igual que el que ve el chat narrativo.
    - ``"selected"``: el usuario eligió manualmente qué fragmento de contexto
      incluir (p. ej. una ficha de personaje concreta), en vez de que el
      Context Builder decida automáticamente.
    """
    if context_mode == "none" or not story_context:
        return _BASE_INSTRUCTION
    label = (
        "Contexto de la Historia (reglas del AU y memoria pertinente)"
        if context_mode == "story"
        else "Contexto seleccionado manualmente por el usuario"
    )
    return f"{_BASE_INSTRUCTION}\n\n## {label}\n\n{story_context}"


def _split_lines(text: str) -> tuple[str, ...]:
    lines = [line.strip("-• \t") for line in text.strip().splitlines()]
    return tuple(line for line in lines if line)


def parse_improvement_response(raw: str) -> PromptImprovementResult:
    """Separa la respuesta del modelo en sus secciones fijas.

    Si el modelo no respetó el formato esperado (por ejemplo, un modelo que
    ignora las instrucciones de formato), se trata toda la respuesta como el
    prompt mejorado en bruto: nunca se pierde la respuesta del modelo, solo se
    degrada la separación en secciones.
    """
    matches = {
        match.group(1).strip().lower(): match.group(2).strip()
        for match in _SECTION_PATTERN.finditer(raw)
    }
    improved = matches.get("prompt mejorado")
    if not improved:
        return PromptImprovementResult(improved_prompt=raw.strip(), raw_response=raw)

    requirements_text = matches.get("objetivos y restricciones detectados", "")
    contradictions_text = matches.get("contradicciones o ambigüedades", "")

    contradictions = _split_lines(contradictions_text)
    if len(contradictions) == 1 and contradictions[0].lower() in _NONE_DETECTED:
        contradictions = ()

    return PromptImprovementResult(
        improved_prompt=improved,
        requirements=_split_lines(requirements_text),
        contradictions=contradictions,
        raw_response=raw,
    )


class _ChatCapable(Protocol):
    """Protocolo mínimo que necesita este módulo del ``AiGateway`` (Fase 3)."""

    async def chat(
        self,
        model: ResolvedModel,
        messages: list[ChatMessage],
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> ChatResult: ...


async def improve_prompt(
    gateway: _ChatCapable,
    model: ResolvedModel,
    *,
    request_text: str,
    context_mode: PromptContextMode,
    story_context: str | None,
    temperature: float | None = None,
    max_tokens: int | None = None,
) -> tuple[PromptImprovementResult, ChatResult]:
    """Ejecuta la mejora de un prompt a través del AI Gateway existente.

    No persiste nada: ni mensajes de conversación ni plantillas. Guardar el
    resultado como plantilla reutilizable es una acción explícita y separada
    (``app.database.repositories.prompt_templates``).
    """
    system_prompt = build_system_prompt(context_mode=context_mode, story_context=story_context)
    messages = [
        ChatMessage(role="system", content=system_prompt),
        ChatMessage(role="user", content=request_text),
    ]
    result = await gateway.chat(model, messages, temperature=temperature, max_tokens=max_tokens)
    parsed = parse_improvement_response(result.content)
    return parsed, result


__all__ = [
    "PromptContextMode",
    "PromptImprovementResult",
    "build_system_prompt",
    "improve_prompt",
    "parse_improvement_response",
]
