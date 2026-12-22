import { EditorContent, useEditor } from "@tiptap/react";
import Placeholder from "@tiptap/extension-placeholder";
import StarterKit from "@tiptap/starter-kit";
import { useEffect, useMemo, useRef, useState } from "react";

import { Button } from "@/components/Button";
import { ErrorState } from "@/components/ErrorState";
import { LoadingState } from "@/components/LoadingState";
import { SaveStateIndicator } from "@/components/SaveStateIndicator";
import { useSaveState } from "@/hooks/useSaveState";
import { useNotifications } from "@/hooks/useNotifications";
import { ApiError, describeApiError } from "@/services/apiClient";
import { useSaveSceneContent, useScene, useUpdateSceneMeta } from "./hooks";
import { ManuscriptAiToolsModal } from "./ManuscriptAiToolsModal";
import { VersionHistoryModal } from "./VersionHistoryModal";

export interface SceneEditorProps {
  storyId: string;
  sceneId: string;
}

const AUTOSAVE_DELAY_MS = 2500;

interface LocalDraft {
  content: string;
  version: number;
  savedAt: string;
}

function draftStorageKey(storyId: string, sceneId: string): string {
  return `openbum:draft:${storyId}:${sceneId}`;
}

/**
 * Recuperación ante cierre inesperado (RF-06.2): el editor ya autoguarda en
 * el backend cada `AUTOSAVE_DELAY_MS`, pero si el navegador se cierra o se
 * cae antes de que ese temporizador dispare, el usuario pierde las pulsaciones
 * más recientes. Por eso cada cambio se refleja también, de inmediato, en
 * `localStorage` — es solo una copia local efímera, nunca la fuente de
 * verdad: se descarta en cuanto el backend confirma un guardado con esa
 * misma versión o una posterior.
 */
function readLocalDraft(storyId: string, sceneId: string): LocalDraft | null {
  try {
    const raw = window.localStorage.getItem(draftStorageKey(storyId, sceneId));
    if (!raw) return null;
    const parsed = JSON.parse(raw) as LocalDraft;
    if (typeof parsed.content !== "string" || typeof parsed.version !== "number") return null;
    return parsed;
  } catch {
    return null;
  }
}

function writeLocalDraft(storyId: string, sceneId: string, draft: LocalDraft): void {
  try {
    window.localStorage.setItem(draftStorageKey(storyId, sceneId), JSON.stringify(draft));
  } catch {
    // localStorage puede no estar disponible (modo privado, cuota agotada…);
    // la recuperación de borradores es una comodidad, no la fuente de verdad.
  }
}

function clearLocalDraft(storyId: string, sceneId: string): void {
  try {
    window.localStorage.removeItem(draftStorageKey(storyId, sceneId));
  } catch {
    // Igual que arriba: nunca debe romper el guardado real.
  }
}

/** Cuenta palabras sobre texto plano, solo para una previsualización inmediata
 * en pantalla; el recuento autoritativo (`scene.word_count`) siempre lo
 * calcula el backend y es el que se conserva al guardar. */
function estimateWordCount(text: string): number {
  const trimmed = text.trim();
  if (!trimmed) return 0;
  return trimmed.split(/\s+/).length;
}

