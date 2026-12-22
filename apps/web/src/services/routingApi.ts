import { apiClient } from "./apiClient";
import type { Paginated } from "@/types/api";
import type {
  PlacementPreview,
  PlacementPreviewInput,
  RoutingConfig,
  RoutingConfigPatch,
} from "@/types/routing";
import type { StoryAssignment } from "@/types/story";

/** `GET /routing/config` */
export function getRoutingConfig(): Promise<RoutingConfig> {
  return apiClient.get<RoutingConfig>("/routing/config");
}

/** `PATCH /routing/config` */
export function updateRoutingConfig(patch: RoutingConfigPatch): Promise<RoutingConfig> {
  return apiClient.patch<RoutingConfig>("/routing/config", patch);
}

/** `POST /routing/preview` — calcula el nodo destino sin crear la Historia. */
export function previewPlacement(input: PlacementPreviewInput): Promise<PlacementPreview> {
  return apiClient.post<PlacementPreview>("/routing/preview", input);
}

export type ListAssignmentsParams = {
  limit?: number;
  offset?: number;
};

/** `GET /assignments` */
export function listAssignments(
  params?: ListAssignmentsParams,
): Promise<Paginated<StoryAssignment>> {
  return apiClient.get<Paginated<StoryAssignment>>("/assignments", { query: params });
}

/** `GET /assignments/{story_id}` */
export function getAssignment(storyId: string): Promise<StoryAssignment> {
  return apiClient.get<StoryAssignment>(`/assignments/${storyId}`);
}
