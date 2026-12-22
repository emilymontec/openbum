import type { ReactNode } from "react";

import { cn } from "@/utils/cn";
import { EmptyState } from "./EmptyState";

export interface Column<T> {
  key: string;
  header: ReactNode;
  render: (row: T) => ReactNode;
  className?: string;
}

export interface TableProps<T> {
  columns: Array<Column<T>>;
  rows: T[];
  getRowKey: (row: T, index: number) => string;
  caption?: string;
  emptyState?: ReactNode;
  className?: string;
}

/** Tabla accesible con estado vacío incorporado. */
export function Table<T>({
  columns,
  rows,
  getRowKey,
  caption,
  emptyState,
  className,
}: TableProps<T>) {
  if (rows.length === 0) {
    return (
      <div className={className}>
        {emptyState ?? (
          <EmptyState title="Sin resultados" description="No hay datos que mostrar." />
        )}
      </div>
    );
  }

  return (
    <div className={cn("overflow-x-auto rounded-lg border border-zinc-200 dark:border-zinc-800", className)}>
      <table className="min-w-full divide-y divide-zinc-200 dark:divide-zinc-800">
        {caption ? <caption className="sr-only">{caption}</caption> : null}
        <thead className="bg-zinc-50 dark:bg-zinc-900">
          <tr>
            {columns.map((column) => (
              <th
                key={column.key}
                scope="col"
                className={cn(
                  "px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-zinc-500 dark:text-zinc-400",
                  column.className,
                )}
              >
                {column.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-zinc-100 bg-white dark:divide-zinc-800 dark:bg-zinc-950">
          {rows.map((row, index) => (
            <tr key={getRowKey(row, index)} className="hover:bg-zinc-50 dark:hover:bg-zinc-900/60">
              {columns.map((column) => (
                <td key={column.key} className={cn("px-4 py-3 text-sm", column.className)}>
                  {column.render(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
