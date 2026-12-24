import { apiClient } from "./apiClient";
import type {
  Attachment,
  AttachmentChunk,
  AttachmentsAiConsent,
  AttachmentSearchHit,
  AttachmentsPage,
} from "@/types/attachments";

/**
 * Cliente de la API de adjuntos (Fase 9, sección 6.9). Un adjunto cuelga
 * siempre de una Historia o de un fandom, nunca de una ruta global: por eso
 * cada función recibe explícitamente el `storyId` o el `fandomId`.
 */

const storyBase = (storyId: string) => `/stories/${storyId}/attachments`;
const fandomBase = (fandomId: string) => `/fandoms/${fandomId}/attachments`;

// --- Adjuntos de una Historia ----------------------------------------------

export function uploadStoryAttachment(
  storyId: string,
  file: File,
  conversationId?: string | null
): Promise<Attachment> {
  const form = new FormData();
  form.append("file", file);
  return apiClient.postForm<Attachment>(storyBase(storyId), form, {
    query: { conversation_id: conversationId ?? undefined },
  });
}

export function listStoryAttachments(
  storyId: string,
  params: { conversationId?: string | null; limit?: number; offset?: number } = {}
): Promise<AttachmentsPage> {
  return apiClient.get<AttachmentsPage>(storyBase(storyId), {
    query: {
      conversation_id: params.conversationId ?? undefined,
      limit: params.limit,
      offset: params.offset,
    },
  });
}

export function searchStoryAttachments(
  storyId: string,
  q: string,
  params: { conversationId?: string | null; limit?: number } = {}
): Promise<AttachmentSearchHit[]> {
  return apiClient.get<AttachmentSearchHit[]>(`${storyBase(storyId)}/search`, {
    query: { q, conversation_id: params.conversationId ?? undefined, limit: params.limit },
  });
}

export function getStoryAttachment(storyId: string, attachmentId: string): Promise<Attachment> {
  return apiClient.get<Attachment>(`${storyBase(storyId)}/${attachmentId}`);
}

export function listStoryAttachmentChunks(
  storyId: string,
  attachmentId: string
): Promise<AttachmentChunk[]> {
  return apiClient.get<AttachmentChunk[]>(`${storyBase(storyId)}/${attachmentId}/chunks`);
}

export async function downloadStoryAttachment(
  storyId: string,
  attachmentId: string
): Promise<{ blob: Blob; filename: string | null }> {
  return apiClient.getBlob(`${storyBase(storyId)}/${attachmentId}/download`);
}

export function replaceStoryAttachment(
  storyId: string,
  attachmentId: string,
  file: File
): Promise<Attachment> {
  const form = new FormData();
  form.append("file", file);
  return apiClient.postForm<Attachment>(`${storyBase(storyId)}/${attachmentId}/replace`, form, {
    method: "PUT",
  });
}

export function deleteStoryAttachment(storyId: string, attachmentId: string): Promise<void> {
  return apiClient.delete<void>(`${storyBase(storyId)}/${attachmentId}`, {
    query: { confirm: true },
  });
}

// --- Consentimiento de IA de una Historia ----------------------------------

export function getAttachmentsAiConsent(storyId: string): Promise<AttachmentsAiConsent> {
  return apiClient.get<AttachmentsAiConsent>(`${storyBase(storyId)}/ai-consent`);
}

export function updateAttachmentsAiConsent(
  storyId: string,
  attachmentsAiConsent: boolean
): Promise<AttachmentsAiConsent> {
  return apiClient.put<AttachmentsAiConsent>(`${storyBase(storyId)}/ai-consent`, {
    attachments_ai_consent: attachmentsAiConsent,
  });
}

// --- Adjuntos de un fandom --------------------------------------------------

export function uploadFandomAttachment(fandomId: string, file: File): Promise<Attachment> {
  const form = new FormData();
  form.append("file", file);
  return apiClient.postForm<Attachment>(fandomBase(fandomId), form);
}

export function listFandomAttachments(
  fandomId: string,
  params: { limit?: number; offset?: number } = {}
): Promise<AttachmentsPage> {
  return apiClient.get<AttachmentsPage>(fandomBase(fandomId), {
    query: { limit: params.limit, offset: params.offset },
  });
}

export function searchFandomAttachments(
  fandomId: string,
  q: string,
  limit?: number
): Promise<AttachmentSearchHit[]> {
  return apiClient.get<AttachmentSearchHit[]>(`${fandomBase(fandomId)}/search`, {
    query: { q, limit },
  });
}

export function getFandomAttachment(fandomId: string, attachmentId: string): Promise<Attachment> {
  return apiClient.get<Attachment>(`${fandomBase(fandomId)}/${attachmentId}`);
}

export function listFandomAttachmentChunks(
  fandomId: string,
  attachmentId: string
): Promise<AttachmentChunk[]> {
  return apiClient.get<AttachmentChunk[]>(`${fandomBase(fandomId)}/${attachmentId}/chunks`);
}

export async function downloadFandomAttachment(
  fandomId: string,
  attachmentId: string
): Promise<{ blob: Blob; filename: string | null }> {
  return apiClient.getBlob(`${fandomBase(fandomId)}/${attachmentId}/download`);
}

export function replaceFandomAttachment(
  fandomId: string,
  attachmentId: string,
  file: File
): Promise<Attachment> {
  const form = new FormData();
  form.append("file", file);
  return apiClient.postForm<Attachment>(`${fandomBase(fandomId)}/${attachmentId}/replace`, form, {
    method: "PUT",
  });
}

export function deleteFandomAttachment(fandomId: string, attachmentId: string): Promise<void> {
  return apiClient.delete<void>(`${fandomBase(fandomId)}/${attachmentId}`, {
    query: { confirm: true },
  });
}
