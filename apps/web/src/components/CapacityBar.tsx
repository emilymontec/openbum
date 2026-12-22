import { cn } from "@/utils/cn";
import { formatBytes, formatPercent } from "@/utils/format";

export interface CapacityBarProps {
  used: number | null;
  capacity: number | null;
  /** Porcentaje a partir del cual se advierte (por ejemplo, 85). */
  warningPercent?: number;
  className?: string;
}

/**
 * Barra de capacidad de un nodo. Si no hay métricas (`capacity` nulo) muestra
 * explícitamente que la capacidad no es medible.
 */
export function CapacityBar({ used, capacity, warningPercent = 85, className }: CapacityBarProps) {
  if (capacity === null || capacity === undefined || capacity <= 0 || used === null || used === undefined) {
    return (
      <span className={cn("text-xs text-zinc-500 dark:text-zinc-400", className)}>
        Capacidad no medida
      </span>
    );
  }

  const percent = Math.min(Math.max((used / capacity) * 100, 0), 100);
  const isWarning = percent >= warningPercent;
  const isCritical = percent >= 95;

  return (
    <div className={cn("min-w-[10rem] space-y-1", className)}>
      <div
        role="progressbar"
        aria-valuenow={Math.round(percent)}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label="Uso de capacidad del nodo"
        className="h-2 w-full overflow-hidden rounded-full bg-zinc-200 dark:bg-zinc-800"
      >
        <div
          className={cn(
            "h-full rounded-full transition-all",
            isCritical ? "bg-red-500" : isWarning ? "bg-amber-500" : "bg-emerald-500",
          )}
          style={{ width: `${percent}%` }}
        />
      </div>
      <p className="text-xs text-zinc-600 dark:text-zinc-300">
        {formatPercent(percent)} · {formatBytes(used)} de {formatBytes(capacity)}
        {isWarning ? (
          <span className="ml-1 font-medium text-amber-700 dark:text-amber-400">
            (supera el umbral)
          </span>
        ) : null}
      </p>
    </div>
  );
}
