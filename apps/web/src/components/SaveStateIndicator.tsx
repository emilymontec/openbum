import type { PersistenceInfo } from "@/types/api";
import { cn } from "@/utils/cn";

/**
 * Estados de guardado visibles en la interfaz (contrato, sección 8):
 * guardado confirmado, guardado pendiente, error de guardado y conexión
 * interrumpida.
 */
export type SaveStatus = "idle" | "saving" | "saved" | "pending" | "error" | "offline";

/**
 * Deriva el estado de guardado a partir del bloque de persistencia.
 * Nunca devuelve "saved" si `confirmed` no es estrictamente `true`.
 */
// Helper puro que varias pantallas importan junto al componente; separarlo en
// otro archivo solo para el hot-reload de este componente no vale la pena.
// eslint-disable-next-line react-refresh/only-export-components
export function deriveSaveStatus(persistence?: PersistenceInfo | null): SaveStatus {
  if (!persistence) {
    return "pending";
  }
  return persistence.confirmed === true ? "saved" : "pending";
}

// eslint-disable-next-line react-refresh/only-export-components -- ver nota arriba
export const SAVE_STATUS_LABELS: Record<SaveStatus, string> = {
  idle: "Sin cambios pendientes",
  saving: "Guardando…",
  saved: "Guardado confirmado",
  pending: "Guardado pendiente",
  error: "Error de guardado",
  offline: "Conexión interrumpida",
};

const TONE_CLASS: Record<SaveStatus, string> = {
  idle: "bg-zinc-100 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300",
  saving: "bg-zinc-50 text-zinc-700 dark:bg-zinc-950 dark:text-zinc-300",
  saved: "bg-emerald-50 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300",
  pending: "bg-amber-50 text-amber-800 dark:bg-amber-950 dark:text-amber-300",
  error: "bg-red-50 text-red-700 dark:bg-red-950 dark:text-red-300",
  offline: "bg-zinc-200 text-zinc-700 dark:bg-zinc-800 dark:text-zinc-200",
};

export interface SaveStateIndicatorProps {
  status: SaveStatus;
  detail?: string;
  className?: string;
}

/** Indicador visible del estado de guardado. */
export function SaveStateIndicator({ status, detail, className }: SaveStateIndicatorProps) {
  return (
    <span
      role="status"
      aria-live="polite"
      className={cn(
        "inline-flex items-center gap-2 rounded-full px-3 py-1 text-xs font-medium",
        TONE_CLASS[status],
        className,
      )}
    >
      <span aria-hidden="true" className="h-2 w-2 rounded-full bg-current" />
      <span>{SAVE_STATUS_LABELS[status]}</span>
      {detail ? <span className="font-normal opacity-80">· {detail}</span> : null}
    </span>
  );
}
