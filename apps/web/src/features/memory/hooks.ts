import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  approveMemoryEntry,
  createConversationMemory,
  createStoryMemory,
  discardMemoryEntry,
  getConversationSummary,
  getMemoryEntry,
  listMemory,
  promoteMemoryEntry,
  regenerateConversationSummary,
  rejectMemoryEntry,
  updateConversationSummary,
  updateMemoryEntry,
} from "@/services/memoryApi";
import type { ListMemoryParams } from "@/services/memoryApi";
import type {
  ApproveMemoryEntryInput,
  CreateMemoryEntryInput,
  PromoteMemoryEntryInput,
  RegenerateSummaryInput,
  RejectMemoryEntryInput,
  UpdateMemoryEntryInput,
  UpdateSummaryInput,
} from "@/types/memory";

export const memoryKeys = {
  list: (storyId: string, params: ListMemoryParams) => ["memory", storyId, "list", params] as const,
  all: (storyId: string) => ["memory", storyId] as const,
  entry: (storyId: string, entryId: string) => ["memory", storyId, "entry", entryId] as const,
  summary: (storyId: string, conversationId: string) =>
    ["memory", storyId, "summary", conversationId] as const,
};

export function useMemoryEntries(storyId: string | undefined, params: ListMemoryParams) {
  return useQuery({
    queryKey: memoryKeys.list(storyId ?? "", params),
    queryFn: () => listMemory(storyId as string, params),
    enabled: Boolean(storyId),
  });
}

/** Un único recuerdo, para seguir un enlace navegable desde `related_entry_ids`. */
export function useMemoryEntry(storyId: string, entryId: string | undefined, enabled: boolean) {
  return useQuery({
    queryKey: memoryKeys.entry(storyId, entryId ?? ""),
    queryFn: () => getMemoryEntry(storyId, entryId as string),
    enabled: enabled && Boolean(entryId),
  });
}

export function useCreateStoryMemory(storyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: CreateMemoryEntryInput) => createStoryMemory(storyId, input),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: memoryKeys.all(storyId) });
    },
  });
}

export function useCreateConversationMemory(storyId: string, conversationId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: CreateMemoryEntryInput) =>
      createConversationMemory(storyId, conversationId, input),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: memoryKeys.all(storyId) });
    },
  });
}

export function useUpdateMemoryEntry(storyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ entryId, input }: { entryId: string; input: UpdateMemoryEntryInput }) =>
      updateMemoryEntry(storyId, entryId, input),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: memoryKeys.all(storyId) });
    },
  });
}

export function useDiscardMemoryEntry(storyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (entryId: string) => discardMemoryEntry(storyId, entryId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: memoryKeys.all(storyId) });
    },
  });
}

export function useApproveMemoryEntry(storyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ entryId, input }: { entryId: string; input?: ApproveMemoryEntryInput }) =>
      approveMemoryEntry(storyId, entryId, input),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: memoryKeys.all(storyId) });
    },
  });
}

export function useRejectMemoryEntry(storyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ entryId, input }: { entryId: string; input?: RejectMemoryEntryInput }) =>
      rejectMemoryEntry(storyId, entryId, input),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: memoryKeys.all(storyId) });
    },
  });
}

export function usePromoteMemoryEntry(storyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ entryId, input }: { entryId: string; input?: PromoteMemoryEntryInput }) =>
      promoteMemoryEntry(storyId, entryId, input),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: memoryKeys.all(storyId) });
    },
  });
}

export function useConversationSummary(storyId: string | undefined, conversationId: string | undefined) {
  return useQuery({
    queryKey: memoryKeys.summary(storyId ?? "", conversationId ?? ""),
    queryFn: () => getConversationSummary(storyId as string, conversationId as string),
    enabled: Boolean(storyId) && Boolean(conversationId),
  });
}

export function useRegenerateConversationSummary(storyId: string, conversationId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input?: RegenerateSummaryInput) =>
      regenerateConversationSummary(storyId, conversationId, input),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: memoryKeys.summary(storyId, conversationId) });
    },
  });
}

/** Corrección manual del texto del resumen (Fase 4.4): no regenera por IA. */
export function useUpdateConversationSummary(storyId: string, conversationId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: UpdateSummaryInput) =>
      updateConversationSummary(storyId, conversationId, input),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: memoryKeys.summary(storyId, conversationId) });
    },
  });
}
