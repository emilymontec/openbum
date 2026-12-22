import type { PersistenceInfo } from "./api";

/** Tipos del dominio de memoria narrativa y resúmenes (Fase 4). */

export type MemoryScope = "story" | "conversation";
export type MemoryStatus =
  | "canon_confirmed"
  | "stable"
  | "temporary"
  | "contextual"
  | "hypothesis"
  | "pending_approval"
  | "discarded";
export type MemoryAuthor = "user" | "ai" | "import";
export type MemoryEntryType =
  | "rule"
  | "character"
  | "relationship"
  | "event"
  | "fact"
  | "instruction"
  | "note"
  | "other";

/** Un registro del historial de cambios de una entrada (`memory_service.history_snapshot`). */
export interface MemoryHistoryEntry {
  at: string;
  by: MemoryAuthor;
  change: string;
  previous_content: string;
  previous_status: MemoryStatus;
}

export interface MemoryEntry {
  id: string;
  story_id: string;
  conversation_id: string | null;
  scope: MemoryScope;
  entry_type: MemoryEntryType;
  status: MemoryStatus;
  content: string;
  source: string | null;
  author: MemoryAuthor;
  approved: boolean;
  approved_at: string | null;
  classification_notes: string[];
  related_entry_ids: string[];
  history: MemoryHistoryEntry[];
  created_at: string;
  updated_at: string;
}

export interface CreateMemoryEntryInput {
  content: string;
  entry_type?: MemoryEntryType;
  requested_status?: MemoryStatus | null;
  author?: MemoryAuthor;
  source?: string | null;
}

export interface Classification {
  decision: "auto_apply" | "propose";
  reasons: string[];
  contradictions: string[];
  notes: string[];
}

export interface CreateMemoryEntryResponse {
  entry: MemoryEntry;
  classification: Classification;
  persistence: PersistenceInfo;
}

export type ManualMemoryStatus =
  | "canon_confirmed"
  | "stable"
  | "temporary"
  | "contextual"
  | "hypothesis"
  | "discarded";

export interface UpdateMemoryEntryInput {
  content?: string;
  entry_type?: MemoryEntryType;
  status?: ManualMemoryStatus;
}

export interface ApproveMemoryEntryInput {
  content?: string | null;
  status?: "canon_confirmed" | "stable" | "temporary" | "contextual" | null;
}

export interface RejectMemoryEntryInput {
  reason?: string | null;
}

export interface PromoteMemoryEntryInput {
  status?: "canon_confirmed" | "stable";
}

export interface ConversationSummary {
  conversation_id: string;
  summary: string | null;
  summary_version: number;
  summarized_through_sequence: number;
  summary_updated_at: string | null;
}

export interface RegenerateSummaryInput {
  model_id?: string | null;
}

/** Cuerpo de `PATCH /conversations/{conversation_id}/summary` (Fase 4.4). */
export interface UpdateSummaryInput {
  summary: string;
}
