import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  archiveStoryCharacter,
  createStoryCharacter,
  createStoryRelationship,
  discardStoryCharacterSuggestion,
  linkStoryFandom,
  listStoryCharacters,
  listStoryFandoms,
  listStoryRelationships,
  promoteStoryCharacterToFandom,
  unlinkStoryFandom,
  updateStoryCharacter,
  updateStoryRelationship,
} from "@/services/fandomsApi";
import type { ListStoryCharactersParams } from "@/services/fandomsApi";
import type {
  CreateStoryCharacterInput,
  CreateStoryRelationshipInput,
  DiscardSuggestionInput,
  LinkFandomInput,
  PromoteStoryCharacterInput,
  UpdateStoryCharacterInput,
  UpdateStoryRelationshipInput,
} from "@/types/fandom";

export const storyFandomKeys = {
  fandoms: (storyId: string) => ["stories", storyId, "fandoms"] as const,
  characters: (storyId: string, params: ListStoryCharactersParams) =>
    ["stories", storyId, "characters", params] as const,
  relationships: (storyId: string, characterId?: string) =>
    ["stories", storyId, "relationships", characterId ?? null] as const,
};

export function useStoryFandoms(storyId: string | undefined) {
  return useQuery({
    queryKey: storyFandomKeys.fandoms(storyId ?? ""),
    queryFn: () => listStoryFandoms(storyId as string),
    enabled: Boolean(storyId),
  });
}

export function useLinkStoryFandom(storyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: LinkFandomInput) => linkStoryFandom(storyId, input),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: storyFandomKeys.fandoms(storyId) });
    },
  });
}

export function useUnlinkStoryFandom(storyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (linkId: string) => unlinkStoryFandom(storyId, linkId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: storyFandomKeys.fandoms(storyId) });
    },
  });
}

export function useStoryCharacters(storyId: string | undefined, params: ListStoryCharactersParams) {
  return useQuery({
    queryKey: storyFandomKeys.characters(storyId ?? "", params),
    queryFn: () => listStoryCharacters(storyId as string, params),
    enabled: Boolean(storyId),
  });
}

export function useCreateStoryCharacter(storyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: CreateStoryCharacterInput) => createStoryCharacter(storyId, input),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["stories", storyId, "characters"] });
    },
  });
}

export function useUpdateStoryCharacter(storyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ characterId, input }: { characterId: string; input: UpdateStoryCharacterInput }) =>
      updateStoryCharacter(storyId, characterId, input),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["stories", storyId, "characters"] });
    },
  });
}

export function useArchiveStoryCharacter(storyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (characterId: string) => archiveStoryCharacter(storyId, characterId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["stories", storyId, "characters"] });
    },
  });
}

/** Descarta una sugerencia de IA sobre un personaje de la Historia (origin ai_suggested/ai_inferred). */
export function useDiscardStoryCharacterSuggestion(storyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      characterId,
      input,
    }: {
      characterId: string;
      input?: DiscardSuggestionInput;
    }) => discardStoryCharacterSuggestion(storyId, characterId, input),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["stories", storyId, "characters"] });
    },
  });
}

/** Promueve un personaje original (sin base_character_id) a ficha de fandom reutilizable. */
export function usePromoteStoryCharacterToFandom(storyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      characterId,
      input,
    }: {
      characterId: string;
      input: PromoteStoryCharacterInput;
    }) => promoteStoryCharacterToFandom(storyId, characterId, input),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["stories", storyId, "characters"] });
    },
  });
}

export function useStoryRelationships(storyId: string | undefined, characterId?: string) {
  return useQuery({
    queryKey: storyFandomKeys.relationships(storyId ?? "", characterId),
    queryFn: () => listStoryRelationships(storyId as string, characterId),
    enabled: Boolean(storyId),
  });
}

export function useCreateStoryRelationship(storyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: CreateStoryRelationshipInput) => createStoryRelationship(storyId, input),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["stories", storyId, "relationships"] });
    },
  });
}

export function useUpdateStoryRelationship(storyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      relationshipId,
      input,
    }: {
      relationshipId: string;
      input: UpdateStoryRelationshipInput;
    }) => updateStoryRelationship(storyId, relationshipId, input),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["stories", storyId, "relationships"] });
    },
  });
}
