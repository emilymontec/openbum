import type { StatusTone } from "@/components/StatusDot";
import type { NodeState } from "@/types/node";

/** Etiquetas en español para los estados de nodo del contrato. */
export const NODE_STATE_LABELS: Record<NodeState, string> = {
  active: "Activo",
  full: "Completo",
  readonly: "Solo lectura",
  offline: "Desconectado",
  error: "Error",
  maintenance: "Mantenimiento",
  pending_setup: "Pendiente de inicializar",
};

/** Tono visual asociado a cada estado de nodo. */
export function nodeStateTone(state: NodeState): StatusTone {
  switch (state) {
    case "active":
      return "success";
    case "pending_setup":
    case "full":
      return "warning";
    case "error":
    case "offline":
      return "danger";
    case "maintenance":
    case "readonly":
      return "info";
    default:
      return "neutral";
  }
}

/** Opciones de estado para filtros y selects. */
export const NODE_STATE_OPTIONS: NodeState[] = [
  "active",
  "full",
  "readonly",
  "offline",
  "error",
  "maintenance",
  "pending_setup",
];
