import { apiClient } from "./apiClient";
import type { Paginated } from "@/types/api";
import type {
  ActiveStory,
  CreateStoryInput,
  CreateStoryResponse,
  SetActiveStoryInput,
  Story,
  StorySettings,
  StorySettingsUpdateResponse,
  StoryStatus,
  StoryUpdateResponse,
  UpdateStoryInput,
  UpdateStorySettingsInput,
} from "@/types/story";

export type ListStoriesParams = {
  status?: StoryStatus;
  node_id?: string;
  q?: string;
  limit?: number;
  offset?: number;
  sort?: string;
};

/** `GET /stories` */
export function listStories(params?: ListStoriesParams): Promise<Paginated<Story>> {
  return apiClient.get<Paginated<Story>>("/stories", { query: params });
}

/** `POST /stories` — requiere `Idempotency-Key`. Devuelve el bloque de persistencia. */
export function createStory(
  input: CreateStoryInput,
  idempotencyKey?: string,
): Promise<CreateStoryResponse> {
  return apiClient.post<CreateStoryResponse>("/stories", input, { idempotencyKey });
}

/** `GET /stories/{story_id}` */
export function getStory(storyId: string): Promise<Story> {
  return apiClient.get<Story>(`/stories/${storyId}`);
}

/** `PATCH /stories/{story_id}` — requiere `version`. */
export function updateStory(
  storyId: string,
  input: UpdateStoryInput,
): Promise<StoryUpdateResponse> {
  return apiClient.patch<StoryUpdateResponse>(`/stories/${storyId}`, input);
}

/** `GET /stories/active` */
export function getActiveStory(): Promise<ActiveStory> {
  return apiClient.get<ActiveStory>("/stories/active");
}

/** `PUT /stories/active` */
export function setActiveStory(input: SetActiveStoryInput): Promise<ActiveStory> {
  return apiClient.put<ActiveStory>("/stories/active", input);
}

/** `GET /stories/{story_id}/settings` */
export function getStorySettings(storyId: string): Promise<StorySettings> {
  return apiClient.get<StorySettings>(`/stories/${storyId}/settings`);
}

/** `PATCH /stories/{story_id}/settings` */
export function updateStorySettings(
  storyId: string,
  input: UpdateStorySettingsInput,
): Promise<StorySettingsUpdateResponse> {
  return apiClient.patch<StorySettingsUpdateResponse>(`/stories/${storyId}/settings`, input);
}

/** `POST /stories/{story_id}/archive` */
export function archiveStory(storyId: string): Promise<Story> {
  return apiClient.post<Story>(`/stories/${storyId}/archive`);
}

/** `POST /stories/{story_id}/restore` */
export function restoreStory(storyId: string): Promise<Story> {
  return apiClient.post<Story>(`/stories/${storyId}/restore`);
}

/** `DELETE /stories/{story_id}?confirm=true` */
export function deleteStory(storyId: string, confirm = true): Promise<void> {
  return apiClient.delete<void>(`/stories/${storyId}`, { query: { confirm } });
}
