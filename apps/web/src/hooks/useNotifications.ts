import { useNotificationsStore } from "@/stores/notificationsStore";
import type { Notification, NotificationType } from "@/stores/notificationsStore";

export interface UseNotificationsResult {
  notifications: Notification[];
  notify: (input: {
    type: NotificationType;
    message: string;
    title?: string;
    duration?: number;
  }) => string;
  success: (message: string, title?: string) => string;
  error: (message: string, title?: string) => string;
  info: (message: string, title?: string) => string;
  warning: (message: string, title?: string) => string;
  dismiss: (id: string) => void;
  clear: () => void;
}

/** Acceso a la bandeja de notificaciones en memoria. */
export function useNotifications(): UseNotificationsResult {
  const notifications = useNotificationsStore((state) => state.notifications);
  const notify = useNotificationsStore((state) => state.notify);
  const dismiss = useNotificationsStore((state) => state.dismiss);
  const clear = useNotificationsStore((state) => state.clear);

  return {
    notifications,
    notify,
    success: (message, title) => notify({ type: "success", message, title }),
    error: (message, title) => notify({ type: "error", message, title }),
    info: (message, title) => notify({ type: "info", message, title }),
    warning: (message, title) => notify({ type: "warning", message, title }),
    dismiss,
    clear,
  };
}
