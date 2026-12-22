"""Esquemas del dominio de IA: conexiones, modelos y chat (contrato §10).

Separación clara entre infraestructura (conexiones y modelos, en la Control
Database) y uso narrativo (chat, que persiste en el Storage Node). Las
credenciales **nunca** se devuelven en claro: ``has_api_key`` indica solo si hay
una guardada (RF-08.4).
"""

from __future__ import annotations

import uuid
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.api.schemas.common import OrmModel
from app.api.schemas.conversation import MessageRead
from app.shared.types import UtcDatetime

#: Estado de conexión observado por el proveedor.
ConnectionStatus = Literal["unknown", "online", "offline", "error"]


# ---------------------------------------------------------------------------
# Conexiones
# ---------------------------------------------------------------------------


class ModelConnectionCreate(BaseModel):
    """Cuerpo de `POST /api/v1/ai/connections`."""

    name: str = Field(min_length=1, max_length=200)
    provider: str = Field(default="openai_compatible", max_length=64)
    base_url: str = Field(min_length=1, max_length=500)
    api_key: str | None = Field(default=None, max_length=4096)
    is_local: bool = False
    enabled: bool = True
    default_params: dict[str, Any] = Field(default_factory=dict)


class ModelConnectionUpdate(BaseModel):
    """Cuerpo de `PATCH /api/v1/ai/connections/{id}`.

    ``api_key`` se reemplaza solo si se envía; ``clear_api_key`` la elimina.
    """

    name: str | None = Field(default=None, min_length=1, max_length=200)
    provider: str | None = Field(default=None, max_length=64)
    base_url: str | None = Field(default=None, min_length=1, max_length=500)
    api_key: str | None = Field(default=None, max_length=4096)
    clear_api_key: bool = False
    is_local: bool | None = None
    enabled: bool | None = None
    default_params: dict[str, Any] | None = None


class ModelConnectionRead(OrmModel):
    """Representación pública de una conexión, sin credenciales."""

    id: uuid.UUID
    name: str
    provider: str
    base_url: str
    is_local: bool
    enabled: bool
    remote_consent_granted: bool
    has_api_key: bool
    default_params: dict[str, Any] = Field(default_factory=dict)
    created_at: UtcDatetime
    updated_at: UtcDatetime


class RemoteConsentInput(BaseModel):
    """Cuerpo de `POST /api/v1/ai/connections/{id}/consent`."""

    granted: bool


# ---------------------------------------------------------------------------
# Modelos
# ---------------------------------------------------------------------------


class ModelRead(OrmModel):
    """Representación pública de un modelo registrado.

    ``is_local`` y ``requires_consent`` permiten avisar antes de enviar a un
    proveedor remoto (RF-08.5). Las capacidades solo reflejan lo confirmado por
    el proveedor (RF-08.3).
    """

    id: uuid.UUID
    connection_id: uuid.UUID
    connection_name: str
    provider: str
    model_name: str
    display_name: str | None = None
    is_local: bool
    context_window: int | None = None
    capabilities: dict[str, Any] = Field(default_factory=dict)
    enabled: bool
    last_status: ConnectionStatus = "unknown"
    last_seen_at: UtcDatetime | None = None
    requires_consent: bool = False
    created_at: UtcDatetime
    updated_at: UtcDatetime


class ModelUpdate(BaseModel):
    """Cuerpo de `PATCH /api/v1/ai/models/{id}`."""

    display_name: str | None = Field(default=None, max_length=200)
    context_window: int | None = Field(default=None, ge=1)
    capabilities: dict[str, Any] | None = None
    enabled: bool | None = None


# ---------------------------------------------------------------------------
# Comprobación de conexión
# ---------------------------------------------------------------------------


class ProbeModelInfo(BaseModel):
    """Modelo descubierto al comprobar una conexión."""

    name: str
    display_name: str | None = None
    context_window: int | None = None
    capabilities: dict[str, Any] = Field(default_factory=dict)


class ConnectionProbeResult(BaseModel):
    """Resultado de `POST /api/v1/ai/connections/{id}/probe`."""

    ok: bool
    latency_ms: int | None = None
    error_code: str | None = None
    error_message: str | None = None
    models: list[ProbeModelInfo] = Field(default_factory=list)
    synced_models: int = 0


