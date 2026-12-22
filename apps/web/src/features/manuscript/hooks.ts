import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import * as manuscriptApi from "@/services/manuscriptApi";
import type {
  CreateBookInput,
  CreateChapterInput,
  CreateSceneInput,
  ManuscriptExportSelection,
  ManuscriptStatus,
  RestoreVersionInput,
  SaveSceneContentInput,
  UpdateBookInput,
  UpdateChapterInput,
  UpdateSceneMetaInput,
} from "@/types/manuscript";

export const manuscriptKeys = {
  all: (storyId: string) => ["manuscript", storyId] as const,
  books: (storyId: string) => ["manuscript", storyId, "books"] as const,
  chapters: (storyId: string, bookId?: string | null) =>
    ["manuscript", storyId, "chapters", bookId ?? "all"] as const,
  scenes: (storyId: string, chapterId: string) =>
    ["manuscript", storyId, "chapters", chapterId, "scenes"] as const,
  scene: (storyId: string, sceneId: string) => ["manuscript", storyId, "scene", sceneId] as const,
  versions: (storyId: string, sceneId: string) =>
    ["manuscript", storyId, "scene", sceneId, "versions"] as const,
};

// --- Libros --------------------------------------------------------------------

export function useBooks(storyId: string, status?: ManuscriptStatus) {
  return useQuery({
    queryKey: [...manuscriptKeys.books(storyId), status ?? "any"],
    queryFn: () => manuscriptApi.listBooks(storyId, status),
  });
}

export function useCreateBook(storyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: CreateBookInput) => manuscriptApi.createBook(storyId, input),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: manuscriptKeys.books(storyId) });
    },
  });
}

export function useUpdateBook(storyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ bookId, input }: { bookId: string; input: UpdateBookInput }) =>
      manuscriptApi.updateBook(storyId, bookId, input),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: manuscriptKeys.books(storyId) });
    },
  });
}

export function useArchiveBook(storyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (bookId: string) => manuscriptApi.archiveBook(storyId, bookId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: manuscriptKeys.books(storyId) });
    },
  });
}

// --- Capítulos -------------------------------------------------------------------

export function useChapters(storyId: string, bookId?: string | null, status?: ManuscriptStatus) {
  return useQuery({
    queryKey: [...manuscriptKeys.chapters(storyId, bookId), status ?? "any"],
    queryFn: () => manuscriptApi.listChapters(storyId, { bookId, status }),
  });
}

export function useCreateChapter(storyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: CreateChapterInput) => manuscriptApi.createChapter(storyId, input),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["manuscript", storyId, "chapters"] });
    },
  });
}

export function useUpdateChapter(storyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ chapterId, input }: { chapterId: string; input: UpdateChapterInput }) =>
      manuscriptApi.updateChapter(storyId, chapterId, input),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["manuscript", storyId, "chapters"] });
    },
  });
}

export function useArchiveChapter(storyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (chapterId: string) => manuscriptApi.archiveChapter(storyId, chapterId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["manuscript", storyId, "chapters"] });
    },
  });
}

// --- Escenas ---------------------------------------------------------------------

export function useScenes(storyId: string, chapterId: string | null, status?: ManuscriptStatus) {
  return useQuery({
    queryKey: [...manuscriptKeys.scenes(storyId, chapterId ?? "none"), status ?? "any"],
    queryFn: () => manuscriptApi.listScenes(storyId, chapterId as string, status),
    enabled: chapterId !== null,
  });
}

export function useScene(storyId: string, sceneId: string | null) {
  return useQuery({
    queryKey: manuscriptKeys.scene(storyId, sceneId ?? "none"),
    queryFn: () => manuscriptApi.getScene(storyId, sceneId as string),
    enabled: sceneId !== null,
  });
}

export function useCreateScene(storyId: string, chapterId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: CreateSceneInput) => manuscriptApi.createScene(storyId, chapterId, input),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: manuscriptKeys.scenes(storyId, chapterId) });
    },
  });
}

export function useUpdateSceneMeta(storyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ sceneId, input }: { sceneId: string; input: UpdateSceneMetaInput }) =>
      manuscriptApi.updateSceneMeta(storyId, sceneId, input),
    onSuccess: (scene) => {
      queryClient.setQueryData(manuscriptKeys.scene(storyId, scene.id), scene);
      void queryClient.invalidateQueries({
        queryKey: manuscriptKeys.scenes(storyId, scene.chapter_id),
      });
    },
  });
}

export function useSaveSceneContent(storyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ sceneId, input }: { sceneId: string; input: SaveSceneContentInput }) =>
      manuscriptApi.saveSceneContent(storyId, sceneId, input),
    onSuccess: (result) => {
      queryClient.setQueryData(manuscriptKeys.scene(storyId, result.scene.id), result.scene);
      if (result.checkpoint_created) {
        void queryClient.invalidateQueries({
          queryKey: manuscriptKeys.versions(storyId, result.scene.id),
        });
      }
    },
  });
}

export function useArchiveScene(storyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (sceneId: string) => manuscriptApi.archiveScene(storyId, sceneId),
    onSuccess: (scene) => {
      void queryClient.invalidateQueries({
        queryKey: manuscriptKeys.scenes(storyId, scene.chapter_id),
      });
    },
  });
}

// --- Versiones ---------------------------------------------------------------------

export function useTextVersions(storyId: string, sceneId: string | null) {
  return useQuery({
    queryKey: manuscriptKeys.versions(storyId, sceneId ?? "none"),
    queryFn: () => manuscriptApi.listTextVersions(storyId, sceneId as string),
    enabled: sceneId !== null,
  });
}

export function useRestoreTextVersion(storyId: string, sceneId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ versionId, input }: { versionId: string; input?: RestoreVersionInput }) =>
      manuscriptApi.restoreTextVersion(storyId, sceneId, versionId, input),
    onSuccess: (result) => {
      queryClient.setQueryData(manuscriptKeys.scene(storyId, sceneId), result.scene);
      void queryClient.invalidateQueries({ queryKey: manuscriptKeys.versions(storyId, sceneId) });
    },
  });
}

// --- Búsqueda --------------------------------------------------------------------

export function useManuscriptSearch(storyId: string, query: string) {
  const trimmed = query.trim();
  return useQuery({
    queryKey: ["manuscript", storyId, "search", trimmed],
    queryFn: () => manuscriptApi.searchManuscript(storyId, trimmed),
    enabled: trimmed.length >= 2,
  });
}

// --- Exportación -------------------------------------------------------------------

/**
 * No es un `useQuery`/`useMutation` de TanStack Query: descargar un archivo
 * es un efecto secundario del navegador (crear un enlace temporal y simular
 * un clic), no estado de servidor que deba cachearse ni invalidarse.
 */
export async function downloadManuscriptExport(
  storyId: string,
  selection?: ManuscriptExportSelection,
): Promise<void> {
  const { blob, filename } = await manuscriptApi.exportManuscript(storyId, selection);
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export function useCompareTextVersions(
  storyId: string,
  sceneId: string | null,
  fromVersionId: string | null,
  toVersionId: string | null,
) {
  return useQuery({
    queryKey: ["manuscript", storyId, "scene", sceneId, "compare", fromVersionId, toVersionId],
    queryFn: () =>
      manuscriptApi.compareTextVersions(
        storyId,
        sceneId as string,
        fromVersionId as string,
        toVersionId as string,
      ),
    enabled: Boolean(sceneId && fromVersionId && toVersionId),
  });
}
