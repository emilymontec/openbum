import { Spinner } from "./Spinner";

export interface LoadingStateProps {
  label?: string;
}

/** Estado de carga explícito. */
export function LoadingState({ label = "Cargando…" }: LoadingStateProps) {
  return (
    <div
      role="status"
      aria-live="polite"
      className="flex items-center justify-center gap-3 rounded-lg border border-zinc-200 bg-white/60 px-6 py-10 dark:border-zinc-800 dark:bg-zinc-900/40"
    >
      <Spinner size="md" />
      <span className="text-sm text-zinc-600 dark:text-zinc-300">{label}</span>
    </div>
  );
}
