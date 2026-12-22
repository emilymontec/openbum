import type { ReactNode } from "react";

import { cn } from "@/utils/cn";

export type NoticeVariant = "info" | "warning" | "danger";

export interface NoticeProps {
  variant?: NoticeVariant;
  children: ReactNode;
  className?: string;
  role?: "status" | "alert";
}

const VARIANT_CLASS: Record<NoticeVariant, string> = {
  info: "border-zinc-300 bg-zinc-50 text-zinc-800 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200",
  warning:
    "border-amber-300 bg-amber-50 text-amber-900 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-200",
  danger: "border-red-300 bg-red-50 text-red-900 dark:border-red-900 dark:bg-red-950/50 dark:text-red-200",
};

/**
 * Aviso en línea (antes duplicado ad-hoc en AiModelsPage, StoryDetailPage y
 * ConversationChat con clases idénticas copiadas). Único componente oficial
 * para avisos informativos/advertencia dentro del contenido de una página.
 */
export function Notice({ variant = "info", children, className, role = "status" }: NoticeProps) {
  return (
    <div
      role={role}
      className={cn("rounded-lg border px-4 py-3 text-sm", VARIANT_CLASS[variant], className)}
    >
      {children}
    </div>
  );
}
