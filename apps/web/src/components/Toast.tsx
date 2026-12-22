import { cn } from "@/utils/cn";
import { IconButton } from "./IconButton";
import type { Notification, NotificationType } from "@/stores/notificationsStore";

export interface ToastProps {
  toast: Notification;
  onDismiss: (id: string) => void;
}

const TYPE_CLASS: Record<NotificationType, string> = {
  success: "border-emerald-300 bg-emerald-50 text-emerald-900 dark:border-emerald-800 dark:bg-emerald-950 dark:text-emerald-100",
  error: "border-red-300 bg-red-50 text-red-900 dark:border-red-800 dark:bg-red-950 dark:text-red-100",
  info: "border-zinc-300 bg-zinc-50 text-zinc-900 dark:border-zinc-800 dark:bg-zinc-950 dark:text-zinc-100",
  warning: "border-amber-300 bg-amber-50 text-amber-900 dark:border-amber-800 dark:bg-amber-950 dark:text-amber-100",
};

const TYPE_LABEL: Record<NotificationType, string> = {
  success: "Correcto",
  error: "Error",
  info: "Información",
  warning: "Aviso",
};

export function Toast({ toast, onDismiss }: ToastProps) {
  return (
    <div
      role={toast.type === "error" ? "alert" : "status"}
      aria-live={toast.type === "error" ? "assertive" : "polite"}
      className={cn("pointer-events-auto w-80 max-w-full rounded-lg border p-3 shadow-lg", TYPE_CLASS[toast.type])}
    >
      <div className="flex items-start gap-3">
        <div className="flex-1 space-y-1">
          <p className="text-sm font-semibold">{toast.title ?? TYPE_LABEL[toast.type]}</p>
          <p className="text-sm">{toast.message}</p>
        </div>
        <IconButton label="Cerrar notificación" onClick={() => onDismiss(toast.id)}>
          <span aria-hidden="true">✕</span>
        </IconButton>
      </div>
    </div>
  );
}
