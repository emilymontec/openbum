import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { getAssignment } from "@/services/routingApi";
import {
  archiveStory,
  createStory,
  deleteStory,
  getActiveStory,
  getStory,
  getStorySettings,
  listStories,
  restoreStory,
  setActiveStory,
  updateStory,
  updateStorySettings,
} from "@/services/storiesApi";
import type { ListStoriesParams } from "@/services/storiesApi";
import type {
  CreateStoryInput,
  SetActiveStoryInput,
  UpdateStoryInput,
  UpdateStorySettingsInput,
} from "@/types/story";

export const storyKeys = {
  all: ["stories"] as const,
  list: (params: ListStoriesParams) => ["stories", "list", params] as const,
  detail: (storyId: string) => ["stories", "detail", storyId] as const,
  assignment: (storyId: string) => ["assignments", storyId] as const,
  active: ["stories", "active"] as const,
  settings: (storyId: string) => ["stories", "settings", storyId] as const,
};

export function useStories(params: ListStoriesParams) {
  return useQuery({
    queryKey: storyKeys.list(params),
    queryFn: () => listStories(params),
  });
}

export function useStory(storyId: string | undefined) {
  return useQuery({
    queryKey: storyKeys.detail(storyId ?? ""),
    queryFn: () => getStory(storyId as string),
    enabled: Boolean(storyId),
  });
}

export function useStoryAssignment(storyId: string | undefined) {
  return useQuery({
    queryKey: storyKeys.assignment(storyId ?? ""),
    queryFn: () => getAssignment(storyId as string),
    enabled: Boolean(storyId),
    retry: false,
  });
}

export function useCreateStory() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ input, idempotencyKey }: { input: CreateStoryInput; idempotencyKey: string }) =>
      createStory(input, idempotencyKey),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: storyKeys.all });
      void queryClient.invalidateQueries({ queryKey: ["assignments"] });
    },
  });
}

export function useUpdateStory(storyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: UpdateStoryInput) => updateStory(storyId, input),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: storyKeys.detail(storyId) });
      void queryClient.invalidateQueries({ queryKey: storyKeys.all });
    },
  });
}

export function useArchiveStory() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (storyId: string) => archiveStory(storyId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: storyKeys.all });
    },
  });
}

export function useRestoreStory() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (storyId: string) => restoreStory(storyId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: storyKeys.all });
    },
  });
}

export function useDeleteStory() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (storyId: string) => deleteStory(storyId, true),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: storyKeys.all });
    },
  });
}

export function useActiveStory() {
  return useQuery({
    queryKey: storyKeys.active,
    queryFn: getActiveStory,
  });
}

export function useSetActiveStory() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: SetActiveStoryInput) => setActiveStory(input),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: storyKeys.active });
    },
  });
}

export function useStorySettings(storyId: string | undefined) {
  return useQuery({
    queryKey: storyKeys.settings(storyId ?? ""),
    queryFn: () => getStorySettings(storyId as string),
    enabled: Boolean(storyId),
  });
}

export function useUpdateStorySettings(storyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: UpdateStorySettingsInput) => updateStorySettings(storyId, input),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: storyKeys.settings(storyId) });
    },
  });
}
