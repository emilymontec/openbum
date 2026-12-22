import { apiClient } from "./apiClient";
import type { Paginated } from "@/types/api";
import type {
  AiModel,
  AiWritingProfile,
  ChatInput,
  ChatResponse,
  ConnectionProbeResult,
  CreateConnectionInput,
  CreatePromptTemplateInput,
  CreateWritingProfileInput,
  ModelConnection,
  NarrativeTool,
  NarrativeToolRunInput,
  NarrativeToolRunResponse,
  OrchestrateInput,
  OrchestrateResponse,
  PromptImproveInput,
  PromptImproveResponse,
  PromptTemplate,
  UpdateConnectionInput,
  UpdateModelInput,
  UpdatePromptTemplateInput,
  UpdateWritingProfileInput,
} from "@/types/ai";

/** Conexiones, modelos y chat de IA (sección 10 del contrato). */

export type ListConnectionsParams = {
  is_local?: boolean;
  enabled?: boolean;
  limit?: number;
  offset?: number;
  sort?: string;
};

/** `GET /ai/connections` */
export function listConnections(
  params?: ListConnectionsParams,
): Promise<Paginated<ModelConnection>> {
  return apiClient.get<Paginated<ModelConnection>>("/ai/connections", { query: params });
}

/** `POST /ai/connections` — requiere `Idempotency-Key`. */
export function createConnection(
  input: CreateConnectionInput,
  idempotencyKey?: string,
): Promise<ModelConnection> {
  return apiClient.post<ModelConnection>("/ai/connections", input, { idempotencyKey });
}

/** `GET /ai/connections/{connection_id}` */
export function getConnection(connectionId: string): Promise<ModelConnection> {
  return apiClient.get<ModelConnection>(`/ai/connections/${connectionId}`);
}

/** `PATCH /ai/connections/{connection_id}` */
export function updateConnection(
  connectionId: string,
  input: UpdateConnectionInput,
): Promise<ModelConnection> {
  return apiClient.patch<ModelConnection>(`/ai/connections/${connectionId}`, input);
}

/** `DELETE /ai/connections/{connection_id}?confirm=true` */
export function deleteConnection(connectionId: string, confirm = true): Promise<void> {
  return apiClient.delete<void>(`/ai/connections/${connectionId}`, { query: { confirm } });
}

/** `POST /ai/connections/{connection_id}/probe` */
export function probeConnection(connectionId: string): Promise<ConnectionProbeResult> {
  return apiClient.post<ConnectionProbeResult>(
    `/ai/connections/${connectionId}/probe`,
    undefined,
    { timeoutMs: 60_000 },
  );
}

/** `POST /ai/connections/{connection_id}/consent` */
export function setRemoteConsent(
  connectionId: string,
  granted: boolean,
): Promise<ModelConnection> {
  return apiClient.post<ModelConnection>(`/ai/connections/${connectionId}/consent`, { granted });
}

export type ListModelsParams = {
  connection_id?: string;
  enabled?: boolean;
  is_local?: boolean;
  limit?: number;
  offset?: number;
};

/** `GET /ai/models` */
export function listModels(params?: ListModelsParams): Promise<Paginated<AiModel>> {
  return apiClient.get<Paginated<AiModel>>("/ai/models", { query: params });
}

/** `GET /ai/models/selectable` — modelos activos listos para el chat. */
export function listSelectableModels(): Promise<Paginated<AiModel>> {
  return apiClient.get<Paginated<AiModel>>("/ai/models/selectable", {
    query: { limit: 100 },
  });
}

/** `PATCH /ai/models/{model_id}` */
export function updateModel(modelId: string, input: UpdateModelInput): Promise<AiModel> {
  return apiClient.patch<AiModel>(`/ai/models/${modelId}`, input);
}

/** `POST /ai/chat` — envía un mensaje y persiste la respuesta en la conversación. */
export function chat(input: ChatInput): Promise<ChatResponse> {
  return apiClient.post<ChatResponse>("/ai/chat", input, { timeoutMs: 180_000 });
}

export type ListWritingProfilesParams = {
  limit?: number;
  offset?: number;
};

