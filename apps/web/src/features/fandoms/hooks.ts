import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  archiveFandom,
  archiveFandomCharacter,
  createFandom,
  createFandomCharacter,
  createFandomRelationship,
  createFandomSource,
  deleteFandom,
  discardFandomCharacterSuggestion,
  getFandom,
  getFandomCharacter,
  getReferenceNode,
  listFandomCharacters,
  listFandomRelationships,
  listFandomSources,
  listFandoms,
  listStoriesUsingFandom,
  mergeFandom,
  mergeFandomCharacter,
  restoreFandom,
  setReferenceNode,
  updateFandom,
  updateFandomCharacter,
} from "@/services/fandomsApi";
import type {
  ListFandomCharactersParams,
  ListFandomsParams,
} from "@/services/fandomsApi";
import type {
  CreateFandomCharacterInput,
  CreateFandomInput,
  CreateFandomRelationshipInput,
  CreateFandomSourceInput,
  DiscardSuggestionInput,
  SetReferenceNodeInput,
  UpdateFandomCharacterInput,
  UpdateFandomInput,
} from "@/types/fandom";

export const fandomKeys = {
  all: ["fandoms"] as const,
  list: (params: ListFandomsParams) => ["fandoms", "list", params] as const,
  detail: (fandomId: string) => ["fandoms", "detail", fandomId] as const,
  sources: (fandomId: string) => ["fandoms", "sources", fandomId] as const,
  characters: (fandomId: string, params: ListFandomCharactersParams) =>
    ["fandoms", "characters", fandomId, params] as const,
  character: (characterId: string) => ["fandoms", "character", characterId] as const,
  relationships: (fandomId: string) => ["fandoms", "relationships", fandomId] as const,
  referenceNode: ["fandoms", "reference-node"] as const,
  stories: (fandomId: string) => ["fandoms", "stories", fandomId] as const,
};

export function useFandoms(params: ListFandomsParams) {
  return useQuery({
    queryKey: fandomKeys.list(params),
    queryFn: () => listFandoms(params),
  });
}

export function useFandom(fandomId: string | undefined) {
  return useQuery({
    queryKey: fandomKeys.detail(fandomId ?? ""),
    queryFn: () => getFandom(fandomId as string),
    enabled: Boolean(fandomId),
  });
}

export function useCreateFandom() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: CreateFandomInput) => createFandom(input),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: fandomKeys.all });
    },
  });
}

export function useUpdateFandom(fandomId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: UpdateFandomInput) => updateFandom(fandomId, input),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: fandomKeys.detail(fandomId) });
      void queryClient.invalidateQueries({ queryKey: fandomKeys.all });
    },
  });
}

export function useArchiveFandom() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (fandomId: string) => archiveFandom(fandomId),
    onSuccess: (_data, fandomId) => {
      void queryClient.invalidateQueries({ queryKey: fandomKeys.detail(fandomId) });
      void queryClient.invalidateQueries({ queryKey: fandomKeys.all });
    },
  });
}

export function useRestoreFandom() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (fandomId: string) => restoreFandom(fandomId),
    onSuccess: (_data, fandomId) => {
      void queryClient.invalidateQueries({ queryKey: fandomKeys.detail(fandomId) });
      void queryClient.invalidateQueries({ queryKey: fandomKeys.all });
    },
  });
}

/** Borrado definitivo: rechazado si alguna Historia depende del fandom (RF-05.1). */
export function useDeleteFandom() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (fandomId: string) => deleteFandom(fandomId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: fandomKeys.all });
    },
  });
}

export function useMergeFandom(fandomId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (duplicateId: string) => mergeFandom(fandomId, { duplicate_id: duplicateId }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: fandomKeys.detail(fandomId) });
      void queryClient.invalidateQueries({ queryKey: fandomKeys.all });
    },
  });
}

export function useStoriesUsingFandom(fandomId: string | undefined) {
  return useQuery({
    queryKey: fandomKeys.stories(fandomId ?? ""),
    queryFn: () => listStoriesUsingFandom(fandomId as string),
    enabled: Boolean(fandomId),
  });
}

export function useFandomSources(fandomId: string | undefined) {
  return useQuery({
    queryKey: fandomKeys.sources(fandomId ?? ""),
    queryFn: () => listFandomSources(fandomId as string),
    enabled: Boolean(fandomId),
  });
}

export function useCreateFandomSource(fandomId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: CreateFandomSourceInput) => createFandomSource(fandomId, input),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: fandomKeys.sources(fandomId) });
    },
  });
}

export function useFandomCharacters(fandomId: string | undefined, params: ListFandomCharactersParams) {
  return useQuery({
    queryKey: fandomKeys.characters(fandomId ?? "", params),
    queryFn: () => listFandomCharacters(fandomId as string, params),
    enabled: Boolean(fandomId),
  });
}

export function useFandomCharacter(characterId: string | undefined) {
  return useQuery({
    queryKey: fandomKeys.character(characterId ?? ""),
    queryFn: () => getFandomCharacter(characterId as string),
    enabled: Boolean(characterId),
  });
}

export function useCreateFandomCharacter(fandomId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: CreateFandomCharacterInput) => createFandomCharacter(fandomId, input),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["fandoms", "characters", fandomId] });
    },
  });
}

export function useUpdateFandomCharacter(characterId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: UpdateFandomCharacterInput) => updateFandomCharacter(characterId, input),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: fandomKeys.character(characterId) });
      void queryClient.invalidateQueries({ queryKey: ["fandoms", "characters"] });
    },
  });
}

export function useArchiveFandomCharacter() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (characterId: string) => archiveFandomCharacter(characterId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["fandoms", "characters"] });
      void queryClient.invalidateQueries({ queryKey: ["fandoms", "character"] });
    },
  });
}

/** Descarta una sugerencia de IA (origin ai_suggested/ai_inferred); distinto de archivar. */
export function useDiscardFandomCharacterSuggestion() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      characterId,
      input,
    }: {
      characterId: string;
      input?: DiscardSuggestionInput;
    }) => discardFandomCharacterSuggestion(characterId, input),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["fandoms", "characters"] });
      void queryClient.invalidateQueries({ queryKey: ["fandoms", "character"] });
    },
  });
}

export function useMergeFandomCharacter() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ characterId, duplicateId }: { characterId: string; duplicateId: string }) =>
      mergeFandomCharacter(characterId, duplicateId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["fandoms", "characters"] });
      void queryClient.invalidateQueries({ queryKey: ["fandoms", "character"] });
    },
  });
}

export function useFandomRelationships(fandomId: string | undefined) {
  return useQuery({
    queryKey: fandomKeys.relationships(fandomId ?? ""),
    queryFn: () => listFandomRelationships(fandomId as string),
    enabled: Boolean(fandomId),
  });
}

export function useCreateFandomRelationship(fandomId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: CreateFandomRelationshipInput) =>
      createFandomRelationship(fandomId, input),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: fandomKeys.relationships(fandomId) });
    },
  });
}

export function useReferenceNode() {
  return useQuery({
    queryKey: fandomKeys.referenceNode,
    queryFn: getReferenceNode,
  });
}

export function useSetReferenceNode() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: SetReferenceNodeInput) => setReferenceNode(input),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: fandomKeys.referenceNode });
    },
  });
}