# ---------------------------------------------------------------------------
# Chat
# ---------------------------------------------------------------------------


class ChatInput(BaseModel):
    """Cuerpo de `POST /api/v1/ai/chat`.

    ``model_id`` es opcional: si se omite, se usa el primer modelo activo. El
    mensaje del usuario se guarda en la conversación y la respuesta del modelo se
    persiste como mensaje del asistente (RF-08.1, RF-03.3).
    """

    story_id: uuid.UUID
    conversation_id: uuid.UUID
    content: str = Field(min_length=1)
    model_id: uuid.UUID | None = None
    system_prompt: str | None = None
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)
    max_tokens: int | None = Field(default=None, ge=1)
    history_limit: int = Field(default=50, ge=0, le=500)


class ChatModelInfo(BaseModel):
    """Proveedor y modelo que atendieron la respuesta (RF-08.6)."""

    id: uuid.UUID
    model_name: str
    display_name: str | None = None
    provider: str
    is_local: bool


class ChatUsageRead(BaseModel):
    """Consumo de tokens reportado por el proveedor, si lo conoce."""

    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None


class ChatResponse(BaseModel):
    """Respuesta de `POST /api/v1/ai/chat`."""

    user_message: MessageRead
    assistant_message: MessageRead
    model: ChatModelInfo
    usage: ChatUsageRead | None = None


# ---------------------------------------------------------------------------
# Perfiles de escritura globales (Fase 8, ADR-0020)
# ---------------------------------------------------------------------------

#: Campos de estilo opcionales de un perfil de escritura; ninguno es obligatorio.
_STYLE_FIELD_KWARGS: dict[str, Any] = {"default": None, "max_length": 200}


class AiWritingProfileCreate(BaseModel):
    """Cuerpo de `POST /api/v1/ai/writing-profiles`."""

    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    is_default: bool = False
    tone: str | None = Field(**_STYLE_FIELD_KWARGS)
    point_of_view: str | None = Field(**_STYLE_FIELD_KWARGS)
    verb_tense: str | None = Field(**_STYLE_FIELD_KWARGS)
    pacing: str | None = Field(**_STYLE_FIELD_KWARGS)
    detail_level: str | None = Field(**_STYLE_FIELD_KWARGS)
    dialogue_style: str | None = Field(**_STYLE_FIELD_KWARGS)
    emotional_intensity: str | None = Field(**_STYLE_FIELD_KWARGS)
    length_preference: str | None = Field(**_STYLE_FIELD_KWARGS)


class AiWritingProfileUpdate(BaseModel):
    """Cuerpo de `PATCH /api/v1/ai/writing-profiles/{id}`. Todo opcional."""

    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    is_default: bool | None = None
    tone: str | None = Field(**_STYLE_FIELD_KWARGS)
    point_of_view: str | None = Field(**_STYLE_FIELD_KWARGS)
    verb_tense: str | None = Field(**_STYLE_FIELD_KWARGS)
    pacing: str | None = Field(**_STYLE_FIELD_KWARGS)
    detail_level: str | None = Field(**_STYLE_FIELD_KWARGS)
    dialogue_style: str | None = Field(**_STYLE_FIELD_KWARGS)
    emotional_intensity: str | None = Field(**_STYLE_FIELD_KWARGS)
    length_preference: str | None = Field(**_STYLE_FIELD_KWARGS)


class AiWritingProfileRead(OrmModel):
    """Representación pública de un perfil de escritura global."""

    id: uuid.UUID
    name: str
    description: str | None = None
    is_default: bool
    tone: str | None = None
    point_of_view: str | None = None
    verb_tense: str | None = None
    pacing: str | None = None
    detail_level: str | None = None
    dialogue_style: str | None = None
    emotional_intensity: str | None = None
    length_preference: str | None = None
    created_at: UtcDatetime
    updated_at: UtcDatetime


# ---------------------------------------------------------------------------
# Orquestación multiagente (Fase 8, ADR-0020)
# ---------------------------------------------------------------------------

