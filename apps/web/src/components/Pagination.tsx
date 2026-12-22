import { Button } from "./Button";

export interface PaginationProps {
  total: number;
  limit: number;
  offset: number;
  onChange: (offset: number) => void;
  className?: string;
}

/** Paginación por `limit`/`offset` conforme al contrato. */
export function Pagination({ total, limit, offset, onChange, className }: PaginationProps) {
  const safeLimit = limit > 0 ? limit : 50;
  const from = total === 0 ? 0 : offset + 1;
  const to = Math.min(offset + safeLimit, total);
  const canGoBack = offset > 0;
  const canGoForward = offset + safeLimit < total;

  return (
    <nav
      aria-label="Paginación"
      className={className ?? "mt-4 flex flex-wrap items-center justify-between gap-3"}
    >
      <p className="text-sm text-zinc-500 dark:text-zinc-400">
        {total === 0 ? "Sin resultados" : `Mostrando ${from}–${to} de ${total}`}
      </p>
      <div className="flex gap-2">
        <Button
          variant="secondary"
          size="sm"
          onClick={() => onChange(Math.max(offset - safeLimit, 0))}
          disabled={!canGoBack}
        >
          Anterior
        </Button>
        <Button
          variant="secondary"
          size="sm"
          onClick={() => onChange(offset + safeLimit)}
          disabled={!canGoForward}
        >
          Siguiente
        </Button>
      </div>
    </nav>
  );
}
