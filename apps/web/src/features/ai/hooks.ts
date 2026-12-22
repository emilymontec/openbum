import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  chat,
  createConnection,
  createPromptTemplate,
  createWritingProfile,
  deleteConnection,
  deletePromptTemplate,
  deleteWritingProfile,
  getConnection,
  getWritingProfile,
  improvePrompt,
  listConnections,
  listModels,
  listNarrativeTools,
  listPromptTemplates,
  listSelectableModels,
  listWritingProfiles,
  orchestrate,
  probeConnection,
  runNarrativeTool,
  setRemoteConsent,
  updateConnection,
  updateModel,
  updatePromptTemplate,
  updateWritingProfile,
} from "@/services/aiApi";
import type {
  ListConnectionsParams,
  ListModelsParams,
  ListPromptTemplatesParams,
  ListWritingProfilesParams,
} from "@/services/aiApi";
import type {
  ChatInput,
  CreateConnectionInput,
  CreatePromptTemplateInput,
  CreateWritingProfileInput,
  NarrativeToolRunInput,
  OrchestrateInput,
  PromptImproveInput,
  UpdateConnectionInput,
  UpdateModelInput,
  UpdatePromptTemplateInput,
  UpdateWritingProfileInput,
} from "@/types/ai";

export const aiKeys = {
  all: ["ai"] as const,
  connections: (params: ListConnectionsParams) => ["ai", "connections", params] as const,
  connection: (id: string) => ["ai", "connections", "detail", id] as const,
  models: (params: ListModelsParams) => ["ai", "models", params] as const,
  selectable: () => ["ai", "models", "selectable"] as const,
  writingProfiles: (params: ListWritingProfilesParams) =>
    ["ai", "writing-profiles", params] as const,
  writingProfile: (id: string) => ["ai", "writing-profiles", "detail", id] as const,
  tools: () => ["ai", "tools"] as const,
  promptTemplates: (params: ListPromptTemplatesParams) =>
    ["ai", "prompt-templates", params] as const,
};

function invalidateAi(queryClient: ReturnType<typeof useQueryClient>) {
  void queryClient.invalidateQueries({ queryKey: ["ai"] });
}

export function useConnections(params: ListConnectionsParams = { limit: 50 }) {
  return useQuery({
    queryKey: aiKeys.connections(params),
    queryFn: () => listConnections(params),
  });
}

export function useConnection(connectionId: string | undefined) {
  return useQuery({
    queryKey: aiKeys.connection(connectionId ?? ""),
    queryFn: () => getConnection(connectionId as string),
    enabled: Boolean(connectionId),
  });
}

export function useModels(params: ListModelsParams = { limit: 100 }) {
  return useQuery({
    queryKey: aiKeys.models(params),
    queryFn: () => listModels(params),
  });
}

export function useSelectableModels() {
  return useQuery({
    queryKey: aiKeys.selectable(),
    queryFn: () => listSelectableModels(),
  });
}

export function useCreateConnection() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      input,
      idempotencyKey,
    }: {
      input: CreateConnectionInput;
      idempotencyKey?: string;
    }) => createConnection(input, idempotencyKey),
    onSuccess: () => invalidateAi(queryClient),
  });
}

export function useUpdateConnection() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      connectionId,
      input,
    }: {
      connectionId: string;
      input: UpdateConnectionInput;
    }) => updateConnection(connectionId, input),
    onSuccess: () => invalidateAi(queryClient),
  });
}

export function useDeleteConnection() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (connectionId: string) => deleteConnection(connectionId, true),
    onSuccess: () => invalidateAi(queryClient),
  });
}

export function useProbeConnection() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (connectionId: string) => probeConnection(connectionId),
    onSuccess: () => invalidateAi(queryClient),
  });
}

export function useSetRemoteConsent() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ connectionId, granted }: { connectionId: string; granted: boolean }) =>
      setRemoteConsent(connectionId, granted),
    onSuccess: () => invalidateAi(queryClient),
  });
}

export function useUpdateModel() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ modelId, input }: { modelId: string; input: UpdateModelInput }) =>
      updateModel(modelId, input),
    onSuccess: () => invalidateAi(queryClient),
  });
}

