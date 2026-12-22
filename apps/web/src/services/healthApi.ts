import { apiClient } from "./apiClient";
import type { HealthResponse, ReadyResponse } from "@/types/api";
import type { NodesHealthResponse } from "@/types/node";

/** `GET /health` — latidos y versión. */
export function getHealth(): Promise<HealthResponse> {
  return apiClient.get<HealthResponse>("/health");
}

/** `GET /health/ready` — comprobación de dependencias esenciales. */
export function getReadiness(): Promise<ReadyResponse> {
  return apiClient.get<ReadyResponse>("/health/ready");
}

/** `GET /health/nodes` — resumen del estado de todos los nodos. */
export function getNodesHealth(): Promise<NodesHealthResponse> {
  return apiClient.get<NodesHealthResponse>("/health/nodes");
}
