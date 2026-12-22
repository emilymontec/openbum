import { apiClient } from "./apiClient";
import type { Paginated } from "@/types/api";
import type {
  CreateNodeInput,
  NodeHealthCheck,
  NodeMetrics,
  NodeSetupResult,
  NodeState,
  NodeStateChangeInput,
  NodeTestResult,
  StorageNode,
  UpdateNodeInput,
} from "@/types/node";
import type { Story } from "@/types/story";

export type ListNodesParams = {
  state?: NodeState;
  provider?: string;
  limit?: number;
  offset?: number;
  sort?: string;
};

export type PaginationParams = {
  limit?: number;
  offset?: number;
};

/** `GET /nodes` */
export function listNodes(params?: ListNodesParams): Promise<Paginated<StorageNode>> {
  return apiClient.get<Paginated<StorageNode>>("/nodes", { query: params });
}

/** `POST /nodes` — requiere `Idempotency-Key`. */
export function createNode(input: CreateNodeInput, idempotencyKey?: string): Promise<StorageNode> {
  return apiClient.post<StorageNode>("/nodes", input, { idempotencyKey });
}

/** `GET /nodes/{node_id}` */
export function getNode(nodeId: string): Promise<StorageNode> {
  return apiClient.get<StorageNode>(`/nodes/${nodeId}`);
}

/** `PATCH /nodes/{node_id}` — `password` opcional. */
export function updateNode(nodeId: string, input: UpdateNodeInput): Promise<StorageNode> {
  return apiClient.patch<StorageNode>(`/nodes/${nodeId}`, input);
}

/** `DELETE /nodes/{node_id}?confirm=true` */
export function deleteNode(nodeId: string, confirm = true): Promise<void> {
  return apiClient.delete<void>(`/nodes/${nodeId}`, { query: { confirm } });
}

/** `POST /nodes/{node_id}/test` */
export function testNode(nodeId: string): Promise<NodeTestResult> {
  return apiClient.post<NodeTestResult>(`/nodes/${nodeId}/test`);
}

/** `POST /nodes/{node_id}/setup` */
export function setupNode(nodeId: string): Promise<NodeSetupResult> {
  return apiClient.post<NodeSetupResult>(`/nodes/${nodeId}/setup`);
}

/** `POST /nodes/{node_id}/state` */
export function changeNodeState(
  nodeId: string,
  input: NodeStateChangeInput,
): Promise<StorageNode> {
  return apiClient.post<StorageNode>(`/nodes/${nodeId}/state`, input);
}

/** `POST /nodes/{node_id}/check` */
export function checkNode(nodeId: string): Promise<NodeHealthCheck> {
  return apiClient.post<NodeHealthCheck>(`/nodes/${nodeId}/check`);
}

/** `GET /nodes/{node_id}/health-checks` */
export function listNodeHealthChecks(
  nodeId: string,
  params?: PaginationParams,
): Promise<Paginated<NodeHealthCheck>> {
  return apiClient.get<Paginated<NodeHealthCheck>>(`/nodes/${nodeId}/health-checks`, {
    query: params,
  });
}

/** `GET /nodes/{node_id}/metrics` */
export function getNodeMetrics(nodeId: string): Promise<NodeMetrics> {
  return apiClient.get<NodeMetrics>(`/nodes/${nodeId}/metrics`);
}

/** `GET /nodes/{node_id}/stories` */
export function listNodeStories(
  nodeId: string,
  params?: PaginationParams,
): Promise<Paginated<Story>> {
  return apiClient.get<Paginated<Story>>(`/nodes/${nodeId}/stories`, { query: params });
}
