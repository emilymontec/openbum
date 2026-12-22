import { apiClient } from "./apiClient";
import type { Paginated } from "@/types/api";
import type {
  Conversation,
  ConversationActivityItem,
  ConversationStatus,
  ConversationUpdateResponse,
  CreateConversationInput,
  CreateConversationResponse,
  CreateMessageInput,
  CreateMessageResponse,
  Message,
  UpdateConversationInput,
  UpdateMessageInput,
  UpdateMessageResponse,
} from "@/types/conversation";

/** Conversaciones, mensajes y actividad (sección 9 del contrato). */

export type ListConversationsParams = {
  status?: ConversationStatus;
  q?: string;
  limit?: number;
  offset?: number;
  sort?: string;
};

/** `GET /stories/{story_id}/conversations` */
export function listConversations(
  storyId: string,
  params?: ListConversationsParams,
): Promise<Paginated<Conversation>> {
  return apiClient.get<Paginated<Conversation>>(`/stories/${storyId}/conversations`, {
    query: params,
  });
}

/** `POST /stories/{story_id}/conversations` */
export function createConversation(
  storyId: string,
  input: CreateConversationInput,
): Promise<CreateConversationResponse> {
  return apiClient.post<CreateConversationResponse>(`/stories/${storyId}/conversations`, input);
}

/** `GET /stories/{story_id}/conversations/{conversation_id}` */
export function getConversation(
  storyId: string,
  conversationId: string,
): Promise<Conversation> {
  return apiClient.get<Conversation>(`/stories/${storyId}/conversations/${conversationId}`);
}

/** `PATCH /stories/{story_id}/conversations/{conversation_id}` */
export function updateConversation(
  storyId: string,
  conversationId: string,
  input: UpdateConversationInput,
): Promise<ConversationUpdateResponse> {
  return apiClient.patch<ConversationUpdateResponse>(
    `/stories/${storyId}/conversations/${conversationId}`,
    input,
  );
}

/** `POST /stories/{story_id}/conversations/{conversation_id}/archive` */
export function archiveConversation(
  storyId: string,
  conversationId: string,
): Promise<Conversation> {
  return apiClient.post<Conversation>(
    `/stories/${storyId}/conversations/${conversationId}/archive`,
  );
}

/** `POST /stories/{story_id}/conversations/{conversation_id}/restore` */
export function restoreConversation(
  storyId: string,
  conversationId: string,
): Promise<Conversation> {
  return apiClient.post<Conversation>(
    `/stories/${storyId}/conversations/${conversationId}/restore`,
  );
}

/** `DELETE /stories/{story_id}/conversations/{conversation_id}?confirm=true` */
export function deleteConversation(
  storyId: string,
  conversationId: string,
  confirm = true,
): Promise<void> {
  return apiClient.delete<void>(`/stories/${storyId}/conversations/${conversationId}`, {
    query: { confirm },
  });
}

export type ListMessagesParams = {
  limit?: number;
  offset?: number;
  order?: "asc" | "desc";
};

/** `GET /stories/{story_id}/conversations/{conversation_id}/messages` */
export function listMessages(
  storyId: string,
  conversationId: string,
  params?: ListMessagesParams,
): Promise<Paginated<Message>> {
  return apiClient.get<Paginated<Message>>(
    `/stories/${storyId}/conversations/${conversationId}/messages`,
    { query: params },
  );
}

/** `POST /stories/{story_id}/conversations/{conversation_id}/messages` */
export function createMessage(
  storyId: string,
  conversationId: string,
  input: CreateMessageInput,
): Promise<CreateMessageResponse> {
  return apiClient.post<CreateMessageResponse>(
    `/stories/${storyId}/conversations/${conversationId}/messages`,
    input,
  );
}

/** `PATCH /stories/{story_id}/conversations/{conversation_id}/messages/{message_id}` */
export function updateMessage(
  storyId: string,
  conversationId: string,
  messageId: string,
  input: UpdateMessageInput,
): Promise<UpdateMessageResponse> {
  return apiClient.patch<UpdateMessageResponse>(
    `/stories/${storyId}/conversations/${conversationId}/messages/${messageId}`,
    input,
  );
}

/** `DELETE /stories/{story_id}/conversations/{conversation_id}/messages/{message_id}?confirm=true` */
export function deleteMessage(
  storyId: string,
  conversationId: string,
  messageId: string,
  confirm = true,
): Promise<void> {
  return apiClient.delete<void>(
    `/stories/${storyId}/conversations/${conversationId}/messages/${messageId}`,
    { query: { confirm } },
  );
}

export type ListActivityParams = {
  limit?: number;
  offset?: number;
};

/** `GET /stories/{story_id}/activity` */
export function getStoryActivity(
  storyId: string,
  params?: ListActivityParams,
): Promise<Paginated<ConversationActivityItem>> {
  return apiClient.get<Paginated<ConversationActivityItem>>(`/stories/${storyId}/activity`, {
    query: params,
  });
}
