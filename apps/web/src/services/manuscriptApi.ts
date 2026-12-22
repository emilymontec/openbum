import { apiClient } from "./apiClient";
import type {
  Book,
  Chapter,
  CompareVersionsResult,
  CreateBookInput,
  CreateChapterInput,
  CreateSceneInput,
  ManuscriptExportFile,
  ManuscriptExportSelection,
  ManuscriptStatus,
  RestoreVersionInput,
  SaveSceneContentInput,
  SaveSceneContentResult,
  Scene,
  SceneSearchHit,
  TextVersion,
  TextVersionDetail,
  UpdateBookInput,
  UpdateChapterInput,
  UpdateSceneMetaInput,
} from "@/types/manuscript";

const base = (storyId: string) => `/stories/${storyId}/manuscript`;

// --- Libros --------------------------------------------------------------------

export function listBooks(storyId: string, status?: ManuscriptStatus): Promise<Book[]> {
  return apiClient.get<Book[]>(`${base(storyId)}/books`, { query: { status } });
}

export function createBook(storyId: string, input: CreateBookInput): Promise<Book> {
  return apiClient.post<Book>(`${base(storyId)}/books`, input);
}

export function updateBook(
  storyId: string,
  bookId: string,
  input: UpdateBookInput,
): Promise<Book> {
  return apiClient.patch<Book>(`${base(storyId)}/books/${bookId}`, input);
}

export function archiveBook(storyId: string, bookId: string): Promise<Book> {
  return apiClient.post<Book>(`${base(storyId)}/books/${bookId}/archive`, undefined, {
    query: { confirm: true },
  });
}

export function restoreBook(storyId: string, bookId: string): Promise<Book> {
  return apiClient.post<Book>(`${base(storyId)}/books/${bookId}/restore`);
}

// --- Capítulos -------------------------------------------------------------------

export function listChapters(
  storyId: string,
  params: { bookId?: string | null; status?: ManuscriptStatus } = {},
): Promise<Chapter[]> {
  return apiClient.get<Chapter[]>(`${base(storyId)}/chapters`, {
    query: { book_id: params.bookId ?? undefined, status: params.status },
  });
}

export function createChapter(storyId: string, input: CreateChapterInput): Promise<Chapter> {
  return apiClient.post<Chapter>(`${base(storyId)}/chapters`, input);
}

export function updateChapter(
  storyId: string,
  chapterId: string,
  input: UpdateChapterInput,
): Promise<Chapter> {
  return apiClient.patch<Chapter>(`${base(storyId)}/chapters/${chapterId}`, input);
}

export function archiveChapter(storyId: string, chapterId: string): Promise<Chapter> {
  return apiClient.post<Chapter>(`${base(storyId)}/chapters/${chapterId}/archive`, undefined, {
    query: { confirm: true },
  });
}

export function restoreChapter(storyId: string, chapterId: string): Promise<Chapter> {
  return apiClient.post<Chapter>(`${base(storyId)}/chapters/${chapterId}/restore`);
}

// --- Escenas ---------------------------------------------------------------------

export function listScenes(
  storyId: string,
  chapterId: string,
  status?: ManuscriptStatus,
): Promise<Scene[]> {
  return apiClient.get<Scene[]>(`${base(storyId)}/chapters/${chapterId}/scenes`, {
    query: { status },
  });
}

export function createScene(
  storyId: string,
  chapterId: string,
  input: CreateSceneInput,
): Promise<Scene> {
  return apiClient.post<Scene>(`${base(storyId)}/chapters/${chapterId}/scenes`, input);
}

export function getScene(storyId: string, sceneId: string): Promise<Scene> {
  return apiClient.get<Scene>(`${base(storyId)}/scenes/${sceneId}`);
}

export function updateSceneMeta(
  storyId: string,
  sceneId: string,
  input: UpdateSceneMetaInput,
): Promise<Scene> {
  return apiClient.patch<Scene>(`${base(storyId)}/scenes/${sceneId}`, input);
}

export function saveSceneContent(
  storyId: string,
  sceneId: string,
  input: SaveSceneContentInput,
): Promise<SaveSceneContentResult> {
  return apiClient.put<SaveSceneContentResult>(`${base(storyId)}/scenes/${sceneId}/content`, input);
}

export function archiveScene(storyId: string, sceneId: string): Promise<Scene> {
  return apiClient.post<Scene>(`${base(storyId)}/scenes/${sceneId}/archive`, undefined, {
    query: { confirm: true },
  });
}

export function restoreScene(storyId: string, sceneId: string): Promise<Scene> {
  return apiClient.post<Scene>(`${base(storyId)}/scenes/${sceneId}/restore`);
}

// --- Versiones ---------------------------------------------------------------------

export function listTextVersions(storyId: string, sceneId: string): Promise<TextVersion[]> {
  return apiClient.get<TextVersion[]>(`${base(storyId)}/scenes/${sceneId}/versions`);
}

export function getTextVersion(
  storyId: string,
  sceneId: string,
  versionId: string,
): Promise<TextVersionDetail> {
  return apiClient.get<TextVersionDetail>(
    `${base(storyId)}/scenes/${sceneId}/versions/${versionId}`,
  );
}

export function compareTextVersions(
  storyId: string,
  sceneId: string,
  fromVersionId: string,
  toVersionId: string,
): Promise<CompareVersionsResult> {
  return apiClient.get<CompareVersionsResult>(`${base(storyId)}/scenes/${sceneId}/versions-compare`, {
    query: { from_version_id: fromVersionId, to_version_id: toVersionId },
  });
}

export function restoreTextVersion(
  storyId: string,
  sceneId: string,
  versionId: string,
  input: RestoreVersionInput = {},
): Promise<SaveSceneContentResult> {
  return apiClient.post<SaveSceneContentResult>(
    `${base(storyId)}/scenes/${sceneId}/versions/${versionId}/restore`,
    input,
    { query: { confirm: true } },
  );
}

// --- Búsqueda --------------------------------------------------------------------------

export function searchManuscript(storyId: string, q: string): Promise<SceneSearchHit[]> {
  return apiClient.get<SceneSearchHit[]>(`${base(storyId)}/search`, { query: { q } });
}

// --- Exportación ---------------------------------------------------------------------

/**
 * Descarga el manuscrito exportado (completo o una selección parcial de
 * capítulos/escenas) en el formato pedido. Siempre devuelve un archivo
 * binario (incluso Markdown/TXT, que el backend sirve como `text/*` con
 * cabecera de descarga), nunca JSON: así un mismo flujo del frontend cubre
 * los cinco formatos sin ramificar por tipo.
 */
export async function exportManuscript(
  storyId: string,
  selection: ManuscriptExportSelection = {}
): Promise<ManuscriptExportFile> {
  const { blob, filename } = await apiClient.getBlob(`${base(storyId)}/export`, {
    query: {
      format: selection.format ?? "markdown",
      chapter_ids: selection.chapterIds,
      scene_ids: selection.sceneIds,
    },
  });
  return { blob, filename: filename ?? "historia.md" };
}
