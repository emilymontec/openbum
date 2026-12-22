import { ERROR_CODE_HINTS } from "@/services/apiClient";
import { Badge } from "./Badge";
import { Button } from "./Button";

export interface ErrorStateProps {
  title?: string;
  message: string;
  /** Código de error del contrato (por ejemplo, `NO_NODE_AVAILABLE`). */
  code?: string | null;
  onRetry?: () => void;
  retryLabel?: string;
}

/** Estado de error con mensaje, código y ayuda específica por código. */
export function ErrorState({
  title = "No se pudieron cargar los datos",
  message,
  code,
  onRetry,
  retryLabel = "Reintentar",
}: ErrorStateProps) {
  const hint = code ? ERROR_CODE_HINTS[code] : undefined;

  return (
    <div
      role="alert"
      className="flex flex-col gap-3 rounded-lg border border-red-200 bg-red-50 px-5 py-6 text-left dark:border-red-900 dark:bg-red-950/40"
    >
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="text-base font-semibold text-red-800 dark:text-red-200">{title}</h3>
        {code ? <Badge variant="danger">{code}</Badge> : null}
      </div>
      <p className="text-sm text-red-700 dark:text-red-300">{message}</p>
      {hint ? <p className="text-sm text-red-600 dark:text-red-400">{hint}</p> : null}
      {onRetry ? (
        <div>
          <Button variant="secondary" size="sm" onClick={onRetry}>
            {retryLabel}
          </Button>
        </div>
      ) : null}
    </div>
  );
}