/** `GET /ai/writing-profiles` — perfiles de escritura globales (Fase 8, ADR-0020). */
export function listWritingProfiles(
  params?: ListWritingProfilesParams,
): Promise<Paginated<AiWritingProfile>> {
  return apiClient.get<Paginated<AiWritingProfile>>("/ai/writing-profiles", { query: params });
}

/** `POST /ai/writing-profiles` */
export function createWritingProfile(
  input: CreateWritingProfileInput,
  idempotencyKey?: string,
): Promise<AiWritingProfile> {
  return apiClient.post<AiWritingProfile>("/ai/writing-profiles", input, { idempotencyKey });
}

/** `GET /ai/writing-profiles/{profile_id}` */
export function getWritingProfile(profileId: string): Promise<AiWritingProfile> {
  return apiClient.get<AiWritingProfile>(`/ai/writing-profiles/${profileId}`);
}

/** `PATCH /ai/writing-profiles/{profile_id}` */
export function updateWritingProfile(
  profileId: string,
  input: UpdateWritingProfileInput,
): Promise<AiWritingProfile> {
  return apiClient.patch<AiWritingProfile>(`/ai/writing-profiles/${profileId}`, input);
}

/** `DELETE /ai/writing-profiles/{profile_id}?confirm=true` */
export function deleteWritingProfile(profileId: string, confirm = true): Promise<void> {
  return apiClient.delete<void>(`/ai/writing-profiles/${profileId}`, { query: { confirm } });
}

/**
 * `POST /ai/orchestrate` — ejecuta el pipeline multiagente (razonamiento, escritura y
 * revisión) y persiste únicamente el mensaje final del asistente (Fase 8, ADR-0020).
 */
export function orchestrate(input: OrchestrateInput): Promise<OrchestrateResponse> {
  return apiClient.post<OrchestrateResponse>("/ai/orchestrate", input, { timeoutMs: 300_000 });
}

/** `GET /ai/tools` — catálogo de las 13 herramientas narrativas (Fase 7.1). */
export function listNarrativeTools(): Promise<NarrativeTool[]> {
  return apiClient.get<NarrativeTool[]>("/ai/tools");
}

/** `POST /ai/tools/run` — ejecuta una herramienta narrativa (Fase 7.1). */
export function runNarrativeTool(
  input: NarrativeToolRunInput,
): Promise<NarrativeToolRunResponse> {
  return apiClient.post<NarrativeToolRunResponse>("/ai/tools/run", input, {
    timeoutMs: 180_000,
  });
}

/**
 * `POST /ai/prompt-improver/improve` — mejora una petición informal sin generar
 * contenido narrativo ni persistir nada (Fase 7.2).
 */
export function improvePrompt(input: PromptImproveInput): Promise<PromptImproveResponse> {
  return apiClient.post<PromptImproveResponse>("/ai/prompt-improver/improve", input, {
    timeoutMs: 60_000,
  });
}

export type ListPromptTemplatesParams = {
  story_id?: string;
  limit?: number;
  offset?: number;
};

/** `GET /ai/prompt-templates` */
export function listPromptTemplates(
  params?: ListPromptTemplatesParams,
): Promise<Paginated<PromptTemplate>> {
  return apiClient.get<Paginated<PromptTemplate>>("/ai/prompt-templates", { query: params });
}

/** `POST /ai/prompt-templates` */
export function createPromptTemplate(input: CreatePromptTemplateInput): Promise<PromptTemplate> {
  return apiClient.post<PromptTemplate>("/ai/prompt-templates", input);
}

/** `PATCH /ai/prompt-templates/{template_id}` */
export function updatePromptTemplate(
  templateId: string,
  input: UpdatePromptTemplateInput,
): Promise<PromptTemplate> {
  return apiClient.patch<PromptTemplate>(`/ai/prompt-templates/${templateId}`, input);
}

/** `DELETE /ai/prompt-templates/{template_id}?confirm=true` */
export function deletePromptTemplate(templateId: string, confirm = true): Promise<void> {
  return apiClient.delete<void>(`/ai/prompt-templates/${templateId}`, { query: { confirm } });
}
