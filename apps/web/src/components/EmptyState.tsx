import type { ReactNode } from "react";

import { cn } from "@/utils/cn";

export interface EmptyStateProps {
  title: string;
  description?: string;
  action?: ReactNode;
  icon?: ReactNode;
  className?: string;
}

/** Estado vacío explícito (nunca una pantalla en blanco). */
export function EmptyState({ title, description, action, icon, className }: EmptyStateProps) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center gap-3 rounded-lg border border-dashed border-zinc-300 bg-white/60 px-6 py-12 text-center dark:border-zinc-700 dark:bg-zinc-900/40",
        className,
      )}
    >
      {icon ? <div aria-hidden="true" className="text-3xl">{icon}</div> : null}
      <div className="space-y-1">
        <h3 className="text-base font-semibold text-zinc-800 dark:text-zinc-100">{title}</h3>
        {description ? (
          <p className="max-w-md text-sm text-zinc-500 dark:text-zinc-400">{description}</p>
        ) : null}
      </div>
      {action ? <div className="pt-1">{action}</div> : null}
    </div>
  );
}