/** Envía un mensaje a un modelo y refresca el historial persistido. */
export function useAiChat(storyId: string, conversationId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: ChatInput) => chat(input),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["conversations"] });
      void queryClient.invalidateQueries({ queryKey: ["conversations", "messages"] });
      void queryClient.invalidateQueries({ queryKey: ["conversations", "list", storyId] });
      void queryClient.invalidateQueries({
        queryKey: ["conversations", "detail", storyId, conversationId],
      });
    },
  });
}

export function useWritingProfiles(params: ListWritingProfilesParams = { limit: 100 }) {
  return useQuery({
    queryKey: aiKeys.writingProfiles(params),
    queryFn: () => listWritingProfiles(params),
  });
}

export function useWritingProfile(profileId: string | undefined) {
  return useQuery({
    queryKey: aiKeys.writingProfile(profileId ?? ""),
    queryFn: () => getWritingProfile(profileId as string),
    enabled: Boolean(profileId),
  });
}

export function useCreateWritingProfile() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      input,
      idempotencyKey,
    }: {
      input: CreateWritingProfileInput;
      idempotencyKey?: string;
    }) => createWritingProfile(input, idempotencyKey),
    onSuccess: () => invalidateAi(queryClient),
  });
}

export function useUpdateWritingProfile() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      profileId,
      input,
    }: {
      profileId: string;
      input: UpdateWritingProfileInput;
    }) => updateWritingProfile(profileId, input),
    onSuccess: () => invalidateAi(queryClient),
  });
}

export function useDeleteWritingProfile() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (profileId: string) => deleteWritingProfile(profileId, true),
    onSuccess: () => invalidateAi(queryClient),
  });
}

/**
 * Ejecuta el pipeline multiagente (razonamiento, escritura y revisión) y refresca el
 * historial persistido. Solo se guarda el mensaje final del asistente (Fase 8, ADR-0020).
 */
export function useOrchestrate(storyId: string, conversationId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: OrchestrateInput) => orchestrate(input),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["conversations"] });
      void queryClient.invalidateQueries({ queryKey: ["conversations", "messages"] });
      void queryClient.invalidateQueries({ queryKey: ["conversations", "list", storyId] });
      void queryClient.invalidateQueries({
        queryKey: ["conversations", "detail", storyId, conversationId],
      });
    },
  });
}

/** Catálogo fijo de las 13 herramientas narrativas del chat (Fase 7.1). */
export function useNarrativeTools() {
  return useQuery({
    queryKey: aiKeys.tools(),
    queryFn: () => listNarrativeTools(),
    staleTime: Infinity,
  });
}

/** Ejecuta una herramienta narrativa y, si se persiste, refresca el historial. */
export function useRunNarrativeTool(storyId: string, conversationId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: NarrativeToolRunInput) => runNarrativeTool(input),
    onSuccess: (response) => {
      if (!response.persisted) {
        return;
      }
      void queryClient.invalidateQueries({ queryKey: ["conversations"] });
      void queryClient.invalidateQueries({ queryKey: ["conversations", "messages"] });
      void queryClient.invalidateQueries({ queryKey: ["conversations", "list", storyId] });
      void queryClient.invalidateQueries({
        queryKey: ["conversations", "detail", storyId, conversationId],
      });
    },
  });
}

/**
 * Mejora una petición informal (Fase 7.2). Nunca invalida conversaciones ni
 * memoria: no persiste nada por sí sola.
 */
export function useImprovePrompt() {
  return useMutation({
    mutationFn: (input: PromptImproveInput) => improvePrompt(input),
  });
}

export function usePromptTemplates(params: ListPromptTemplatesParams = { limit: 50 }) {
  return useQuery({
    queryKey: aiKeys.promptTemplates(params),
    queryFn: () => listPromptTemplates(params),
  });
}

function invalidatePromptTemplates(queryClient: ReturnType<typeof useQueryClient>) {
  void queryClient.invalidateQueries({ queryKey: ["ai", "prompt-templates"] });
}

export function useCreatePromptTemplate() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: CreatePromptTemplateInput) => createPromptTemplate(input),
    onSuccess: () => invalidatePromptTemplates(queryClient),
  });
}

export function useUpdatePromptTemplate() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      templateId,
      input,
    }: {
      templateId: string;
      input: UpdatePromptTemplateInput;
    }) => updatePromptTemplate(templateId, input),
    onSuccess: () => invalidatePromptTemplates(queryClient),
  });
}

export function useDeletePromptTemplate() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (templateId: string) => deletePromptTemplate(templateId, true),
    onSuccess: () => invalidatePromptTemplates(queryClient),
  });
}
