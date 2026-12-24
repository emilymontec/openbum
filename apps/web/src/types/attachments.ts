export type AttachmentFormat =
  | "txt"
  | "markdown"
  | "pdf"
  | "docx"
  | "rtf"
  | "epub"
  | "image"
  | "other";

export type AttachmentStatus = "uploaded" | "processing" | "processed" | "failed";

export interface Attachment {
  id: string;
  story_id: string | null;
  fandom_id: string | null;
  conversation_id: string | null;
  filename: string;
  declared_mime_type: string | null;
  format: AttachmentFormat;
  size_bytes: number;
  status: AttachmentStatus;
  error_message: string | null;
  extension_mismatch: boolean;
  version: number;
  created_at: string;
  updated_at: string;
}

export interface AttachmentChunk {
  id: string;
  attachment_id: string;
  chunk_index: number;
  content: string;
  char_start: number;
  char_end: number;
  page_number: number | null;
  created_at: string;
}

export interface AttachmentSearchHit {
  attachment: Attachment;
  chunk: AttachmentChunk;
}

export interface AttachmentsAiConsent {
  story_id: string;
  attachments_ai_consent: boolean;
}

export interface AttachmentsPage {
  items: Attachment[];
  total: number;
  limit: number;
  offset: number;
}
