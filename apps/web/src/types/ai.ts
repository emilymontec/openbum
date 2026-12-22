import type { Message } from "./conversation";

/** Tipos del dominio de IA: conexiones, modelos y chat (sección 10 del contrato). */

export type ConnectionStatus = "unknown" | "online" | "offline" | "error";

/** Proveedores de IA admitidos en esta fase (RF-08). */
export type Provider = "openai_compatible" | "ollama";

export const PROVIDER_LABELS: Record<Provider, string> = {
  openai_compatible: "Compatible con OpenAI (remoto)",
  ollama: "Ollama (local)",
};

export const PROVIDER_OPTIONS: Provider[] = ["openai_compatible", "ollama"];

/** Conexión con un proveedor de IA. Nunca incluye la credencial (RF-08.4). */
export interface ModelConnection {
  id: string;
  name: string;
  provider: string;
  base_url: string;
  is_local: boolean;
  enabled: boolean;
  remote_consent_granted: boolean;
  has_api_key: boolean;
  default_params: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface CreateConnectionInput {
  name: string;
  provider?: string;
  base_url: string;
  api_key?: string | null;
  is_local?: boolean;
  enabled?: boolean;
  default_params?: Record<string, unknown>;
}

export interface UpdateConnectionInput {
  name?: string;
  provider?: string;
  base_url?: string;
  api_key?: string | null;
  clear_api_key?: boolean;
  is_local?: boolean;
  enabled?: boolean;
  default_params?: Record<string, unknown>;
}

/** Modelo registrado con datos de su conexión y su estado observado. */
export interface AiModel {
  id: string;
  connection_id: string;
  connection_name: string;
  provider: string;
  model_name: string;
  display_name: string | null;
  is_local: boolean;
  context_window: number | null;
  capabilities: Record<string, unknown>;
  enabled: boolean;
  last_status: ConnectionStatus;
  last_seen_at: string | null;
  requires_consent: boolean;
  created_at: string;
  updated_at: string;
}

export interface UpdateModelInput {
  display_name?: string | null;
  context_window?: number | null;
  capabilities?: Record<string, unknown> | null;
  enabled?: boolean;
}

/** Modelo descubierto al comprobar una conexión. */
export interface ProbeModelInfo {
  name: string;
  display_name: string | null;
  context_window: number | null;
  capabilities: Record<string, unknown>;
}

/** Resultado de `POST /ai/connections/{id}/probe`. */
export interface ConnectionProbeResult {
  ok: boolean;
  latency_ms: number | null;
  error_code: string | null;
  error_message: string | null;
  models: ProbeModelInfo[];
  synced_models: number;
}

/** Cuerpo de `POST /ai/chat` (RF-08.1, RF-03.3). */
export interface ChatInput {
  story_id: string;
  conversation_id: string;
  content: string;
  model_id?: string | null;
  system_prompt?: string | null;
  temperature?: number | null;
  max_tokens?: number | null;
  history_limit?: number;
}

/** Proveedor y modelo que atendieron la respuesta (RF-08.6). */
export interface ChatModelInfo {
  id: string;
  model_name: string;
  display_name: string | null;
  provider: string;
  is_local: boolean;
}

export interface ChatUsage {
  prompt_tokens: number | null;
  completion_tokens: number | null;
  total_tokens: number | null;
}

/** Respuesta de `POST /ai/chat`. */
export interface ChatResponse {
  user_message: Message;
  assistant_message: Message;
  model: ChatModelInfo;
  usage: ChatUsage | null;
}

/** Campos de estilo de un perfil de escritura (Fase 8, ADR-0020). */
export interface WritingProfileStyleFields {
  tone?: string | null;
  point_of_view?: string | null;
  verb_tense?: string | null;
  pacing?: string | null;
  detail_level?: string | null;
  dialogue_style?: string | null;
  emotional_intensity?: string | null;
  length_preference?: string | null;
}

/** Perfil de escritura global (Fase 8, ADR-0020). Vive en la Control Database. */
export interface AiWritingProfile extends WritingProfileStyleFields {
  id: string;
  name: string;
  description: string | null;
  is_default: boolean;
  created_at: string;
  updated_at: string;
}

export interface CreateWritingProfileInput extends WritingProfileStyleFields {
  name: string;
  description?: string | null;
  is_default?: boolean;
}

export interface UpdateWritingProfileInput extends WritingProfileStyleFields {
  name?: string;
  description?: string | null;
  is_default?: boolean;
}

/** Rol de agente en la orquestación multiagente (Fase 8). */
export type AgentRole = "reasoning" | "writing" | "review";

export const AGENT_ROLE_LABELS: Record<AgentRole, string> = {
  reasoning: "Razonamiento",
  writing: "Escritura",
  review: "Revisión",
};

/** Modo de orquestación: un solo modelo asignado manualmente o relleno automático. */
export type OrchestrationMode = "manual" | "auto";

/**
 * Tipo de tarea detectado por el orquestador (Fase 8.1). Solo se clasifica en
 * modo "auto": es informativo y nunca cambia qué agentes se ejecutan.
 */
export type TaskType =
  | "scene_writing"
  | "continuation"
  | "rewrite"
  | "correction"
  | "character_analysis"
  | "relationship_analysis"
  | "dialogue_analysis"
  | "narrative_planning"
  | "summary"
  | "continuity_review"
  | "alternative_comparison"
  | "memory_query"
  | "memory_update_proposal"
  | "general";

export const TASK_TYPE_LABELS: Record<TaskType, string> = {
  scene_writing: "Escritura de escena",
  continuation: "Continuación",
  rewrite: "Reescritura",
  correction: "Corrección",
  character_analysis: "Análisis de personajes",
  relationship_analysis: "Análisis de relaciones",
  dialogue_analysis: "Análisis de diálogos",
  narrative_planning: "Planificación narrativa",
  summary: "Resumen",
  continuity_review: "Revisión de continuidad",
  alternative_comparison: "Comparación de alternativas",
  memory_query: "Consulta de memoria",
  memory_update_proposal: "Propuesta de actualización de memoria",
  general: "Solicitud general",
};

/** Cuerpo de `POST /ai/orchestrate` (Fase 8, ADR-0020). */
export interface OrchestrateInput {
  story_id: string;
  conversation_id: string;
  content: string;
  mode?: OrchestrationMode;
  enable_reasoning?: boolean;
  reasoning_model_id?: string | null;
  writing_model_id?: string | null;
  enable_review?: boolean;
  review_model_id?: string | null;
  max_review_iterations?: number;
  writing_profile_override?: WritingProfileStyleFields | null;
  system_prompt?: string | null;
  temperature?: number | null;
  max_tokens?: number | null;
  history_limit?: number;
}

/** Un paso individual del pipeline de orquestación, devuelto para transparencia en la UI. */
export interface OrchestrateAgentStepRead {
  role: AgentRole;
  model: ChatModelInfo;
  content: string;
  usage: ChatUsage | null;
}

/**
 * Tipo de tarea con herramienta narrativa propia (Fase 7.1): igual que
 * `TaskType` pero sin `"general"`, que no tiene herramienta propia.
 */
export type NarrativeToolType = Exclude<TaskType, "general">;

/** Entrada del catálogo de herramientas narrativas (`GET /ai/tools`, Fase 7.1). */
export interface NarrativeTool {
  task_type: NarrativeToolType;
  label: string;
  description: string;
  input_description: string;
  output_description: string;
  acceptance_criteria: string[];
  requires_review: boolean;
}

/** Cuerpo de `POST /ai/tools/run` (Fase 7.1). */
export interface NarrativeToolRunInput {
  story_id: string;
  conversation_id: string;
  task_type: NarrativeToolType;
  content: string;
  persist?: boolean;
  model_id?: string | null;
  temperature?: number | null;
  max_tokens?: number | null;
  history_limit?: number;
}

/** Respuesta de `POST /ai/tools/run`. */
export interface NarrativeToolRunResponse {
  task_type: NarrativeToolType;
  label: string;
  result: string;
  model: ChatModelInfo;
  usage: ChatUsage | null;
  persisted: boolean;
  user_message: Message | null;
  assistant_message: Message | null;
}

/** Modo de contexto del Mejorador de prompts (Fase 7.2, sección 6.8). */
export type PromptContextMode = "none" | "story" | "selected";

export const PROMPT_CONTEXT_MODE_LABELS: Record<PromptContextMode, string> = {
  none: "Sin contexto",
  story: "Con contexto de la Historia",
  selected: "Con contexto seleccionado",
};

/** Cuerpo de `POST /ai/prompt-improver/improve` (Fase 7.2). Nunca persiste nada. */
export interface PromptImproveInput {
  request_text: string;
  context_mode?: PromptContextMode;
  story_id?: string | null;
  selected_context?: string | null;
  model_id?: string | null;
  temperature?: number | null;
  max_tokens?: number | null;
}

/** Respuesta de `POST /ai/prompt-improver/improve`. */
export interface PromptImproveResponse {
  improved_prompt: string;
  requirements: string[];
  contradictions: string[];
  model: ChatModelInfo;
  usage: ChatUsage | null;
}

/** Plantilla guardada del Mejorador de prompts (Fase 7.2). */
export interface PromptTemplate {
  id: string;
  name: string;
  story_id: string | null;
  context_mode: PromptContextMode;
  base_request: string | null;
  improved_prompt: string;
  created_at: string;
  updated_at: string;
}

export interface CreatePromptTemplateInput {
  name: string;
  story_id?: string | null;
  context_mode?: PromptContextMode;
  base_request?: string | null;
  improved_prompt: string;
}

export interface UpdatePromptTemplateInput {
  name?: string;
  context_mode?: PromptContextMode;
  base_request?: string | null;
  improved_prompt?: string;
}

/** Respuesta de `POST /ai/orchestrate`. */
export interface OrchestrateResponse {
  user_message: Message;
  assistant_message: Message;
  model: ChatModelInfo;
  steps: OrchestrateAgentStepRead[];
  agents_used: AgentRole[];
  review_iterations: number;
  accepted: boolean | null;
  task_type: TaskType | null;
  /** Fallos parciales gestionados durante la orquestación (Fase 8.1). */
  warnings: string[];
}
