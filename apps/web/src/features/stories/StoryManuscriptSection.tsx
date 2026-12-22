import { useState } from "react";

import { Button } from "@/components/Button";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { FormField } from "@/components/FormField";
import { Input } from "@/components/Input";
import { LoadingState } from "@/components/LoadingState";
import { Modal } from "@/components/Modal";
import { Select } from "@/components/Select";
import {
  downloadManuscriptExport,
  useArchiveChapter,
  useArchiveScene,
  useBooks,
  useChapters,
  useCreateBook,
  useCreateChapter,
  useCreateScene,
  useManuscriptSearch,
  useScenes,
  useUpdateChapter,
  useUpdateSceneMeta,
} from "@/features/manuscript/hooks";
import { SceneEditor } from "@/features/manuscript/SceneEditor";
import { useConfirm } from "@/hooks/useConfirm";
import { useNotifications } from "@/hooks/useNotifications";
import { describeApiError } from "@/services/apiClient";
import type { Chapter, ManuscriptExportFormat, Scene } from "@/types/manuscript";

export interface StoryManuscriptSectionProps {
  storyId: string;
}

const EXPORT_FORMATS: Array<{ value: ManuscriptExportFormat; label: string }> = [
  { value: "markdown", label: "Markdown (.md)" },
  { value: "txt", label: "Texto plano (.txt)" },
  { value: "docx", label: "Word (.docx)" },
  { value: "pdf", label: "PDF (.pdf)" },
  { value: "epub", label: "EPUB (.epub)" },
];

/**
 * Reordenar mediante arrastrar y soltar (RF-06.1), con la API nativa de
 * arrastre del navegador: evita añadir una dependencia nueva solo para una
 * lista reordenable, ya que `position` ya existe en el backend y basta con
 * recalcular posiciones enteras tras soltar.
 */
function useDragReorder<T extends { id: string; position: number }>(
  items: T[],
  onReorder: (orderedIds: string[]) => void,
) {
  const [draggedId, setDraggedId] = useState<string | null>(null);

  function onDragStart(id: string) {
    setDraggedId(id);
  }
  function onDragOver(event: React.DragEvent) {
    event.preventDefault();
  }
  function onDrop(targetId: string) {
    if (!draggedId || draggedId === targetId) {
      setDraggedId(null);
      return;
    }
    const ordered = [...items].sort((a, b) => a.position - b.position).map((item) => item.id);
    const fromIndex = ordered.indexOf(draggedId);
    const toIndex = ordered.indexOf(targetId);
    if (fromIndex === -1 || toIndex === -1) {
      setDraggedId(null);
      return;
    }
    ordered.splice(fromIndex, 1);
    ordered.splice(toIndex, 0, draggedId);
    setDraggedId(null);
    onReorder(ordered);
  }
  return { draggedId, onDragStart, onDragOver, onDrop };
}

function ChapterRow({
  chapter,
  selected,
  onSelect,
  onArchive,
  archiving,
  draggable,
}: {
  chapter: Chapter;
  selected: boolean;
  onSelect: () => void;
  onArchive: () => void;
  archiving: boolean;
  draggable: {
    onDragStart: () => void;
    onDragOver: (event: React.DragEvent) => void;
    onDrop: () => void;
    isDragging: boolean;
  };
}) {
  return (
    <li
      draggable
      onDragStart={draggable.onDragStart}
      onDragOver={draggable.onDragOver}
      onDrop={draggable.onDrop}
      className={`cursor-grab rounded-lg border p-3 active:cursor-grabbing ${
        draggable.isDragging ? "opacity-50" : ""
      } ${
        selected
          ? "border-zinc-900 bg-zinc-50 dark:border-zinc-100 dark:bg-zinc-800"
          : "border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-900"
      }`}
    >
      <div className="flex items-center justify-between gap-2">
        <button
          type="button"
          onClick={onSelect}
          className="flex-1 truncate text-left text-sm font-medium text-zinc-800 dark:text-zinc-100"
        >
          {chapter.title}
        </button>
        <Button variant="ghost" size="sm" loading={archiving} onClick={onArchive}>
          Archivar
        </Button>
      </div>
    </li>
  );
}