AgentRoleLiteral = Literal["reasoning", "writing", "review"]
OrchestrationModeLiteral = Literal["manual", "auto"]
#: Debe coincidir exactamente con ``app.modules.ai.orchestrator.TaskType``.
TaskTypeLiteral = Literal[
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


class OrchestrateInput(BaseModel):
    """Cuerpo de `POST /api/v1/ai/orchestrate`.

    En modo ``manual`` cada función (razonamiento/escritura/revisión) solo se
    ejecuta si se le asigna un modelo explícitamente (aquí o en
    ``story_settings.ai_config``); en modo ``auto`` una función habilitada sin
    asignación explícita cae al mismo modelo de escritura resuelto (ADR-0020).
    ``writing_profile_override`` es la anulación *temporal* de un perfil para
    esta conversación: nunca se persiste (ni aquí ni en ningún otro sitio).
    """

    story_id: uuid.UUID
    conversation_id: uuid.UUID
    content: str = Field(min_length=1)
    mode: OrchestrationModeLiteral = "auto"
    enable_reasoning: bool = True
    reasoning_model_id: uuid.UUID | None = None
    writing_model_id: uuid.UUID | None = None
    enable_review: bool = True
    review_model_id: uuid.UUID | None = None
    max_review_iterations: int = Field(default=2, ge=1, le=5)
    writing_profile_override: dict[str, str] | None = None
    system_prompt: str | None = None
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)
    max_tokens: int | None = Field(default=None, ge=1)
    history_limit: int = Field(default=50, ge=0, le=500)


class OrchestrateAgentStepRead(BaseModel):
    """Un paso del pipeline, devuelto para transparencia (RF-08.4)."""

    role: AgentRoleLiteral
    model: ChatModelInfo
    content: str
    usage: ChatUsageRead | None = None


class OrchestrateResponse(BaseModel):
    """Respuesta de `POST /api/v1/ai/orchestrate`.

    Solo ``assistant_message`` queda persistido en la conversación; los demás
    pasos (razonamiento, borradores intermedios, iteraciones de revisión) se
    devuelven aquí para que la interfaz los muestre, pero no se duplican en la
    base de datos (ADR-0020).
    """

    user_message: MessageRead
    assistant_message: MessageRead
    model: ChatModelInfo
    steps: list[OrchestrateAgentStepRead] = Field(default_factory=list)
    agents_used: list[AgentRoleLiteral] = Field(default_factory=list)
    review_iterations: int = 0
    accepted: bool | None = None
    task_type: TaskTypeLiteral | None = None
    """Tipo de tarea detectado (Fase 8.1). Solo se clasifica en modo ``auto``;
    en modo ``manual`` queda en ``None`` porque el usuario ya elige
    explícitamente qué agentes usar."""
    warnings: list[str] = Field(default_factory=list)
    """Fallos parciales gestionados durante la orquestación (Fase 8.1): un
    paso opcional (razonamiento o revisión) que falló y del que se continuó
    en vez de interrumpir toda la respuesta. Vacío cuando todo salió bien."""


# ---------------------------------------------------------------------------
# Herramientas narrativas del chat (Fase 7.1)
# ---------------------------------------------------------------------------

#: Igual que ``TaskTypeLiteral`` pero sin ``"general"``: no existe una
#: herramienta narrativa para esa categoría (ver ``narrative_tools_service``).
NarrativeToolTypeLiteral = Literal[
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
]


class NarrativeToolRead(BaseModel):
    """Entrada del catálogo de herramientas narrativas (`GET /ai/tools`)."""

    task_type: NarrativeToolTypeLiteral
    label: str
    description: str
    input_description: str
    output_description: str
    acceptance_criteria: list[str]
    requires_review: bool


class NarrativeToolRunInput(BaseModel):
    """Cuerpo de `POST /api/v1/ai/tools/run`.

    Las herramientas narrativas operan siempre dentro de una conversación
    existente (sección 6.2: son "herramientas" del chat narrativo, no un modo
    aparte), reutilizando el mismo contexto (reglas del AU, memoria,
    personajes/relaciones relevantes e historial) que `POST /ai/chat`. Con
    ``persist`` en ``False`` el resultado se genera igual, pero no se guarda
    como turno de la conversación (por ejemplo, para previsualizarlo antes de
    decidir si se añade al historial).
    """

    story_id: uuid.UUID
    conversation_id: uuid.UUID
    task_type: NarrativeToolTypeLiteral
    content: str = Field(min_length=1)
    persist: bool = True
    model_id: uuid.UUID | None = None
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)
    max_tokens: int | None = Field(default=None, ge=1)
    history_limit: int = Field(default=50, ge=0, le=500)


