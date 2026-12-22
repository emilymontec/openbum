"""Orquestación multiagente (Fase 8, ADR-0020).

Coordina hasta tres agentes —razonamiento, escritura y revisión— sobre el mismo
AI Gateway de la Fase 3, sin acoplarse a ningún proveedor concreto. No decide por
sí solo qué modelo usa cada función (eso lo resuelve la capa de aplicación, a
partir de ``story_settings.ai_config`` o de lo indicado explícitamente en la
solicitud): este módulo solo ejecuta el pipeline y nunca itera sin límite.

Las funciones puras (``merge_writing_profile``, ``render_profile_block``,
``parse_review_verdict``) no tocan base de datos ni red: se pueden probar
directamente. ``run_orchestration`` es la única función asíncrona y depende de un
``ChatCapable`` (típicamente :class:`app.modules.ai.gateway.AiGateway`), nunca de
SQLAlchemy ni de un proveedor concreto.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

from app.modules.ai.gateway import ResolvedModel
from app.modules.ai.types import ChatMessage, ChatResult, ChatUsage

AgentRole = Literal["reasoning", "writing", "review"]
OrchestrationMode = Literal["manual", "auto"]

#: Tipos de tarea reconocidos (Fase 8.1 y Fase 7.1): las mismas categorías que
#: las herramientas narrativas del chat (``app.api.services.narrative_tools_service``),
#: para que "qué tipo de tarea es esto" signifique lo mismo en ambas fases.
TaskType = Literal[
    "scene_writing",
    "continuation",
    "rewrite",
    "correction",
    "character_analysis",
    "relationship_analysis",
    "dialogue_analysis",
    "narrative_planning",
    "summary",
    "continuity_review",
    "alternative_comparison",
    "memory_query",
    "memory_update_proposal",
    "general",
]

#: Etiquetas legibles de cada tipo de tarea, para mostrar en la interfaz.
TASK_TYPE_LABELS: dict[TaskType, str] = {
    "scene_writing": "Escritura de escena",
    "continuation": "Continuación",
    "rewrite": "Reescritura",
    "correction": "Corrección",
    "character_analysis": "Análisis de personajes",
    "relationship_analysis": "Análisis de relaciones",
    "dialogue_analysis": "Análisis de diálogos",
    "narrative_planning": "Planificación narrativa",
    "summary": "Resumen",
    "continuity_review": "Revisión de continuidad",
    "alternative_comparison": "Comparación de alternativas",
    "memory_query": "Consulta de memoria",
    "memory_update_proposal": "Propuesta de actualización de memoria",
    "general": "Solicitud general",
}

#: Palabras clave por tipo de tarea, en orden de prioridad: la primera que
#: coincide con el contenido (en minúsculas) gana. Es una heurística local,
#: igual que ``memory_service.detect_contradictions`` o la detección híbrida
#: de Historias (Fase 2): no es NLU real, es una clasificación barata y
#: explicable que el Agente de Razonamiento puede refinar después si está
#: habilitado, nunca una decisión que se le oculte al usuario.
_TASK_TYPE_KEYWORDS: tuple[tuple[TaskType, tuple[str, ...]], ...] = (
    (
        "memory_update_proposal",
        ("actualiza la memoria", "anota que", "recuerda que", "guarda en memoria"),
    ),
    (
        "memory_query",
        ("qué sabemos de", "qué recordamos de", "consulta la memoria", "recuerdas"),
    ),
    (
        "continuity_review",
        ("revisa la continuidad", "hay alguna contradicción", "cuadra con lo anterior"),
    ),
    (
        "alternative_comparison",
        ("compara estas alternativas", "qué opción es mejor", "compara ambas versiones"),
    ),
    (
        "dialogue_analysis",
        ("analiza el diálogo", "analiza esta conversación entre", "suena natural este diálogo"),
    ),
    (
        "relationship_analysis",
        ("analiza la relación", "cómo es la relación entre", "la dinámica entre"),
    ),
    (
        "character_analysis",
        ("analiza a", "analiza el personaje", "psicología de", "perfil de personaje"),
    ),
    (
        "narrative_planning",
        ("planifica", "planificación", "esquema de la trama", "estructura la historia"),
    ),
    ("summary", ("resume", "haz un resumen", "resumen de")),
    ("correction", ("corrige", "corrección", "revisa la ortografía", "arregla la gramática")),
    ("rewrite", ("reescribe", "reescritura", "redacta de nuevo", "mejora este texto")),
    ("continuation", ("continúa", "continua la escena", "sigue la historia", "qué pasa después")),
)


def classify_task_type(content: str) -> TaskType:
    """Clasifica heurísticamente el tipo de tarea de una solicitud (Fase 8.1).

    Solo se invoca cuando el usuario elige el modo ``auto`` del orquestador:
    en modo ``manual`` el usuario ya decide explícitamente qué agentes usar, y
    forzar aquí una clasificación no aportaría nada (RF-08: "no debe imponerse
    una cadena multiagente"). El resultado es informativo —se muestra en la
    respuesta para que el usuario entienda qué detectó el sistema— y nunca
    cambia por sí solo qué agentes están habilitados: eso lo sigue decidiendo
    ``enable_reasoning``/``enable_review`` o ``story_settings.ai_config``.
    """
    lowered = " ".join(content.lower().split())
    for task_type, keywords in _TASK_TYPE_KEYWORDS:
        if any(keyword in lowered for keyword in keywords):
            return task_type
    return "scene_writing" if lowered else "general"

#: Orden de fusión de un perfil de escritura (ADR-0020): cada capa solo
#: sobrescribe los campos que define; ninguna mezcla memoria narrativa.
_PROFILE_FIELDS = (
    "tone",
    "point_of_view",
    "verb_tense",
    "pacing",
    "detail_level",
    "dialogue_style",
    "emotional_intensity",
    "length_preference",
)

#: Etiquetas legibles para renderizar el bloque de perfil en el system prompt.
_PROFILE_LABELS: dict[str, str] = {
    "tone": "Tono",
    "point_of_view": "Punto de vista",
    "verb_tense": "Tiempo verbal",
    "pacing": "Ritmo",
    "detail_level": "Nivel de detalle",
    "dialogue_style": "Estilo de diálogo",
    "emotional_intensity": "Intensidad emocional",
    "length_preference": "Extensión preferida",
}

REASONING_PREAMBLE = (
    "Eres el Agente de Razonamiento. No redactes la escena: analiza la solicitud, "
    "consulta el contexto narrativo que se te entrega, identifica restricciones y "
    "posibles contradicciones, y prepara instrucciones claras y concretas para el "
    "Agente de Escritura. Señala explícitamente cualquier incertidumbre o dato que "
    "falte; nunca inventes hechos para rellenar vacíos."
)

WRITING_PREAMBLE = (
    "Eres el Agente de Escritura. Redacta el resultado solicitado respetando las "
    "voces, personalidades, relaciones y continuidad establecidas en el contexto. "
    "Si recibes instrucciones de un Agente de Razonamiento o observaciones de un "
    "Agente de Revisión, aplícalas sin desviarte de la intención original."
)

REVIEW_PREAMBLE = (
    "Eres el Agente de Revisión. Evalúa el borrador entregado por continuidad, "
    "cumplimiento de las instrucciones y coherencia con el contexto narrativo. "
    "Responde EMPEZANDO la primera línea con exactamente una de estas dos palabras: "
    "ACEPTABLE o REQUIERE_CAMBIOS. Si escribes REQUIERE_CAMBIOS, en las líneas "
    "siguientes da observaciones concretas y accionables (no reescribas tú el "
    "texto). No pidas cambios que no sean necesarios."
)

_ACCEPT_MARKER = "ACEPTABLE"
_REJECT_MARKER = "REQUIERE_CAMBIOS"


def merge_writing_profile(
    *,
    global_profile: dict[str, str] | None,
    story_overrides: dict[str, str] | None,
    conversation_override: dict[str, str] | None,
) -> dict[str, str]:
    """Fusiona las tres capas de un perfil de escritura (ADR-0020).

    Orden: global < Historia < conversación (temporal, nunca persistida). Cada
    capa solo sobrescribe los campos que define; un valor ``None`` o ausente no
    borra lo heredado de una capa anterior.
    """
    merged: dict[str, str] = {}
    for layer in (global_profile, story_overrides, conversation_override):
        if not layer:
            continue
        for field_name in _PROFILE_FIELDS:
            value = layer.get(field_name)
            if value:
                merged[field_name] = value
    return merged


def render_profile_block(profile: dict[str, str]) -> str | None:
    """Convierte un perfil fusionado en un bloque de instrucciones, o ``None``."""
    lines = [
        f"- {_PROFILE_LABELS[name]}: {profile[name]}" for name in _PROFILE_FIELDS if name in profile
    ]
    if not lines:
        return None
    return "Preferencias de estilo para esta escritura:\n" + "\n".join(lines)


def parse_review_verdict(text: str) -> tuple[bool, str]:
    """Analiza el veredicto del Agente de Revisión (ADR-0020).

    Busca el marcador en la primera línea no vacía. Si no hay un marcador
    reconocible, se trata como aceptado por defecto: es preferible devolver el
    último borrador a bloquear la respuesta por un formato inesperado del modelo.
    """
    lines = text.strip().splitlines()
    first_line = lines[0].strip().upper() if lines else ""
    rest = "\n".join(lines[1:]).strip() if len(lines) > 1 else ""

    if first_line.startswith(_REJECT_MARKER):
        return False, rest or text.strip()
    if first_line.startswith(_ACCEPT_MARKER):
        return True, rest
    return True, text.strip()


@dataclass(slots=True)
class AgentStepResult:
    """Un paso del pipeline ejecutado por un agente concreto."""

    role: AgentRole
    model: ResolvedModel
    content: str
    usage: ChatUsage | None = None


@dataclass(slots=True)
class OrchestrationResult:
    """Resultado completo de una orquestación multiagente."""

    final_content: str
    steps: list[AgentStepResult] = field(default_factory=list)
    review_iterations: int = 0
    accepted: bool | None = None
    #: Fallos parciales ya gestionados (8.1): un paso opcional (razonamiento o
    #: revisión) que falló y del que la orquestación se recuperó en lugar de
    #: interrumpirse por completo. Vacío cuando todo salió bien. Cada entrada
    #: es un mensaje en español listo para mostrar al usuario.
    warnings: list[str] = field(default_factory=list)

    @property
    def agents_used(self) -> list[AgentRole]:
        """Qué agentes intervinieron, en orden, sin duplicar roles consecutivos."""
        return [step.role for step in self.steps]


class ChatCapable(Protocol):
    """Lo único que el orquestador necesita de un Gateway: generar una respuesta.

    Desacopla este módulo de :class:`app.modules.ai.gateway.AiGateway` para que
    las pruebas puedan usar un doble de prueba sin construir un Gateway real.
    """

    async def chat(
        self,
        model: ResolvedModel,
        messages: list[ChatMessage],
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
        extra: dict[str, Any] | None = None,
    ) -> ChatResult: ...


async def run_agent_step(
    gateway: ChatCapable,
    model: ResolvedModel,
    *,
    role: AgentRole,
    system_prompt: str,
    user_content: str,
    history: list[ChatMessage] | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
) -> AgentStepResult:
    """Ejecuta un único paso de agente a través del Gateway.

    ``history`` son los turnos previos de la conversación ya recortados al
    presupuesto de contexto (la capa de aplicación decide ese recorte, igual que
    en ``/ai/chat``); se insertan entre el system prompt y el turno actual para
    que cada agente responda con continuidad, no como un intercambio aislado.
    """
    messages = [
        ChatMessage(role="system", content=system_prompt),
        *(history or []),
        ChatMessage(role="user", content=user_content),
    ]
    result = await gateway.chat(model, messages, temperature=temperature, max_tokens=max_tokens)
    return AgentStepResult(role=role, model=model, content=result.content, usage=result.usage)


async def run_orchestration(
    gateway: ChatCapable,
    *,
    reasoning_model: ResolvedModel | None,
    writing_model: ResolvedModel,
    review_model: ResolvedModel | None,
    enable_review: bool,
    max_review_iterations: int,
    base_system_prompt: str,
    profile_block: str | None,
    user_content: str,
    history: list[ChatMessage] | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
) -> OrchestrationResult:
    """Ejecuta razonamiento (opcional) → escritura → revisión (opcional, acotada).

    ``writing_model`` es obligatorio: sin él no hay nada que orquestar. Si el
    propio paso de escritura falla, no hay ningún borrador que ofrecer y la
    excepción se propaga tal cual (no hay fallo "parcial" posible ahí).
    ``reasoning_model``/``review_model`` en ``None`` omiten ese paso (permite, por
    ejemplo, una colaboración solo de escritura+revisión).

    Gestión de fallos parciales (8.1): el razonamiento y la revisión son pasos
    opcionales que mejoran el resultado pero no lo producen; si el Gateway
    falla en cualquiera de ellos (modelo caído, proveedor sin cuota, timeout),
    la orquestación no se interrumpe por completo. En su lugar:
    - si falla el razonamiento, se continúa a escritura con la solicitud
      original, sin instrucciones de razonamiento;
    - si falla la revisión (o la reescritura posterior a una revisión), se
      detiene el bucle y se devuelve el último borrador válido, con
      ``accepted=None`` (no se pudo confirmar si cumple lo pedido).
    En ambos casos se añade un mensaje a ``OrchestrationResult.warnings`` para
    que la interfaz informe al usuario de qué no se pudo completar, en vez de
    aparentar silenciosamente que todo funcionó (RF-09: no ocultar fallos).

    La revisión nunca itera más de ``max_review_iterations`` veces, se acepte o
    no el último borrador (RF-08.1: "evitar ciclos de revisión infinitos").
    ``history`` son los turnos previos ya recortados al presupuesto de
    contexto (ver ``run_agent_step``); se reutilizan tal cual en cada paso.
    """
    steps: list[AgentStepResult] = []
    warnings: list[str] = []
    system_blocks = [base_system_prompt]
    if profile_block:
        system_blocks.append(profile_block)
    base_prompt = "\n\n".join(system_blocks)

    writing_input = user_content
    if reasoning_model is not None:
        reasoning_prompt = f"{base_prompt}\n\n{REASONING_PREAMBLE}"
        try:
            reasoning_step = await run_agent_step(
                gateway,
                reasoning_model,
                role="reasoning",
                system_prompt=reasoning_prompt,
                user_content=user_content,
                history=history,
                temperature=temperature,
                max_tokens=max_tokens,
            )
        except Exception as exc:
            warnings.append(
                "El Agente de Razonamiento no respondió "
                f"({exc}); se continuó directamente con la escritura."
            )
        else:
            steps.append(reasoning_step)
            writing_input = (
                f"Solicitud original:\n{user_content}\n\n"
                f"Instrucciones del Agente de Razonamiento:\n{reasoning_step.content}"
            )

    writing_prompt = f"{base_prompt}\n\n{WRITING_PREAMBLE}"
    writing_step = await run_agent_step(
        gateway,
        writing_model,
        role="writing",
        system_prompt=writing_prompt,
        user_content=writing_input,
        history=history,
        temperature=temperature,
        max_tokens=max_tokens,
    )
    steps.append(writing_step)
    draft = writing_step.content

    if not enable_review or review_model is None or max_review_iterations <= 0:
        return OrchestrationResult(
            final_content=draft,
            steps=steps,
            review_iterations=0,
            accepted=None,
            warnings=warnings,
        )

    accepted: bool | None = False
    iterations = 0
    review_prompt = f"{base_prompt}\n\n{REVIEW_PREAMBLE}"
    while iterations < max_review_iterations:
        iterations += 1
        try:
            review_step = await run_agent_step(
                gateway,
                review_model,
                role="review",
                system_prompt=review_prompt,
                user_content=f"Borrador a revisar:\n{draft}",
                history=history,
                temperature=temperature,
                max_tokens=max_tokens,
            )
        except Exception as exc:
            warnings.append(
                "El Agente de Revisión no respondió "
                f"({exc}); se devolvió el último borrador sin revisar."
            )
            accepted = None
            break
        steps.append(review_step)
        accepted, observations = parse_review_verdict(review_step.content)
        if accepted or iterations >= max_review_iterations:
            break

        revision_input = (
            f"Solicitud original:\n{user_content}\n\n"
            f"Borrador anterior:\n{draft}\n\n"
            f"Observaciones del Agente de Revisión (corrígelas sin reescribir "
            f"desde cero lo que ya funciona):\n{observations}"
        )
        try:
            writing_step = await run_agent_step(
                gateway,
                writing_model,
                role="writing",
                system_prompt=writing_prompt,
                user_content=revision_input,
                history=history,
                temperature=temperature,
                max_tokens=max_tokens,
            )
        except Exception as exc:
            warnings.append(
                "El Agente de Escritura no pudo aplicar las observaciones de la "
                f"revisión ({exc}); se devolvió el borrador previo a ese intento."
            )
            accepted = None
            break
        steps.append(writing_step)
        draft = writing_step.content

    return OrchestrationResult(
        final_content=draft,
        steps=steps,
        review_iterations=iterations,
        accepted=accepted,
        warnings=warnings,
    )


__all__ = [
    "REASONING_PREAMBLE",
    "REVIEW_PREAMBLE",
    "TASK_TYPE_LABELS",
    "WRITING_PREAMBLE",
    "AgentRole",
    "AgentStepResult",
    "ChatCapable",
    "OrchestrationMode",
    "OrchestrationResult",
    "TaskType",
    "classify_task_type",
    "merge_writing_profile",
    "parse_review_verdict",
    "render_profile_block",
    "run_agent_step",
    "run_orchestration",
]
