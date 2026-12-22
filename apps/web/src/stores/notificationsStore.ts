import { create } from "zustand";

export type NotificationType = "success" | "error" | "info" | "warning";

export interface Notification {
  id: string;
  type: NotificationType;
  title?: string;
  message: string;
  duration: number;
}

export interface NotifyInput {
  type: NotificationType;
  message: string;
  title?: string;
  duration?: number;
}

interface NotificationsState {
  notifications: Notification[];
  notify: (input: NotifyInput) => string;
  dismiss: (id: string) => void;
  clear: () => void;
}

let counter = 0;

/**
 * Bandeja de notificaciones (toasts) en memoria durante la sesión.
 * Nunca se persiste en el navegador (ADR-0014).
 */
export const useNotificationsStore = create<NotificationsState>((set, get) => ({
  notifications: [],
  notify: ({ type, title, message, duration }) => {
    counter += 1;
    const id = `toast-${Date.now().toString(36)}-${counter}`;
    const resolvedDuration = duration ?? (type === "error" ? 8000 : 5000);
    set((state) => ({
      notifications: [...state.notifications, { id, type, title, message, duration: resolvedDuration }],
    }));
    if (resolvedDuration > 0) {
      setTimeout(() => {
        get().dismiss(id);
      }, resolvedDuration);
    }
    return id;
  },
  dismiss: (id) =>
    set((state) => ({ notifications: state.notifications.filter((item) => item.id !== id) })),
  clear: () => set({ notifications: [] }),
}));