function SceneRow({
  scene,
  selected,
  onSelect,
  onArchive,
  archiving,
  draggable,
}: {
  scene: Scene;
  selected: boolean;
  onSelect: () => void;
  onArchive: () => void;
  archiving: boolean;
  draggable: {
    onDragStart: () => void;
    onDragOver: (event: React.DragEvent) => void;
    onDrop: () => void;
    isDragging: boolean;
  };
}) {
  return (
    <li
      draggable
      onDragStart={draggable.onDragStart}
      onDragOver={draggable.onDragOver}
      onDrop={draggable.onDrop}
      className={`flex cursor-grab items-center justify-between gap-2 rounded-md border px-3 py-2 text-sm active:cursor-grabbing ${
        draggable.isDragging ? "opacity-50" : ""
      } ${
        selected
          ? "border-zinc-900 bg-zinc-50 dark:border-zinc-100 dark:bg-zinc-800"
          : "border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-900"
      }`}
    >
      <button type="button" onClick={onSelect} className="flex-1 truncate text-left">
        <span className="text-zinc-800 dark:text-zinc-100">{scene.title}</span>
        <span className="ml-2 text-xs text-zinc-500 dark:text-zinc-400">
          {scene.word_count} palabras
        </span>
      </button>
      <Button variant="ghost" size="sm" loading={archiving} onClick={onArchive}>
        Archivar
      </Button>
    </li>
  );
}

