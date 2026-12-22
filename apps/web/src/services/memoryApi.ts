import { apiClient } from "./apiClient";
import type { Paginated } from "@/types/api";
import type {
  ApproveMemoryEntryInput,
  ConversationSummary,
  CreateMemoryEntryInput,
  CreateMemoryEntryResponse,
  MemoryEntry,
  MemoryEntryType,
  MemoryScope,
  MemoryStatus,
  PromoteMemoryEntryInput,
  RegenerateSummaryInput,
  RejectMemoryEntryInput,
  UpdateMemoryEntryInput,
  UpdateSummaryInput,
} from "@/types/memory";

export type ListMemoryParams = {
  scope?: MemoryScope;
  conversation_id?: string;
  entry_type?: MemoryEntryType;
  status?: MemoryStatus;
  q?: string;
  limit?: number;
  offset?: number;
};

/** `GET /stories/{story_id}/memory` */
export function listMemory(
  storyId: string,
  params?: ListMemoryParams,
): Promise<Paginated<MemoryEntry>> {
  return apiClient.get<Paginated<MemoryEntry>>(`/stories/${storyId}/memory`, { query: params });
}

/** `POST /stories/{story_id}/memory` — memoria compartida de la Historia. */
export function createStoryMemory(
  storyId: string,
  input: CreateMemoryEntryInput,
): Promise<CreateMemoryEntryResponse> {
  return apiClient.post<CreateMemoryEntryResponse>(`/stories/${storyId}/memory`, input);
}

/** `POST /stories/{story_id}/conversations/{conversation_id}/memory` */
export function createConversationMemory(
  storyId: string,
  conversationId: string,
  input: CreateMemoryEntryInput,
): Promise<CreateMemoryEntryResponse> {
  return apiClient.post<CreateMemoryEntryResponse>(
    `/stories/${storyId}/conversations/${conversationId}/memory`,
    input,
  );
}

/** `GET /stories/{story_id}/memory/{entry_id}` */
export function getMemoryEntry(storyId: string, entryId: string): Promise<MemoryEntry> {
  return apiClient.get<MemoryEntry>(`/stories/${storyId}/memory/${entryId}`);
}

/** `PATCH /stories/{story_id}/memory/{entry_id}` */
export function updateMemoryEntry(
  storyId: string,
  entryId: string,
  input: UpdateMemoryEntryInput,
): Promise<MemoryEntry> {
  return apiClient.patch<MemoryEntry>(`/stories/${storyId}/memory/${entryId}`, input);
}

/** `DELETE /stories/{story_id}/memory/{entry_id}?confirm=true` — descarta, no borra. */
export function discardMemoryEntry(storyId: string, entryId: string): Promise<MemoryEntry> {
  return apiClient.delete<MemoryEntry>(`/stories/${storyId}/memory/${entryId}`, {
    query: { confirm: true },
  });
}

/** `POST /stories/{story_id}/memory/{entry_id}/approve` */
export function approveMemoryEntry(
  storyId: string,
  entryId: string,
  input: ApproveMemoryEntryInput = {},
): Promise<MemoryEntry> {
  return apiClient.post<MemoryEntry>(`/stories/${storyId}/memory/${entryId}/approve`, input);
}

/** `POST /stories/{story_id}/memory/{entry_id}/reject` */
export function rejectMemoryEntry(
  storyId: string,
  entryId: string,
  input: RejectMemoryEntryInput = {},
): Promise<MemoryEntry> {
  return apiClient.post<MemoryEntry>(`/stories/${storyId}/memory/${entryId}/reject`, input);
}

/** `POST /stories/{story_id}/memory/{entry_id}/promote` — nota de conversación a Historia. */
export function promoteMemoryEntry(
  storyId: string,
  entryId: string,
  input: PromoteMemoryEntryInput = {},
): Promise<CreateMemoryEntryResponse> {
  return apiClient.post<CreateMemoryEntryResponse>(
    `/stories/${storyId}/memory/${entryId}/promote`,
    input,
  );
}

/** `GET /stories/{story_id}/conversations/{conversation_id}/summary` */
export function getConversationSummary(
  storyId: string,
  conversationId: string,
): Promise<ConversationSummary> {
  return apiClient.get<ConversationSummary>(
    `/stories/${storyId}/conversations/${conversationId}/summary`,
  );
}

/** `PATCH /stories/{story_id}/conversations/{conversation_id}/summary` — corrección manual. */
export function updateConversationSummary(
  storyId: string,
  conversationId: string,
  input: UpdateSummaryInput,
): Promise<ConversationSummary> {
  return apiClient.patch<ConversationSummary>(
    `/stories/${storyId}/conversations/${conversationId}/summary`,
    input,
  );
}

/** `POST /stories/{story_id}/conversations/{conversation_id}/summary/regenerate` */
export function regenerateConversationSummary(
  storyId: string,
  conversationId: string,
  input: RegenerateSummaryInput = {},
): Promise<ConversationSummary> {
  return apiClient.post<ConversationSummary>(
    `/stories/${storyId}/conversations/${conversationId}/summary/regenerate`,
    input,
  );
}
