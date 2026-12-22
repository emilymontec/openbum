import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  archiveConversation,
  createConversation,
  createMessage,
  deleteConversation,
  deleteMessage,
  getConversation,
  getStoryActivity,
  listConversations,
  listMessages,
  restoreConversation,
  updateConversation,
  updateMessage,
} from "@/services/conversationsApi";
import type {
  ListActivityParams,
  ListConversationsParams,
  ListMessagesParams,
} from "@/services/conversationsApi";
import type {
  CreateConversationInput,
  CreateMessageInput,
  UpdateConversationInput,
  UpdateMessageInput,
} from "@/types/conversation";

export const conversationKeys = {
  all: ["conversations"] as const,
  list: (storyId: string, params: ListConversationsParams) =>
    ["conversations", "list", storyId, params] as const,
  detail: (storyId: string, conversationId: string) =>
    ["conversations", "detail", storyId, conversationId] as const,
  messages: (storyId: string, conversationId: string, params: ListMessagesParams) =>
    ["conversations", "messages", storyId, conversationId, params] as const,
  activity: (storyId: string, params: ListActivityParams) =>
    ["conversations", "activity", storyId, params] as const,
};

function invalidateConversationScope(
  queryClient: ReturnType<typeof useQueryClient>,
  storyId: string,
) {
  void queryClient.invalidateQueries({ queryKey: ["conversations"] });
  void queryClient.invalidateQueries({ queryKey: ["conversations", "list", storyId] });
  void queryClient.invalidateQueries({ queryKey: ["conversations", "activity", storyId] });
}

export function useConversations(storyId: string | undefined, params: ListConversationsParams) {
  return useQuery({
    queryKey: conversationKeys.list(storyId ?? "", params),
    queryFn: () => listConversations(storyId as string, params),
    enabled: Boolean(storyId),
  });
}

export function useConversation(storyId: string | undefined, conversationId: string | undefined) {
  return useQuery({
    queryKey: conversationKeys.detail(storyId ?? "", conversationId ?? ""),
    queryFn: () => getConversation(storyId as string, conversationId as string),
    enabled: Boolean(storyId && conversationId),
  });
}

export function useMessages(
  storyId: string | undefined,
  conversationId: string | undefined,
  params: ListMessagesParams = { limit: 200, order: "asc" },
) {
  return useQuery({
    queryKey: conversationKeys.messages(storyId ?? "", conversationId ?? "", params),
    queryFn: () => listMessages(storyId as string, conversationId as string, params),
    enabled: Boolean(storyId && conversationId),
  });
}

export function useStoryActivity(storyId: string | undefined, params: ListActivityParams) {
  return useQuery({
    queryKey: conversationKeys.activity(storyId ?? "", params),
    queryFn: () => getStoryActivity(storyId as string, params),
    enabled: Boolean(storyId),
  });
}

export function useCreateConversation(storyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: CreateConversationInput) => createConversation(storyId, input),
    onSuccess: () => invalidateConversationScope(queryClient, storyId),
  });
}

export function useUpdateConversation(storyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      conversationId,
      input,
    }: {
      conversationId: string;
      input: UpdateConversationInput;
    }) => updateConversation(storyId, conversationId, input),
    onSuccess: () => invalidateConversationScope(queryClient, storyId),
  });
}

export function useArchiveConversation(storyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (conversationId: string) => archiveConversation(storyId, conversationId),
    onSuccess: () => invalidateConversationScope(queryClient, storyId),
  });
}

export function useRestoreConversation(storyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (conversationId: string) => restoreConversation(storyId, conversationId),
    onSuccess: () => invalidateConversationScope(queryClient, storyId),
  });
}

export function useDeleteConversation(storyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (conversationId: string) => deleteConversation(storyId, conversationId, true),
    onSuccess: () => invalidateConversationScope(queryClient, storyId),
  });
}

export function useCreateMessage(storyId: string, conversationId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: CreateMessageInput) => createMessage(storyId, conversationId, input),
    onSuccess: () => invalidateConversationScope(queryClient, storyId),
  });
}

export function useUpdateMessage(storyId: string, conversationId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      messageId,
      input,
    }: {
      messageId: string;
      input: UpdateMessageInput;
    }) => updateMessage(storyId, conversationId, messageId, input),
    onSuccess: () => invalidateConversationScope(queryClient, storyId),
  });
}

export function useDeleteMessage(storyId: string, conversationId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (messageId: string) =>
      deleteMessage(storyId, conversationId, messageId, true),
    onSuccess: () => invalidateConversationScope(queryClient, storyId),
  });
}
