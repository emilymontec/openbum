import { useNotificationsStore } from "@/stores/notificationsStore";
import { Toast } from "./Toast";

/** Contenedor de notificaciones con región `aria-live` para lectores de pantalla. */
export function Toasts() {
  const notifications = useNotificationsStore((state) => state.notifications);
  const dismiss = useNotificationsStore((state) => state.dismiss);

  if (notifications.length === 0) {
    return null;
  }

  return (
    <div
      aria-live="polite"
      aria-atomic="false"
      aria-label="Notificaciones"
      className="pointer-events-none fixed bottom-4 right-4 z-[60] flex flex-col items-end gap-2"
    >
      {notifications.map((toast) => (
        <Toast key={toast.id} toast={toast} onDismiss={dismiss} />
      ))}
    </div>
  );
}
