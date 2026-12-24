import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import * as attachmentsApi from "@/services/attachmentsApi";

export const attachmentKeys = {
  storyList: (storyId: string, conversationId?: string | null) =>
    ["attachments", "story", storyId, "list", conversationId ?? "all"] as const,
  storySearch: (storyId: string, q: string, conversationId?: string | null) =>
    ["attachments", "story", storyId, "search", conversationId ?? "all", q] as const,
  storyConsent: (storyId: string) => ["attachments", "story", storyId, "ai-consent"] as const,
  storyChunks: (storyId: string, attachmentId: string) =>
    ["attachments", "story", storyId, "chunks", attachmentId] as const,
  fandomList: (fandomId: string) => ["attachments", "fandom", fandomId, "list"] as const,
  fandomSearch: (fandomId: string, q: string) =>
    ["attachments", "fandom", fandomId, "search", q] as const,
  fandomChunks: (fandomId: string, attachmentId: string) =>
    ["attachments", "fandom", fandomId, "chunks", attachmentId] as const,
};

// --- Historia ----------------------------------------------------------------

export function useStoryAttachments(storyId: string, conversationId?: string | null) {
  return useQuery({
    queryKey: attachmentKeys.storyList(storyId, conversationId),
    queryFn: () => attachmentsApi.listStoryAttachments(storyId, { conversationId }),
  });
}

export function useSearchStoryAttachments(
  storyId: string,
  q: string,
  conversationId?: string | null
) {
  return useQuery({
    queryKey: attachmentKeys.storySearch(storyId, q, conversationId),
    queryFn: () => attachmentsApi.searchStoryAttachments(storyId, q, { conversationId }),
    enabled: q.trim().length > 0,
  });
}

export function useStoryAttachmentChunks(storyId: string, attachmentId: string | null) {
  return useQuery({
    queryKey: attachmentKeys.storyChunks(storyId, attachmentId ?? ""),
    queryFn: () => attachmentsApi.listStoryAttachmentChunks(storyId, attachmentId as string),
    enabled: attachmentId !== null,
  });
}

export function useUploadStoryAttachment(storyId: string, conversationId?: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (file: File) => attachmentsApi.uploadStoryAttachment(storyId, file, conversationId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["attachments", "story", storyId, "list"] });
    },
  });
}

export function useReplaceStoryAttachment(storyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ attachmentId, file }: { attachmentId: string; file: File }) =>
      attachmentsApi.replaceStoryAttachment(storyId, attachmentId, file),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["attachments", "story", storyId] });
    },
  });
}

export function useDeleteStoryAttachment(storyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (attachmentId: string) =>
      attachmentsApi.deleteStoryAttachment(storyId, attachmentId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["attachments", "story", storyId, "list"] });
    },
  });
}

export async function downloadStoryAttachmentToDisk(
  storyId: string,
  attachmentId: string,
  fallbackFilename: string
): Promise<void> {
  const { blob, filename } = await attachmentsApi.downloadStoryAttachment(storyId, attachmentId);
  triggerBrowserDownload(blob, filename ?? fallbackFilename);
}

export function useAttachmentsAiConsent(storyId: string) {
  return useQuery({
    queryKey: attachmentKeys.storyConsent(storyId),
    queryFn: () => attachmentsApi.getAttachmentsAiConsent(storyId),
  });
}

export function useUpdateAttachmentsAiConsent(storyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (consent: boolean) =>
      attachmentsApi.updateAttachmentsAiConsent(storyId, consent),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: attachmentKeys.storyConsent(storyId) });
    },
  });
}

// --- Fandom --------------------------------------------------------------------

export function useFandomAttachments(fandomId: string) {
  return useQuery({
    queryKey: attachmentKeys.fandomList(fandomId),
    queryFn: () => attachmentsApi.listFandomAttachments(fandomId),
  });
}

export function useSearchFandomAttachments(fandomId: string, q: string) {
  return useQuery({
    queryKey: attachmentKeys.fandomSearch(fandomId, q),
    queryFn: () => attachmentsApi.searchFandomAttachments(fandomId, q),
    enabled: q.trim().length > 0,
  });
}

export function useFandomAttachmentChunks(fandomId: string, attachmentId: string | null) {
  return useQuery({
    queryKey: attachmentKeys.fandomChunks(fandomId, attachmentId ?? ""),
    queryFn: () => attachmentsApi.listFandomAttachmentChunks(fandomId, attachmentId as string),
    enabled: attachmentId !== null,
  });
}

export function useUploadFandomAttachment(fandomId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (file: File) => attachmentsApi.uploadFandomAttachment(fandomId, file),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: attachmentKeys.fandomList(fandomId) });
    },
  });
}

export function useReplaceFandomAttachment(fandomId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ attachmentId, file }: { attachmentId: string; file: File }) =>
      attachmentsApi.replaceFandomAttachment(fandomId, attachmentId, file),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["attachments", "fandom", fandomId] });
    },
  });
}

export function useDeleteFandomAttachment(fandomId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (attachmentId: string) =>
      attachmentsApi.deleteFandomAttachment(fandomId, attachmentId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: attachmentKeys.fandomList(fandomId) });
    },
  });
}

export async function downloadFandomAttachmentToDisk(
  fandomId: string,
  attachmentId: string,
  fallbackFilename: string
): Promise<void> {
  const { blob, filename } = await attachmentsApi.downloadFandomAttachment(fandomId, attachmentId);
  triggerBrowserDownload(blob, filename ?? fallbackFilename);
}

// --- Utilidad compartida -------------------------------------------------------

function triggerBrowserDownload(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}
