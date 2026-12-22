import type { PersistenceInfo } from "./api";

/** Tipos del dominio de conversaciones y mensajes (sección 9 del contrato). */

export type ConversationStatus = "active" | "archived";
export type MessageRole = "user" | "assistant" | "system";
export type MessageState = "pending" | "generating" | "completed" | "error" | "cancelled";

export interface Conversation {
  id: string;
  story_id: string;
  title: string;
  purpose: string | null;
  status: ConversationStatus;
  summary: string | null;
  summary_version: number;
  message_count: number;
  created_at: string;
  updated_at: string;
  last_activity_at: string;
}

export interface CreateConversationInput {
  title: string;
  purpose?: string | null;
}

export interface UpdateConversationInput {
  title?: string;
  purpose?: string | null;
}

/** Respuesta de `POST /stories/{story_id}/conversations`: incluye persistencia. */
export interface CreateConversationResponse {
  conversation: Conversation;
  persistence: PersistenceInfo;
}

/** Respuesta de `PATCH /stories/{story_id}/conversations/{id}`. */
export type ConversationUpdateResponse = Conversation & { persistence?: PersistenceInfo };

export interface Message {
  id: string;
  conversation_id: string;
  story_id: string;
  role: MessageRole;
  content: string;
  state: MessageState;
  model_name: string | null;
  metadata: Record<string, unknown>;
  sequence: number;
  created_at: string;
  updated_at: string;
}

export interface CreateMessageInput {
  role?: MessageRole;
  content?: string;
  state?: MessageState;
  model_name?: string | null;
  metadata?: Record<string, unknown>;
}

export interface UpdateMessageInput {
  content?: string;
  state?: MessageState;
  model_name?: string | null;
  metadata?: Record<string, unknown>;
}

/** Respuesta de `POST .../messages`: incluye el bloque de persistencia. */
export interface CreateMessageResponse {
  message: Message;
  persistence: PersistenceInfo;
}

/** Respuesta de `PATCH .../messages/{message_id}`. */
export type UpdateMessageResponse = Message & { persistence?: PersistenceInfo };

/** Entrada de actividad reciente de una Historia (`GET /stories/{id}/activity`). */
export interface ConversationActivityItem {
  conversation_id: string;
  conversation_title: string;
  status: ConversationStatus;
  message_count: number;
  last_activity_at: string;
}
