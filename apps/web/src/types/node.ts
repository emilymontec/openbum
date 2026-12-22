/** Tipos del dominio de nodos de almacenamiento (sección 4 del contrato). */

export type NodeState =
  | "active"
  | "full"
  | "readonly"
  | "offline"
  | "error"
  | "maintenance"
  | "pending_setup";

/** Transiciones de estado permitidas por el contrato. */
export const ALLOWED_STATE_TRANSITIONS: Record<NodeState, NodeState[]> = {
  pending_setup: ["active", "error"],
  active: ["readonly", "maintenance", "offline", "full"],
  readonly: ["active", "maintenance", "offline"],
  maintenance: ["active", "offline"],
  offline: ["active", "maintenance"],
  full: ["active", "readonly", "offline"],
  error: ["pending_setup", "offline", "active"],
};

export type MigrationState = "up_to_date" | "pending" | "unknown";

export interface StorageNode {
  id: string;
  name: string;
  provider: string;
  service_type: string;
  host: string;
  port: number;
  database_name: string;
  username: string;
  ssl_mode: string;
  state: NodeState;
  priority: number;
  max_connections: number;
  pool_size: number;
  capacity_bytes: number | null;
  used_bytes: number | null;
  available_bytes: number | null;
  stories_count: number;
  capacity_warning_percent: number;
  last_check_at: string | null;
  schema_version: string | null;
  migration_state: MigrationState | string;
  has_credentials: boolean;
  created_at: string;
  updated_at: string;
}

export interface CreateNodeInput {
  name: string;
  provider: string;
  service_type: string;
  host: string;
  port: number;
  database_name: string;
  username: string;
  password: string;
  ssl_mode?: string;
  connection_params?: Record<string, unknown>;
  priority?: number;
  max_connections?: number;
  pool_size?: number;
  capacity_bytes?: number | null;
  capacity_warning_percent?: number;
}

export type UpdateNodeInput = Partial<Omit<CreateNodeInput, "password">> & {
  password?: string;
};

export interface NodeStateChangeInput {
  state: NodeState;
  reason?: string;
  confirm?: boolean;
}

export interface NodeTestResult {
  ok: boolean;
  latency_ms: number | null;
  server_version: string | null;
  capabilities: {
    can_create_schema?: boolean;
    can_read_write?: boolean;
  } | null;
  error: string | null;
}

export interface NodeSetupResult {
  node_id: string;
  state: NodeState;
  schema_version: string;
  applied_revisions: string[];
  already_up_to_date: boolean;
}

export interface NodeHealthCheck {
  id: string;
  node_id: string;
  ok: boolean;
  state: NodeState;
  latency_ms: number | null;
  message: string | null;
  checked_at: string;
}

export interface NodeMetrics {
  node_id: string;
  capacity_bytes: number | null;
  used_bytes: number | null;
  available_bytes: number | null;
  used_percent: number | null;
  stories_count: number;
  connections: {
    max: number | null;
    pool: number | null;
    active: number | null;
  } | null;
  measured_at: string | null;
}

/** `GET /health/nodes` */
export interface NodeHealthSummary {
  id: string;
  name: string;
  state: NodeState;
  reachable: boolean;
  latency_ms: number | null;
  stories_count: number;
}

export interface NodesHealthResponse {
  nodes: NodeHealthSummary[];
}
