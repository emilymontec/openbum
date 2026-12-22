/** Tipos del dominio de enrutamiento y asignación (sección 5 del contrato). */

export type RoutingPolicy =
  | "capacity_balanced"
  | "load_balanced"
  | "manual"
  | "priority"
  | "automatic";

export const ROUTING_POLICY_LABELS: Record<RoutingPolicy, string> = {
  capacity_balanced: "Balanceo por capacidad",
  load_balanced: "Balanceo por carga",
  manual: "Asignación manual",
  priority: "Asignación por prioridad",
  automatic: "Distribución automática",
};

export interface RoutingConfig {
  active_policy: RoutingPolicy;
  capacity_warning_percent: number;
  auto_assign_enabled: boolean;
  policy_params: Record<string, unknown>;
}

export type RoutingConfigPatch = Partial<RoutingConfig>;

export interface PlacementPreviewInput {
  capacity_bytes?: number | null;
  preferred_node_id?: string | null;
}

export interface PlacementCandidate {
  node_id: string;
  score: number;
  eligible: boolean;
  reason?: string;
}

export interface PlacementPreview {
  selected_node_id: string | null;
  policy: string;
  reason: string;
  candidates: PlacementCandidate[];
}