export function SceneEditor({ storyId, sceneId }: SceneEditorProps) {
  const sceneQuery = useScene(storyId, sceneId);
  const saveMutation = useSaveSceneContent(storyId);
  const metaMutation = useUpdateSceneMeta(storyId);
  const saveState = useSaveState("idle");
  const { success, error: notifyError } = useNotifications();

  const [notes, setNotes] = useState("");
  const [notesDirty, setNotesDirty] = useState(false);
  const [versionHistoryOpen, setVersionHistoryOpen] = useState(false);
  const [liveWordCount, setLiveWordCount] = useState<number | null>(null);
  const [recoverableDraft, setRecoverableDraft] = useState<LocalDraft | null>(null);
  const [aiToolsOpen, setAiToolsOpen] = useState(false);
  const [selectedText, setSelectedText] = useState("");

  // La versión "vigente" se rastrea en una ref (no en estado) porque cada
  // autoguardado exitoso debe usar la versión más reciente de inmediato,
  // sin esperar a un re-render.
  const versionRef = useRef<number | null>(null);
  const autosaveTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const loadedSceneIdRef = useRef<string | null>(null);
  const selectionRangeRef = useRef<{ from: number; to: number } | null>(null);

  const editor = useEditor({
    extensions: [
      StarterKit,
      Placeholder.configure({ placeholder: "Empieza a escribir la escena…" }),
    ],
    content: "",
    editorProps: {
      attributes: {
        class:
          "prose prose-zinc max-w-none dark:prose-invert focus:outline-none min-h-[50vh] px-1 py-2",
      },
    },
    onUpdate: ({ editor: current }) => {
      setLiveWordCount(estimateWordCount(current.getText()));
      if (scene && versionRef.current !== null) {
        writeLocalDraft(storyId, scene.id, {
          content: current.getHTML(),
          version: versionRef.current,
          savedAt: new Date().toISOString(),
        });
      }
      scheduleAutosave();
    },
    onSelectionUpdate: ({ editor: current }) => {
      const { from, to } = current.state.selection;
      if (from === to) {
        selectionRangeRef.current = null;
        setSelectedText("");
        return;
      }
      selectionRangeRef.current = { from, to };
      setSelectedText(current.state.doc.textBetween(from, to, " "));
    },
  });

  const scene = sceneQuery.data;

  // Carga el contenido en el editor solo una vez por escena (evita pisar lo
  // que el usuario está escribiendo en cada refetch de React Query).
  useEffect(() => {
    if (!editor || !scene) return;
    if (loadedSceneIdRef.current === scene.id) return;
    const draft = readLocalDraft(storyId, scene.id);
    const hasNewerUnsavedDraft =
      draft !== null && draft.version >= scene.version && draft.content !== scene.content;
    if (hasNewerUnsavedDraft) {
      // No se aplica automáticamente: el usuario decide si recuperar o
      // descartar (ver RF-06.2 y la regla general de no sobrescribir datos
      // más recientes con versiones antiguas sin confirmación).
      setRecoverableDraft(draft);
      editor.commands.setContent(scene.content || "");
    } else {
      if (draft) clearLocalDraft(storyId, scene.id);
      setRecoverableDraft(null);
      editor.commands.setContent(scene.content || "");
    }
    versionRef.current = scene.version;
    loadedSceneIdRef.current = scene.id;
    setLiveWordCount(estimateWordCount(editor.getText()));
    setNotes(scene.notes ?? "");
    setNotesDirty(false);
    saveState.reset();
  }, [editor, scene, saveState, storyId]);

  function handleRecoverDraft() {
    if (!editor || !recoverableDraft) return;
    editor.commands.setContent(recoverableDraft.content);
    setLiveWordCount(estimateWordCount(editor.getText()));
    setRecoverableDraft(null);
    scheduleAutosave();
  }

  function handleDiscardDraft() {
    if (scene) clearLocalDraft(storyId, scene.id);
    setRecoverableDraft(null);
  }

  function handleReplaceSelection(text: string) {
    if (!editor || !selectionRangeRef.current) return;
    const { from, to } = selectionRangeRef.current;
    editor.chain().focus().deleteRange({ from, to }).insertContentAt(from, `<p>${text}</p>`).run();
    scheduleAutosave();
  }

  function handleInsertAlternative(text: string) {
    if (!editor || !selectionRangeRef.current) return;
    const { to } = selectionRangeRef.current;
    editor
      .chain()
      .focus()
      .insertContentAt(to, `<blockquote><p>[Alternativa sugerida por IA] ${text}</p></blockquote>`)
      .run();
    scheduleAutosave();
  }

  useEffect(() => {
    return () => {
      if (autosaveTimerRef.current) clearTimeout(autosaveTimerRef.current);
    };
  }, []);

  function scheduleAutosave() {
    if (autosaveTimerRef.current) clearTimeout(autosaveTimerRef.current);
    autosaveTimerRef.current = setTimeout(() => {
      void persistContent({ checkpoint: false });
    }, AUTOSAVE_DELAY_MS);
  }

  async function persistContent({
    checkpoint,
    label,
  }: {
    checkpoint: boolean;
    label?: string;
  }) {
    if (!editor || !scene || versionRef.current === null) return;
    const content = editor.getHTML();
    saveState.markSaving();
    try {
      const result = await saveMutation.mutateAsync({
        sceneId: scene.id,
        input: { content, version: versionRef.current, checkpoint, label: label ?? null },
      });
      versionRef.current = result.scene.version;
      // Una promesa resuelta aquí implica que el nodo de almacenamiento ya
      // confirmó el commit (el backend solo responde 200 tras persistir),
      // así que es honesto marcarlo como guardado sin inventar un bloque de
      // persistencia que la API de manuscritos no devuelve.
      saveState.setStatus("saved");
      clearLocalDraft(storyId, scene.id);
      setRecoverableDraft(null);
      if (checkpoint) {
        success(
          result.checkpoint_created
            ? "Punto de control guardado."
            : "Guardado: el contenido no cambió desde la última versión.",
        );
      }
    } catch (err) {
      if (err instanceof ApiError && err.code === "VERSION_CONFLICT") {
        saveState.setStatus(
          "error",
          "Esta escena cambió en otro lugar. Recarga para ver la versión más reciente antes de seguir escribiendo.",
        );
        notifyError(
          "Conflicto de versión: alguien más guardó cambios en esta escena. No se sobrescribió nada.",
        );
        return;
      }
      saveState.markError(err);
      notifyError(describeApiError(err).message);
    }
  }

  async function handleNotesBlur() {
    if (!scene || !notesDirty) return;
    try {
      await metaMutation.mutateAsync({ sceneId: scene.id, input: { notes } });
      setNotesDirty(false);
      success("Notas privadas guardadas.");
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  const wordCount = liveWordCount ?? scene?.word_count ?? 0;

  const toolbarButtons = useMemo(
    () => [
      { label: "B", title: "Negrita", action: () => editor?.chain().focus().toggleBold().run() },
      { label: "I", title: "Cursiva", action: () => editor?.chain().focus().toggleItalic().run() },
      {
        label: "H2",
        title: "Encabezado de escena",
        action: () => editor?.chain().focus().toggleHeading({ level: 2 }).run(),
      },
      {
        label: "“ ”",
        title: "Cita",
        action: () => editor?.chain().focus().toggleBlockquote().run(),
      },
      { label: "•", title: "Lista", action: () => editor?.chain().focus().toggleBulletList().run() },
    ],
    [editor],
  );

  if (sceneQuery.isPending) {
    return <LoadingState label="Cargando escena…" />;
  }
  if (sceneQuery.isError || !scene) {
    return (
      <ErrorState
        message={sceneQuery.error ? describeApiError(sceneQuery.error).message : "Escena no encontrada."}
        onRetry={() => void sceneQuery.refetch()}
      />
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-lg font-semibold text-zinc-900 dark:text-zinc-50">{scene.title}</h3>
          <p className="text-xs text-zinc-500 dark:text-zinc-400">{wordCount} palabras</p>
        </div>
        <div className="flex items-center gap-2">
          <SaveStateIndicator status={saveState.status} detail={saveState.detail} />
          <Button
            variant="secondary"
            size="sm"
            onClick={() => void persistContent({ checkpoint: true })}
            loading={saveMutation.isPending}
          >
            Guardar versión
          </Button>
          <Button variant="ghost" size="sm" onClick={() => setVersionHistoryOpen(true)}>
            Historial
          </Button>
          <Button
            variant="ghost"
            size="sm"
            disabled={!selectedText}
            title={selectedText ? undefined : "Selecciona texto en el editor primero"}
            onClick={() => setAiToolsOpen(true)}
          >
            Herramientas de IA
          </Button>
        </div>
      </div>

      {recoverableDraft ? (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900 dark:border-amber-700 dark:bg-amber-950 dark:text-amber-100">
          <p>
            Se encontró un borrador local sin guardar de esta escena (del{" "}
            {new Date(recoverableDraft.savedAt).toLocaleString()}), probablemente por un cierre
            inesperado del navegador. ¿Quieres recuperarlo o descartarlo?
          </p>
          <div className="flex gap-2">
            <Button size="sm" onClick={handleRecoverDraft}>
              Recuperar
            </Button>
            <Button size="sm" variant="ghost" onClick={handleDiscardDraft}>
              Descartar
            </Button>
          </div>
        </div>
      ) : null}

      <div className="flex flex-wrap gap-1 rounded-lg border border-zinc-200 bg-zinc-50 p-1 dark:border-zinc-800 dark:bg-zinc-900">
        {toolbarButtons.map((button) => (
          <button
            key={button.label}
            type="button"
            title={button.title}
            onClick={button.action}
            className="rounded px-2.5 py-1 text-sm font-medium text-zinc-700 hover:bg-white hover:shadow-sm dark:text-zinc-200 dark:hover:bg-zinc-800"
          >
            {button.label}
          </button>
        ))}
      </div>

      <div className="rounded-lg border border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-900">
        <EditorContent editor={editor} />
      </div>

      <div className="rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900">
        <label className="mb-1.5 block text-xs font-medium text-zinc-600 dark:text-zinc-400">
          Notas privadas (nunca se exportan ni se envían a la IA)
        </label>
        <textarea
          value={notes}
          onChange={(event) => {
            setNotes(event.target.value);
            setNotesDirty(true);
          }}
          onBlur={() => void handleNotesBlur()}
          rows={3}
          className="w-full rounded-md border border-zinc-200 bg-white px-3 py-2 text-sm text-zinc-800 outline-none focus:ring-2 focus:ring-zinc-900 dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100 dark:focus:ring-zinc-100"
          placeholder="Ideas provisionales, recordatorios, continuidad a revisar…"
        />
      </div>

      <VersionHistoryModal
        storyId={storyId}
        sceneId={scene.id}
        open={versionHistoryOpen}
        onClose={() => setVersionHistoryOpen(false)}
      />

      <ManuscriptAiToolsModal
        storyId={storyId}
        open={aiToolsOpen}
        onClose={() => setAiToolsOpen(false)}
        selectedText={selectedText}
        onReplaceSelection={handleReplaceSelection}
        onInsertAlternative={handleInsertAlternative}
      />
    </div>
  );
}