class NarrativeToolRunResponse(BaseModel):
    """Respuesta de `POST /api/v1/ai/tools/run`."""

    task_type: NarrativeToolTypeLiteral
    label: str
    result: str
    model: ChatModelInfo
    usage: ChatUsageRead | None = None
    persisted: bool
    user_message: MessageRead | None = None
    assistant_message: MessageRead | None = None


# ---------------------------------------------------------------------------
# Mejorador de prompts (Fase 7.2)
# ---------------------------------------------------------------------------

PromptContextModeLiteral = Literal["none", "story", "selected"]


class PromptImproveInput(BaseModel):
    """Cuerpo de `POST /api/v1/ai/prompt-improver/improve`.

    Nunca persiste nada: ni mensajes de conversación ni plantillas. Guardar el
    resultado es una acción separada (`POST /ai/prompt-templates`).
    """

    request_text: str = Field(min_length=1)
    context_mode: PromptContextModeLiteral = "none"
    story_id: uuid.UUID | None = None
    selected_context: str | None = Field(default=None, max_length=20000)
    model_id: uuid.UUID | None = None
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)
    max_tokens: int | None = Field(default=None, ge=1)


class PromptImproveResponse(BaseModel):
    """Respuesta de `POST /api/v1/ai/prompt-improver/improve`."""

    improved_prompt: str
    requirements: list[str] = Field(default_factory=list)
    contradictions: list[str] = Field(default_factory=list)
    model: ChatModelInfo
    usage: ChatUsageRead | None = None


class PromptTemplateCreate(BaseModel):
    """Cuerpo de `POST /api/v1/ai/prompt-templates`."""

    name: str = Field(min_length=1, max_length=200)
    story_id: uuid.UUID | None = None
    context_mode: PromptContextModeLiteral = "none"
    base_request: str | None = Field(default=None, max_length=20000)
    improved_prompt: str = Field(min_length=1)


class PromptTemplateUpdate(BaseModel):
    """Cuerpo de `PATCH /api/v1/ai/prompt-templates/{id}`."""

    name: str | None = Field(default=None, min_length=1, max_length=200)
    context_mode: PromptContextModeLiteral | None = None
    base_request: str | None = Field(default=None, max_length=20000)
    improved_prompt: str | None = Field(default=None, min_length=1)


class PromptTemplateRead(OrmModel):
    """Representación pública de una plantilla del Mejorador de prompts."""

    id: uuid.UUID
    name: str
    story_id: uuid.UUID | None = None
    context_mode: PromptContextModeLiteral
    base_request: str | None = None
    improved_prompt: str
    created_at: UtcDatetime
    updated_at: UtcDatetime


__all__ = [
    "AgentRoleLiteral",
    "AiWritingProfileCreate",
    "AiWritingProfileRead",
    "AiWritingProfileUpdate",
    "ChatInput",
    "ChatModelInfo",
    "ChatResponse",
    "ChatUsageRead",
    "ConnectionProbeResult",
    "ConnectionStatus",
    "ModelConnectionCreate",
    "ModelConnectionRead",
    "ModelConnectionUpdate",
    "ModelRead",
    "ModelUpdate",
    "NarrativeToolRead",
    "NarrativeToolRunInput",
    "NarrativeToolRunResponse",
    "NarrativeToolTypeLiteral",
    "OrchestrateAgentStepRead",
    "OrchestrateInput",
    "OrchestrateResponse",
    "OrchestrationModeLiteral",
    "ProbeModelInfo",
    "PromptContextModeLiteral",
    "PromptImproveInput",
    "PromptImproveResponse",
    "PromptTemplateCreate",
    "PromptTemplateRead",
    "PromptTemplateUpdate",
    "RemoteConsentInput",
    "TaskTypeLiteral",
]