export function StoryManuscriptSection({ storyId }: StoryManuscriptSectionProps) {
  const [bookFilter, setBookFilter] = useState<string | "all">("all");
  const [selectedChapterId, setSelectedChapterId] = useState<string | null>(null);
  const [selectedSceneId, setSelectedSceneId] = useState<string | null>(null);
  const [newChapterTitle, setNewChapterTitle] = useState("");
  const [newChapterBookId, setNewChapterBookId] = useState<string>("");
  const [newSceneTitle, setNewSceneTitle] = useState("");
  const [bookModalOpen, setBookModalOpen] = useState(false);
  const [newBookTitle, setNewBookTitle] = useState("");
  const [exportModalOpen, setExportModalOpen] = useState(false);
  const [exportFormat, setExportFormat] = useState<ManuscriptExportFormat>("markdown");
  const [exportScope, setExportScope] = useState<"story" | "chapter" | "scene">("story");
  const [exporting, setExporting] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");

  const confirm = useConfirm();
  const { success, error: notifyError } = useNotifications();

  const booksQuery = useBooks(storyId);
  const chaptersQuery = useChapters(storyId, bookFilter === "all" ? undefined : bookFilter);
  const scenesQuery = useScenes(storyId, selectedChapterId);
  const searchQueryResult = useManuscriptSearch(storyId, searchQuery);

  const createBookMutation = useCreateBook(storyId);
  const createChapterMutation = useCreateChapter(storyId);
  const archiveChapterMutation = useArchiveChapter(storyId);
  const updateChapterMutation = useUpdateChapter(storyId);
  const createSceneMutation = useCreateScene(storyId, selectedChapterId ?? "");
  const archiveSceneMutation = useArchiveScene(storyId);
  const updateSceneMetaMutation = useUpdateSceneMeta(storyId);

  const chapters = chaptersQuery.data ?? [];
  const scenes = scenesQuery.data ?? [];
  const books = booksQuery.data ?? [];
  const searchHits = searchQueryResult.data ?? [];

  const chapterDrag = useDragReorder(chapters, (orderedIds) => {
    orderedIds.forEach((id, index) => {
      const chapter = chapters.find((item) => item.id === id);
      if (chapter && chapter.position !== index) {
        updateChapterMutation.mutate({ chapterId: id, input: { position: index } });
      }
    });
  });
  const sceneDrag = useDragReorder(scenes, (orderedIds) => {
    orderedIds.forEach((id, index) => {
      const scene = scenes.find((item) => item.id === id);
      if (scene && scene.position !== index) {
        updateSceneMetaMutation.mutate({ sceneId: id, input: { position: index } });
      }
    });
  });

  async function handleCreateChapter() {
    if (!newChapterTitle.trim()) return;
    try {
      await createChapterMutation.mutateAsync({
        title: newChapterTitle.trim(),
        book_id: newChapterBookId || null,
      });
      setNewChapterTitle("");
      success("Capítulo creado.");
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  async function handleArchiveChapter(chapter: Chapter) {
    const confirmed = await confirm({
      title: "Archivar capítulo",
      message: `Se archivará "${chapter.title}". Podrás restaurarlo después; no se eliminan sus escenas.`,
      confirmLabel: "Archivar",
      danger: true,
    });
    if (!confirmed) return;
    try {
      await archiveChapterMutation.mutateAsync(chapter.id);
      if (selectedChapterId === chapter.id) {
        setSelectedChapterId(null);
        setSelectedSceneId(null);
      }
      success("Capítulo archivado.");
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  async function handleCreateScene() {
    if (!newSceneTitle.trim() || !selectedChapterId) return;
    try {
      const scene = await createSceneMutation.mutateAsync({ title: newSceneTitle.trim() });
      setNewSceneTitle("");
      setSelectedSceneId(scene.id);
      success("Escena creada.");
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  async function handleArchiveScene(scene: Scene) {
    const confirmed = await confirm({
      title: "Archivar escena",
      message: `Se archivará "${scene.title}". Su historial de versiones se conserva.`,
      confirmLabel: "Archivar",
      danger: true,
    });
    if (!confirmed) return;
    try {
      await archiveSceneMutation.mutateAsync(scene.id);
      if (selectedSceneId === scene.id) setSelectedSceneId(null);
      success("Escena archivada.");
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  async function handleCreateBook() {
    if (!newBookTitle.trim()) return;
    try {
      await createBookMutation.mutateAsync({ title: newBookTitle.trim() });
      setNewBookTitle("");
      setBookModalOpen(false);
      success("Libro creado.");
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  async function handleExport() {
    setExporting(true);
    try {
      await downloadManuscriptExport(storyId, {
        format: exportFormat,
        chapterIds: exportScope === "chapter" && selectedChapterId ? [selectedChapterId] : undefined,
        sceneIds: exportScope === "scene" && selectedSceneId ? [selectedSceneId] : undefined,
      });
      success("Manuscrito exportado.");
      setExportModalOpen(false);
    } catch (err) {
      notifyError(describeApiError(err).message);
    } finally {
      setExporting(false);
    }
  }

  function handleSearchHitSelect(scene: Scene) {
    setSelectedChapterId(scene.chapter_id);
    setSelectedSceneId(scene.id);
    setSearchQuery("");
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-50">
            Editor narrativo
          </h2>
          <p className="text-sm text-zinc-500 dark:text-zinc-400">
            Organiza la Historia en libros, capítulos y escenas, con guardado y versionado
            automáticos.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="secondary" size="sm" onClick={() => setBookModalOpen(true)}>
            Nuevo libro
          </Button>
          <Button variant="secondary" size="sm" onClick={() => setExportModalOpen(true)}>
            Exportar manuscrito
          </Button>
        </div>
      </div>

      <div className="relative">
        <Input
          value={searchQuery}
          onChange={(event) => setSearchQuery(event.target.value)}
          placeholder="Buscar dentro del manuscrito de esta Historia…"
        />
        {searchQuery.trim().length >= 2 ? (
          <div className="absolute z-10 mt-1 w-full rounded-lg border border-zinc-200 bg-white shadow-lg dark:border-zinc-800 dark:bg-zinc-900">
            {searchQueryResult.isPending ? (
              <p className="p-3 text-sm text-zinc-500 dark:text-zinc-400">Buscando…</p>
            ) : searchHits.length === 0 ? (
              <p className="p-3 text-sm text-zinc-500 dark:text-zinc-400">Sin resultados.</p>
            ) : (
              <ul className="max-h-72 divide-y divide-zinc-100 overflow-y-auto dark:divide-zinc-800">
                {searchHits.map((hit) => (
                  <li key={hit.scene.id}>
                    <button
                      type="button"
                      onClick={() => handleSearchHitSelect(hit.scene)}
                      className="block w-full px-3 py-2 text-left hover:bg-zinc-50 dark:hover:bg-zinc-800"
                    >
                      <p className="text-sm font-medium text-zinc-800 dark:text-zinc-100">
                        {hit.scene.title}
                      </p>
                      <p className="truncate text-xs text-zinc-500 dark:text-zinc-400">
                        {hit.excerpt}
                      </p>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        ) : null}
      </div>

      {books.length > 0 ? (
        <FormField id="manuscript-book-filter" label="Filtrar por libro">
          <Select
            value={bookFilter}
            onChange={(event) => setBookFilter(event.target.value as string)}
          >
            <option value="all">Todos los capítulos</option>
            {books.map((book) => (
              <option key={book.id} value={book.id}>
                {book.title}
              </option>
            ))}
          </Select>
        </FormField>
      ) : null}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[18rem_16rem_1fr]">
        {/* Capítulos */}
        <div className="space-y-3">
          <div className="flex gap-2">
            <Input
              value={newChapterTitle}
              onChange={(event) => setNewChapterTitle(event.target.value)}
              placeholder="Nuevo capítulo…"
            />
            <Button
              size="sm"
              loading={createChapterMutation.isPending}
              onClick={() => void handleCreateChapter()}
            >
              Añadir
            </Button>
          </div>
          {books.length > 0 ? (
            <Select
              value={newChapterBookId}
              onChange={(event) => setNewChapterBookId(event.target.value)}
              aria-label="Libro del nuevo capítulo"
            >
              <option value="">Sin libro</option>
              {books.map((book) => (
                <option key={book.id} value={book.id}>
                  {book.title}
                </option>
              ))}
            </Select>
          ) : null}

          {chaptersQuery.isPending ? (
            <LoadingState label="Cargando capítulos…" />
          ) : chaptersQuery.isError ? (
            <ErrorState
              message={describeApiError(chaptersQuery.error).message}
              onRetry={() => void chaptersQuery.refetch()}
            />
          ) : chapters.length === 0 ? (
            <EmptyState title="Sin capítulos" description="Crea el primer capítulo de esta Historia." />
          ) : (
            <ul className="space-y-2">
              {chapters.map((chapter) => (
                <ChapterRow
                  key={chapter.id}
                  chapter={chapter}
                  selected={selectedChapterId === chapter.id}
                  onSelect={() => {
                    setSelectedChapterId(chapter.id);
                    setSelectedSceneId(null);
                  }}
                  onArchive={() => void handleArchiveChapter(chapter)}
                  archiving={
                    archiveChapterMutation.isPending &&
                    archiveChapterMutation.variables === chapter.id
                  }
                  draggable={{
                    onDragStart: () => chapterDrag.onDragStart(chapter.id),
                    onDragOver: chapterDrag.onDragOver,
                    onDrop: () => chapterDrag.onDrop(chapter.id),
                    isDragging: chapterDrag.draggedId === chapter.id,
                  }}
                />
              ))}
            </ul>
          )}
        </div>

        {/* Escenas */}
        <div className="space-y-3">
          {selectedChapterId ? (
            <>
              <div className="flex gap-2">
                <Input
                  value={newSceneTitle}
                  onChange={(event) => setNewSceneTitle(event.target.value)}
                  placeholder="Nueva escena…"
                />
                <Button
                  size="sm"
                  loading={createSceneMutation.isPending}
                  onClick={() => void handleCreateScene()}
                >
                  Añadir
                </Button>
              </div>

              {scenesQuery.isPending ? (
                <LoadingState label="Cargando escenas…" />
              ) : scenesQuery.isError ? (
                <ErrorState
                  message={describeApiError(scenesQuery.error).message}
                  onRetry={() => void scenesQuery.refetch()}
                />
              ) : scenes.length === 0 ? (
                <EmptyState
                  title="Sin escenas"
                  description="Añade la primera escena de este capítulo."
                />
              ) : (
                <ul className="space-y-2">
                  {scenes.map((scene) => (
                    <SceneRow
                      key={scene.id}
                      scene={scene}
                      selected={selectedSceneId === scene.id}
                      onSelect={() => setSelectedSceneId(scene.id)}
                      onArchive={() => void handleArchiveScene(scene)}
                      archiving={
                        archiveSceneMutation.isPending &&
                        archiveSceneMutation.variables === scene.id
                      }
                      draggable={{
                        onDragStart: () => sceneDrag.onDragStart(scene.id),
                        onDragOver: sceneDrag.onDragOver,
                        onDrop: () => sceneDrag.onDrop(scene.id),
                        isDragging: sceneDrag.draggedId === scene.id,
                      }}
                    />
                  ))}
                </ul>
              )}
            </>
          ) : (
            <EmptyState
              title="Selecciona un capítulo"
              description="Elige un capítulo a la izquierda para ver y crear sus escenas."
            />
          )}
        </div>

        {/* Editor */}
        <div>
          {selectedSceneId ? (
            <SceneEditor storyId={storyId} sceneId={selectedSceneId} />
          ) : (
            <EmptyState
              title="Ninguna escena abierta"
              description="Selecciona o crea una escena para empezar a escribir."
            />
          )}
        </div>
      </div>

      <Modal open={bookModalOpen} onClose={() => setBookModalOpen(false)} title="Nuevo libro">
        <div className="space-y-4">
          <FormField id="new-book-title" label="Título" required>
            <Input
              id="new-book-title"
              value={newBookTitle}
              onChange={(event) => setNewBookTitle(event.target.value)}
              placeholder="Libro primero, Parte I…"
            />
          </FormField>
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setBookModalOpen(false)}>
              Cancelar
            </Button>
            <Button loading={createBookMutation.isPending} onClick={() => void handleCreateBook()}>
              Crear
            </Button>
          </div>
        </div>
      </Modal>

      <Modal
        open={exportModalOpen}
        onClose={() => setExportModalOpen(false)}
        title="Exportar manuscrito"
      >
        <div className="space-y-4">
          <p className="text-sm text-zinc-600 dark:text-zinc-400">
            Exportación para uso personal. OpenBum no publica ni comparte Historias: el archivo se
            descarga a tu dispositivo.
          </p>
          <FormField id="export-format" label="Formato">
            <Select
              id="export-format"
              value={exportFormat}
              onChange={(event) => setExportFormat(event.target.value as ManuscriptExportFormat)}
            >
              {EXPORT_FORMATS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </Select>
          </FormField>
          <FormField id="export-scope" label="Alcance">
            <Select
              id="export-scope"
              value={exportScope}
              onChange={(event) =>
                setExportScope(event.target.value as "story" | "chapter" | "scene")
              }
            >
              <option value="story">Historia completa</option>
              <option value="chapter" disabled={!selectedChapterId}>
                Solo el capítulo seleccionado
              </option>
              <option value="scene" disabled={!selectedSceneId}>
                Solo la escena abierta
              </option>
            </Select>
          </FormField>
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setExportModalOpen(false)}>
              Cancelar
            </Button>
            <Button loading={exporting} onClick={() => void handleExport()}>
              Descargar
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
