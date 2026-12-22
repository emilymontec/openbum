import { useState } from "react";

import { Badge } from "@/components/Badge";
import { Button } from "@/components/Button";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { LoadingState } from "@/components/LoadingState";
import { Modal } from "@/components/Modal";
import { useConfirm } from "@/hooks/useConfirm";
import { useNotifications } from "@/hooks/useNotifications";
import { describeApiError } from "@/services/apiClient";
import type { TextVersion, VersionType } from "@/types/manuscript";
import {
  useCompareTextVersions,
  useRestoreTextVersion,
  useTextVersions,
} from "./hooks";

export interface VersionHistoryModalProps {
  storyId: string;
  sceneId: string;
  open: boolean;
  onClose: () => void;
}

const VERSION_TYPE_LABEL: Record<VersionType, string> = {
  auto: "Autoguardado",
  manual: "Punto de control",
  restore: "Restauración",
};

function formatDateTime(iso: string): string {
  return new Date(iso).toLocaleString("es", { dateStyle: "medium", timeStyle: "short" });
}

export function VersionHistoryModal({ storyId, sceneId, open, onClose }: VersionHistoryModalProps) {
  const [compareFrom, setCompareFrom] = useState<string | null>(null);
  const [compareTo, setCompareTo] = useState<string | null>(null);

  const versionsQuery = useTextVersions(storyId, open ? sceneId : null);
  const restoreMutation = useRestoreTextVersion(storyId, sceneId);
  const compareQuery = useCompareTextVersions(storyId, sceneId, compareFrom, compareTo);
  const confirm = useConfirm();
  const { success, error: notifyError } = useNotifications();

  const versions = versionsQuery.data ?? [];

  function toggleCompare(version: TextVersion) {
    if (compareFrom === version.id) {
      setCompareFrom(null);
      return;
    }
    if (compareTo === version.id) {
      setCompareTo(null);
      return;
    }
    if (compareFrom === null) {
      setCompareFrom(version.id);
      return;
    }
    if (compareTo === null) {
      setCompareTo(version.id);
      return;
    }
    // Ya hay dos seleccionadas: la nueva reemplaza la más antigua del par.
    setCompareFrom(compareTo);
    setCompareTo(version.id);
  }

  async function handleRestore(version: TextVersion) {
    const confirmed = await confirm({
      title: "Restaurar esta versión",
      message:
        "El contenido actual de la escena se reemplazará por esta versión. No se pierde nada: " +
        "la versión actual también queda guardada en el historial.",
      confirmLabel: "Restaurar",
    });
    if (!confirmed) return;
    try {
      await restoreMutation.mutateAsync({ versionId: version.id });
      success("Versión restaurada.");
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  return (
    <Modal open={open} onClose={onClose} title="Historial de versiones" size="lg">
      <div className="space-y-4">
        <p className="text-sm text-zinc-500 dark:text-zinc-400">
          Marca dos versiones para compararlas línea a línea, o restaura cualquiera de ellas.
        </p>

        {versionsQuery.isPending ? (
          <LoadingState label="Cargando versiones…" />
        ) : versionsQuery.isError ? (
          <ErrorState
            message={describeApiError(versionsQuery.error).message}
            onRetry={() => void versionsQuery.refetch()}
          />
        ) : versions.length === 0 ? (
          <EmptyState
            title="Sin versiones guardadas"
            description="Las versiones aparecen al guardar un punto de control o cuando el autoguardado detecta un cambio relevante."
          />
        ) : (
          <ul className="max-h-72 space-y-2 overflow-y-auto">
            {versions.map((version) => {
              const selected = compareFrom === version.id || compareTo === version.id;
              return (
                <li
                  key={version.id}
                  className={`flex items-center justify-between gap-3 rounded-lg border p-3 text-sm ${
                    selected
                      ? "border-zinc-900 bg-zinc-50 dark:border-zinc-100 dark:bg-zinc-800"
                      : "border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-900"
                  }`}
                >
                  <label className="flex flex-1 items-center gap-3">
                    <input
                      type="checkbox"
                      checked={selected}
                      onChange={() => toggleCompare(version)}
                      className="h-4 w-4 rounded border-zinc-300 dark:border-zinc-700"
                    />
                    <span>
                      <span className="block text-zinc-800 dark:text-zinc-200">
                        {version.label || formatDateTime(version.created_at)}
                      </span>
                      <span className="mt-0.5 flex gap-1.5">
                        <Badge variant="neutral">{VERSION_TYPE_LABEL[version.version_type]}</Badge>
                        <span className="text-xs text-zinc-500 dark:text-zinc-400">
                          {formatDateTime(version.created_at)}
                        </span>
                      </span>
                    </span>
                  </label>
                  <Button
                    variant="ghost"
                    size="sm"
                    loading={restoreMutation.isPending && restoreMutation.variables?.versionId === version.id}
                    onClick={() => void handleRestore(version)}
                  >
                    Restaurar
                  </Button>
                </li>
              );
            })}
          </ul>
        )}

        {compareFrom && compareTo ? (
          <div className="space-y-2 rounded-lg border border-zinc-200 bg-zinc-50 p-3 dark:border-zinc-800 dark:bg-zinc-800/60">
            <p className="text-xs font-medium text-zinc-700 dark:text-zinc-300">Comparación</p>
            {compareQuery.isPending ? (
              <LoadingState label="Comparando…" />
            ) : compareQuery.isError ? (
              <ErrorState message={describeApiError(compareQuery.error).message} />
            ) : (
              <ul className="max-h-56 space-y-0.5 overflow-y-auto font-mono text-xs">
                {(compareQuery.data?.lines ?? []).map((line, index) => (
                  <li
                    key={index}
                    className={
                      line.op === "insert"
                        ? "bg-emerald-50 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                        : line.op === "delete"
                          ? "bg-red-50 text-red-800 line-through dark:bg-red-950 dark:text-red-300"
                          : "text-zinc-600 dark:text-zinc-400"
                    }
                  >
                    <span className="mr-2 select-none opacity-60">
                      {line.op === "insert" ? "+" : line.op === "delete" ? "-" : " "}
                    </span>
                    {line.text || " "}
                  </li>
                ))}
              </ul>
            )}
          </div>
        ) : null}

        <div className="flex justify-end">
          <Button variant="secondary" onClick={onClose}>
            Cerrar
          </Button>
        </div>
      </div>
    </Modal>
  );
}
