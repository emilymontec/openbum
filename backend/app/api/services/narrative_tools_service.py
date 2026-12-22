"""Catálogo de herramientas narrativas del chat (Fase 7.1).

Define las 13 categorías de herramientas descritas en la especificación del
producto (sección 6.7 y roadmap Fase 7.1), reutilizando exactamente las mismas
categorías que ``app.modules.ai.orchestrator.TaskType`` (sin ``"general"``, que
es un catch-all sin instrucción especializada propia).

Este módulo es puro: no toca base de datos ni red. Cada :class:`NarrativeTool`
define una instrucción especializada (plantilla de *system prompt*), qué se
espera como entrada y salida, y criterios de aceptación. La capa HTTP
(``app.api.routers.ai``) combina la instrucción de la herramienta elegida con
el *system prompt* ya construido por el Context Builder (reglas del AU,
memoria, personajes relevantes) y delega la generación en el AI Gateway
existente (Fase 3): ninguna herramienta narrativa habla directamente con un
proveedor ni duplica la lógica de ``chat_endpoint``.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.core.exceptions import NotFoundError
from app.modules.ai.orchestrator import TASK_TYPE_LABELS, TaskType

#: Tipos de tarea con herramienta narrativa propia (todas salvo ``"general"``,
#: que no tiene una instrucción especializada: equivale a una solicitud libre
#: al chat narrativo sin pasar por una herramienta concreta).
NarrativeToolType = TaskType


@dataclass(frozen=True)
class NarrativeTool:
    """Definición de una herramienta narrativa del chat (RF-06.7.x)."""

    task_type: TaskType
    label: str
    description: str
    input_description: str
    output_description: str
    acceptance_criteria: tuple[str, ...]
    instruction: str
    #: Si es ``True``, la herramienta puede proponer cambios a la memoria o a
    #: hechos confirmados; su salida debe tratarse siempre como propuesta, no
    #: como hecho aplicado automáticamente (RF-04: actualización híbrida).
    requires_review: bool = field(default=False)


def _tool(
    task_type: TaskType,
    *,
    description: str,
    input_description: str,
    output_description: str,
    acceptance_criteria: tuple[str, ...],
    instruction: str,
    requires_review: bool = False,
) -> NarrativeTool:
    return NarrativeTool(
        task_type=task_type,
        label=TASK_TYPE_LABELS[task_type],
        description=description,
        input_description=input_description,
        output_description=output_description,
        acceptance_criteria=acceptance_criteria,
        instruction=instruction,
        requires_review=requires_review,
    )


#: Catálogo de las 13 herramientas (roadmap Fase 7.1). El orden no importa para
#: el uso en runtime (se indexa por ``task_type``); se mantiene el mismo orden
#: que la especificación del producto para facilitar su lectura y revisión.
_TOOLS: tuple[NarrativeTool, ...] = (
    _tool(
        "scene_writing",
        description="Redacta una escena nueva a partir de una indicación del usuario.",
        input_description=(
            "Una indicación en lenguaje natural: qué ocurre en la escena, quién "
            "participa y, opcionalmente, tono o extensión deseados."
        ),
        output_description=(
            "Texto narrativo listo para insertarse en el manuscrito, coherente con "
            "el AU, los personajes y la cronología confirmada de la Historia."
        ),
        acceptance_criteria=(
            "Respeta las adaptaciones de personajes y relaciones activas en la Historia.",
            "No contradice acontecimientos confirmados en la cronología ni en la memoria.",
            "No inventa nombres, lugares o hechos de fandom que no estén en las fuentes.",
        ),
        instruction=(
            "Herramienta: Escritura de escena. Redacta la escena solicitada en prosa "
            "narrativa, manteniendo las voces y personalidades de los personajes "
            "implicados y respetando el AU activo. Si falta información imprescindible "
            "para continuar (por ejemplo, qué personajes participan), pregúntalo en vez "
            "de inventarla."
        ),
    ),
    _tool(
        "continuation",
        description="Continúa la última escena o el hilo narrativo en curso.",
        input_description="El punto donde quedó la narración, implícito en la conversación.",
        output_description="La continuación directa del fragmento anterior, sin repetirlo.",
        acceptance_criteria=(
            "Mantiene el tiempo verbal, el punto de vista y el tono del fragmento anterior.",
            "No reinicia ni resume lo ya escrito: continúa desde donde quedó.",
        ),
        instruction=(
            "Herramienta: Continuación. Continúa la narración exactamente desde el punto "
            "donde terminó el último fragmento relevante de la conversación, sin repetir "
            "ni resumir lo ya escrito, manteniendo tiempo verbal, punto de vista y tono."
        ),
    ),
    _tool(
        "rewrite",
        description="Reescribe un fragmento existente cambiando estilo, tono o ritmo.",
        input_description="El fragmento a reescribir y, opcionalmente, qué cambiar en él.",
        output_description="Una versión reescrita del fragmento, sin alterar los hechos narrados.",
        acceptance_criteria=(
            "Conserva los hechos, diálogos atribuidos y decisiones narrativas del original.",
            "Aplica solo los cambios de estilo/tono/ritmo solicitados.",
        ),
        instruction=(
            "Herramienta: Reescritura. Reescribe el fragmento proporcionado aplicando los "
            "cambios de estilo, tono o ritmo solicitados, sin alterar los hechos, diálogos "
            "ni decisiones narrativas que contiene. Si no se especifica qué cambiar, mejora "
            "la calidad de la prosa manteniendo la intención original."
        ),
    ),
    _tool(
        "correction",
        description="Corrige ortografía, gramática y errores de continuidad superficiales.",
        input_description="Un fragmento de texto a revisar.",
        output_description="El mismo texto corregido, con los cambios aplicados.",
        acceptance_criteria=(
            "No reescribe el estilo ni cambia decisiones narrativas: solo corrige errores.",
            "Señala, aparte del texto corregido, cualquier posible error de continuidad detectado.",
        ),
        instruction=(
            "Herramienta: Corrección. Corrige ortografía, gramática y puntuación del "
            "fragmento proporcionado, preservando el estilo y las decisiones narrativas "
            "del autor. Si detectas una posible inconsistencia de continuidad, señálala "
            "aparte en vez de corregirla en silencio."
        ),
    ),
    _tool(
        "character_analysis",
        description="Analiza la personalidad, voz y evolución de un personaje.",
        input_description="El nombre del personaje a analizar (adaptación de la Historia).",
        output_description=(
            "Un análisis estructurado de personalidad, voz, motivaciones y evolución."
        ),
        acceptance_criteria=(
            "Se basa únicamente en la ficha del personaje y en lo ocurrido en la Historia.",
            "Distingue explícitamente entre lo confirmado y las inferencias propias.",
        ),
        instruction=(
            "Herramienta: Análisis de personajes. Analiza al personaje indicado usando "
            "únicamente su ficha y lo ocurrido en esta Historia: personalidad, voz, "
            "motivaciones y evolución. Marca con claridad qué es un hecho confirmado de "
            "la ficha y qué es una inferencia tuya."
        ),
    ),
    _tool(
        "relationship_analysis",
        description="Analiza la dinámica y evolución de una relación entre personajes.",
        input_description="Los personajes implicados en la relación a analizar.",
        output_description="Un análisis de la dinámica, asimetrías y evolución de la relación.",
        acceptance_criteria=(
            "Respeta que las relaciones puedan ser asimétricas y cambiar en el tiempo.",
            "Distingue entre lo confirmado y las inferencias propias.",
        ),
        instruction=(
            "Herramienta: Análisis de relaciones. Analiza la relación entre los personajes "
            "indicados: cómo se perciben mutuamente (pueden ser perspectivas asimétricas), "
            "cómo ha evolucionado y qué tensiones o afinidades existen. Distingue hechos "
            "confirmados de inferencias propias."
        ),
    ),
    _tool(
        "dialogue_analysis",
        description="Revisa si un diálogo suena natural y fiel a la voz de cada personaje.",
        input_description="Un fragmento de diálogo entre dos o más personajes.",
        output_description="Observaciones sobre naturalidad, voz y coherencia del diálogo.",
        acceptance_criteria=(
            "Evalúa cada línea atribuida contra la voz conocida de su personaje.",
            "No reescribe el diálogo salvo que se pida explícitamente.",
        ),
        instruction=(
            "Herramienta: Análisis de diálogos. Evalúa si el diálogo proporcionado suena "
            "natural y si cada línea es fiel a la voz y vocabulario conocidos de su "
            "personaje. Señala líneas que no encajen y por qué. No reescribas el diálogo "
            "salvo que se te pida explícitamente."
        ),
    ),
    _tool(
        "narrative_planning",
        description="Planifica próximos acontecimientos, capítulos o la estructura de la trama.",
        input_description="El objetivo narrativo u horizonte a planificar.",
        output_description="Un esquema o plan narrativo, con pasos o acontecimientos propuestos.",
        acceptance_criteria=(
            "El plan es coherente con la cronología y los hechos confirmados existentes.",
            "Se presenta como propuesta a revisar, no como hechos ya ocurridos.",
        ),
        instruction=(
            "Herramienta: Planificación narrativa. Propón un esquema o plan para los "
            "próximos acontecimientos, capítulos o la estructura de la trama, coherente "
            "con la cronología y los hechos ya confirmados. Preséntalo explícitamente "
            "como una propuesta a revisar, no como hechos ya ocurridos en la Historia."
        ),
    ),
    _tool(
        "summary",
        description="Resume una conversación, escena o conjunto de acontecimientos.",
        input_description="El contenido a resumir (puede ser implícito: 'resume lo anterior').",
        output_description="Un resumen conciso y fiel al contenido original.",
        acceptance_criteria=(
            "No añade hechos que no estén en el contenido original.",
            "El resumen nunca sustituye el historial original (RF-04.4).",
        ),
        instruction=(
            "Herramienta: Resumen. Resume de forma concisa el contenido indicado, sin "
            "añadir hechos ni interpretaciones que no estén en él. Recuerda que este "
            "resumen es un apoyo y nunca sustituye el historial original de la Historia."
        ),
    ),
    _tool(
        "continuity_review",
        description="Revisa contradicciones temporales, relacionales o narrativas.",
        input_description="Un fragmento o pregunta sobre si algo 'cuadra' con lo ya establecido.",
        output_description="Una lista de posibles contradicciones encontradas, o su ausencia.",
        acceptance_criteria=(
            "Contrasta contra la memoria y cronología disponibles, no contra suposiciones.",
            "No corrige los hechos confirmados por sí sola: solo señala la contradicción.",
        ),
        instruction=(
            "Herramienta: Revisión de continuidad. Compara el fragmento o la pregunta "
            "del usuario contra la memoria, cronología y hechos confirmados disponibles "
            "en el contexto, y señala cualquier contradicción temporal, relacional o "
            "narrativa que detectes. Si no detectas ninguna, dilo explícitamente. Nunca "
            "modifiques por tu cuenta un hecho ya confirmado: solo repórtalo."
        ),
        requires_review=True,
    ),
    _tool(
        "alternative_comparison",
        description="Compara dos o más versiones o alternativas narrativas.",
        input_description="Dos o más fragmentos o alternativas a comparar.",
        output_description=(
            "Una comparación estructurada de ventajas, desventajas y encaje narrativo."
        ),
        acceptance_criteria=(
            "Compara las alternativas entre sí, no contra un ideal no solicitado.",
            "No elige una alternativa de forma unilateral si no se pide una recomendación.",
        ),
        instruction=(
            "Herramienta: Comparación de alternativas. Compara las alternativas "
            "proporcionadas entre sí: qué aporta cada una, qué riesgos tiene y cómo "
            "encaja con el resto de la Historia. Ofrece una recomendación solo si se "
            "pide explícitamente; si no, limítate a la comparación."
        ),
    ),
    _tool(
        "memory_query",
        description="Consulta qué recuerda la memoria narrativa sobre algo.",
        input_description=(
            "Una pregunta sobre un personaje, relación, acontecimiento o regla del AU."
        ),
        output_description="Lo que la memoria compartida y de conversación tienen registrado.",
        acceptance_criteria=(
            "Responde solo con lo que está en la memoria y el contexto recuperado.",
            "Si no hay información registrada, lo dice explícitamente en vez de inventarla.",
        ),
        instruction=(
            "Herramienta: Consulta de memoria. Responde usando únicamente la memoria "
            "compartida, la memoria de conversación y el contexto de fandom recuperados "
            "para esta solicitud. Si no encuentras información registrada sobre lo "
            "preguntado, dilo explícitamente en vez de inventar una respuesta."
        ),
    ),
    _tool(
        "memory_update_proposal",
        description="Propone una actualización a la memoria narrativa a partir de lo conversado.",
        input_description="Un acontecimiento o hecho que el usuario quiere registrar en memoria.",
        output_description=(
            "Una propuesta de entrada de memoria, pendiente de aprobación del usuario."
        ),
        acceptance_criteria=(
            "Se presenta siempre como propuesta pendiente de aprobación (RF-04: híbrida).",
            "No convierte hipótesis en hechos confirmados por su cuenta.",
        ),
        instruction=(
            "Herramienta: Propuesta de actualización de memoria. A partir de lo indicado, "
            "redacta una propuesta clara y concisa de entrada de memoria compartida de la "
            "Historia. Dejar explícito que es una propuesta pendiente de aprobación del "
            "usuario: nunca la presentes como ya guardada ni como hecho confirmado."
        ),
        requires_review=True,
    ),
)

_TOOLS_BY_TASK_TYPE: dict[TaskType, NarrativeTool] = {tool.task_type: tool for tool in _TOOLS}


def list_tools() -> list[NarrativeTool]:
    """Devuelve el catálogo completo de herramientas narrativas, en orden fijo."""
    return list(_TOOLS)


def get_tool(task_type: TaskType) -> NarrativeTool:
    """Herramienta por tipo de tarea, o ``NotFoundError`` si no existe (p. ej. ``"general"``)."""
    tool = _TOOLS_BY_TASK_TYPE.get(task_type)
    if tool is None:
        raise NotFoundError(
            "La herramienta narrativa indicada no existe",
            details={"task_type": str(task_type)},
        )
    return tool


def build_tool_system_prompt(tool: NarrativeTool, *, base_system_prompt: str | None) -> str:
    """Combina el *system prompt* del Context Builder con la instrucción de la herramienta.

    La instrucción de la herramienta se añade siempre al final, en su propia
    sección delimitada, para que no compita con ni sobrescriba las reglas del
    AU, la memoria o los personajes ya incluidos por el Context Builder
    (``app.api.services.context_builder_service.build_system_prompt``).
    """
    section = f"## Herramienta narrativa activa\n\n{tool.instruction}"
    if not base_system_prompt:
        return section
    return f"{base_system_prompt}\n\n{section}"


__all__ = [
    "NarrativeTool",
    "NarrativeToolType",
    "build_tool_system_prompt",
    "get_tool",
    "list_tools",
]
