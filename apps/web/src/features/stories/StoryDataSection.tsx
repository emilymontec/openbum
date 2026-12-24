import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { Button } from "@/components/Button";
import { Checkbox } from "@/components/Checkbox";
import { Notice } from "@/components/Notice";
import { useConfirm } from "@/hooks/useConfirm";
import { useNotifications } from "@/hooks/useNotifications";
import { describeApiError } from "@/services/apiClient";
import { exportStoryToDisk } from "@/services/backupsApi";
import { downloadManuscriptExport } from "@/features/manuscript/hooks";

import { useDeleteStory } from "./hooks";

interface StoryDataSectionProps {
  storyId: string;
  storyTitle: string;
}

/**
 * Exportación y eliminación controladas de una Historia (Fase 10.4).
 *
 * Agrupa las acciones que afectan a la totalidad de la Historia: exportarla en
 * formato legible y eliminarla con confirmación explícita, explicando qué se
 * elimina y qué permanece en las copias de seguridad.
 */
export function StoryDataSection({ storyId, storyTitle }: StoryDataSectionProps) {
  const navigate = useNavigate();
  const confirm = useConfirm();
  const { success, error: notifyError } = useNotifications();
  const deleteStory = useDeleteStory();

  const [includeBlobs, setIncludeBlobs] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [exportingManuscript, setExportingManuscript] = useState(false);

  async function handleExport() {
    setExporting(true);
    try {
      await exportStoryToDisk(storyId, includeBlobs);
      success("Historia exportada.");
    } catch (err) {
      const { message, code } = describeApiError(err);
      notifyError(code ? `[${code}] ${message}` : message);
    } finally {
      setExporting(false);
    }
  }

  async function handleExportManuscript() {
    setExportingManuscript(true);
    try {
      await downloadManuscriptExport(storyId);
      success("Manuscrito exportado.");
    } catch (err) {
      const { message, code } = describeApiError(err);
      notifyError(code ? `[${code}] ${message}` : message);
    } finally {
      setExportingManuscript(false);
    }
  }

  async function handleDelete() {
    const confirmed = await confirm({
      title: "Eliminar Historia",
      message:
        `Se eliminará la Historia «${storyTitle}» y todos sus datos narrativos ` +
        "(conversaciones, memoria, personajes, relaciones, manuscrito y adjuntos) del " +
        "nodo de almacenamiento que la contiene, junto con su entrada de catálogo y su " +
        "asignación. Las copias de seguridad ya creadas no se modifican: podrás restaurar " +
        "su contenido desde «Copias de seguridad». Esta acción no se puede deshacer desde " +
        "la interfaz.",
      confirmLabel: "Eliminar definitivamente",
      danger: true,
    });
    if (!confirmed) {
      return;
    }
    try {
      await deleteStory.mutateAsync(storyId);
      success(`Historia «${storyTitle}» eliminada.`);
      void navigate("/stories");
    } catch (err) {
      const { message, code } = describeApiError(err);
      notifyError(code ? `[${code}] ${message}` : message);
    }
  }

  return (
    <div className="space-y-6">
      <section className="space-y-4 rounded-lg border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900">
        <h2 className="text-lg font-semibold text-zinc-900 dark:text-zinc-50">Exportar</h2>
        <p className="text-sm text-zinc-500 dark:text-zinc-400">
          Descarga el contenido de esta Historia en un archivo ZIP con los datos estructurados
          (JSON) y una versión legible en Markdown de la memoria, los personajes y las relaciones.
        </p>

        <Checkbox
          id={`${storyId}-include-blobs`}
          label="Incluir los archivos adjuntos originales (aumenta el tamaño del ZIP)"
          checked={includeBlobs}
          onChange={(event) => setIncludeBlobs(event.target.checked)}
        />

        <div className="flex flex-wrap gap-2">
          <Button onClick={() => void handleExport()} loading={exporting}>
            Exportar Historia (ZIP)
          </Button>
          <Button
            variant="secondary"
            onClick={() => void handleExportManuscript()}
            loading={exportingManuscript}
          >
            Exportar manuscrito
          </Button>
        </div>
      </section>

      <section className="space-y-4 rounded-lg border border-red-200 bg-red-50/50 p-5 dark:border-red-900 dark:bg-red-950/30">
        <h2 className="text-lg font-semibold text-red-800 dark:text-red-200">Eliminar Historia</h2>
        <Notice variant="danger">
          La eliminación es permanente desde la interfaz. Se borran los datos narrativos del nodo
          donde vive la Historia y su registro en la base de datos de control. Las copias de
          seguridad ya realizadas se conservan y permiten restaurar el contenido.
        </Notice>
        <div className="flex justify-end">
          <Button
            variant="danger"
            onClick={() => void handleDelete()}
            loading={deleteStory.isPending}
          >
            Eliminar Historia
          </Button>
        </div>
      </section>
    </div>
  );
}
