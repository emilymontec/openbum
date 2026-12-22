import { apiClient } from "./apiClient";
import type { Paginated } from "@/types/api";
import type {
  CreateFandomCharacterInput,
  CreateFandomCharacterResponse,
  CreateFandomInput,
  CreateFandomRelationshipInput,
  CreateFandomResponse,
  CreateFandomSourceInput,
  CreateStoryCharacterInput,
  CreateStoryRelationshipInput,
  DiscardSuggestionInput,
  Fandom,
  FandomCharacter,
  FandomRelationship,
  FandomSource,
  FandomStatus,
  LinkFandomInput,
  MergeFandomInput,
  PromoteStoryCharacterInput,
  ReferenceNode,
  SetReferenceNodeInput,
  StoryCharacter,
  StoryFandom,
  StoryRelationship,
  StoryUsingFandom,
  UpdateFandomCharacterInput,
  UpdateFandomInput,
  UpdateStoryCharacterInput,
  UpdateStoryRelationshipInput,
} from "@/types/fandom";

export type ListFandomsParams = {
  status?: FandomStatus;
  q?: string;
  limit?: number;
  offset?: number;
};

export type ListFandomCharactersParams = {
  status?: FandomStatus;
  q?: string;
  limit?: number;
  offset?: number;
};

export type ListStoryCharactersParams = {
  kind?: "adaptation" | "original";
  status?: FandomStatus;
  q?: string;
  limit?: number;
  offset?: number;
};

// --- Nodo de referencia (ADR-0011) -------------------------------------------

export function getReferenceNode(): Promise<ReferenceNode> {
  return apiClient.get<ReferenceNode>("/fandoms/config/reference-node");
}

export function setReferenceNode(input: SetReferenceNodeInput): Promise<ReferenceNode> {
  return apiClient.put<ReferenceNode>("/fandoms/config/reference-node", input);
}

// --- Fandoms ------------------------------------------------------------------

export function listFandoms(params?: ListFandomsParams): Promise<Paginated<Fandom>> {
  return apiClient.get<Paginated<Fandom>>("/fandoms", { query: params });
}

export function createFandom(input: CreateFandomInput): Promise<CreateFandomResponse> {
  return apiClient.post<CreateFandomResponse>("/fandoms", input);
}

export function getFandom(fandomId: string): Promise<Fandom> {
  return apiClient.get<Fandom>(`/fandoms/${fandomId}`);
}

export function updateFandom(fandomId: string, input: UpdateFandomInput): Promise<Fandom> {
  return apiClient.patch<Fandom>(`/fandoms/${fandomId}`, input);
}

export function archiveFandom(fandomId: string): Promise<Fandom> {
  return apiClient.post<Fandom>(`/fandoms/${fandomId}/archive`, undefined, {
    query: { confirm: true },
  });
}

export function restoreFandom(fandomId: string): Promise<Fandom> {
  return apiClient.post<Fandom>(`/fandoms/${fandomId}/restore`);
}

/** Borrado definitivo: se rechaza si alguna Historia todavía depende del fandom. */
export function deleteFandom(fandomId: string): Promise<void> {
  return apiClient.delete<void>(`/fandoms/${fandomId}`, { query: { confirm: true } });
}

export function mergeFandom(fandomId: string, input: MergeFandomInput): Promise<Fandom> {
  return apiClient.post<Fandom>(`/fandoms/${fandomId}/merge`, input);
}

export function listStoriesUsingFandom(fandomId: string): Promise<StoryUsingFandom[]> {
  return apiClient.get<StoryUsingFandom[]>(`/fandoms/${fandomId}/stories`);
}

// --- Fuentes --------------------------------------------------------------------

export function listFandomSources(fandomId: string): Promise<FandomSource[]> {
  return apiClient.get<FandomSource[]>(`/fandoms/${fandomId}/sources`);
}

export function createFandomSource(
  fandomId: string,
  input: CreateFandomSourceInput,
): Promise<FandomSource> {
  return apiClient.post<FandomSource>(`/fandoms/${fandomId}/sources`, input);
}

// --- Personajes base --------------------------------------------------------------

export function listFandomCharacters(
  fandomId: string,
  params?: ListFandomCharactersParams,
): Promise<Paginated<FandomCharacter>> {
  return apiClient.get<Paginated<FandomCharacter>>(`/fandoms/${fandomId}/characters`, {
    query: params,
  });
}

export function createFandomCharacter(
  fandomId: string,
  input: CreateFandomCharacterInput,
): Promise<CreateFandomCharacterResponse> {
  return apiClient.post<CreateFandomCharacterResponse>(`/fandoms/${fandomId}/characters`, input);
}

export function getFandomCharacter(characterId: string): Promise<FandomCharacter> {
  return apiClient.get<FandomCharacter>(`/fandoms/characters/${characterId}`);
}

export function updateFandomCharacter(
  characterId: string,
  input: UpdateFandomCharacterInput,
): Promise<FandomCharacter> {
  return apiClient.patch<FandomCharacter>(`/fandoms/characters/${characterId}`, input);
}

export function archiveFandomCharacter(characterId: string): Promise<FandomCharacter> {
  return apiClient.post<FandomCharacter>(`/fandoms/characters/${characterId}/archive`, undefined, {
    query: { confirm: true },
  });
}

export function mergeFandomCharacter(
  characterId: string,
  duplicateId: string,
): Promise<FandomCharacter> {
  return apiClient.post<FandomCharacter>(`/fandoms/characters/${characterId}/merge`, {
    duplicate_id: duplicateId,
  });
}

/** Descarta una sugerencia/inferencia de IA; rechazado para datos ya confirmados. */
export function discardFandomCharacterSuggestion(
  characterId: string,
  input?: DiscardSuggestionInput,
): Promise<FandomCharacter> {
  return apiClient.post<FandomCharacter>(
    `/fandoms/characters/${characterId}/discard`,
    input ?? {},
  );
}

// --- Relaciones canónicas -----------------------------------------------------

export function listFandomRelationships(fandomId: string): Promise<FandomRelationship[]> {
  return apiClient.get<FandomRelationship[]>(`/fandoms/${fandomId}/relationships`);
}

export function createFandomRelationship(
  fandomId: string,
  input: CreateFandomRelationshipInput,
): Promise<FandomRelationship> {
  return apiClient.post<FandomRelationship>(`/fandoms/${fandomId}/relationships`, input);
}

// --- Asociación de fandoms a una Historia --------------------------------------

export function listStoryFandoms(storyId: string): Promise<StoryFandom[]> {
  return apiClient.get<StoryFandom[]>(`/stories/${storyId}/fandoms`);
}

export function linkStoryFandom(storyId: string, input: LinkFandomInput): Promise<StoryFandom> {
  return apiClient.post<StoryFandom>(`/stories/${storyId}/fandoms`, input);
}

export function unlinkStoryFandom(storyId: string, linkId: string): Promise<void> {
  return apiClient.delete<void>(`/stories/${storyId}/fandoms/${linkId}`, {
    query: { confirm: true },
  });
}

// --- Personajes de la Historia -------------------------------------------------

export function listStoryCharacters(
  storyId: string,
  params?: ListStoryCharactersParams,
): Promise<Paginated<StoryCharacter>> {
  return apiClient.get<Paginated<StoryCharacter>>(`/stories/${storyId}/characters`, {
    query: params,
  });
}

export function createStoryCharacter(
  storyId: string,
  input: CreateStoryCharacterInput,
): Promise<StoryCharacter> {
  return apiClient.post<StoryCharacter>(`/stories/${storyId}/characters`, input);
}

export function getStoryCharacter(storyId: string, characterId: string): Promise<StoryCharacter> {
  return apiClient.get<StoryCharacter>(`/stories/${storyId}/characters/${characterId}`);
}

export function updateStoryCharacter(
  storyId: string,
  characterId: string,
  input: UpdateStoryCharacterInput,
): Promise<StoryCharacter> {
  return apiClient.patch<StoryCharacter>(`/stories/${storyId}/characters/${characterId}`, input);
}

export function archiveStoryCharacter(
  storyId: string,
  characterId: string,
): Promise<StoryCharacter> {
  return apiClient.post<StoryCharacter>(
    `/stories/${storyId}/characters/${characterId}/archive`,
    undefined,
    { query: { confirm: true } },
  );
}

/** Descarta una sugerencia/inferencia de IA; rechazado para datos ya confirmados. */
export function discardStoryCharacterSuggestion(
  storyId: string,
  characterId: string,
  input?: DiscardSuggestionInput,
): Promise<StoryCharacter> {
  return apiClient.post<StoryCharacter>(
    `/stories/${storyId}/characters/${characterId}/discard`,
    input ?? {},
  );
}

/** Incorpora al repositorio de fandom un personaje originalmente exclusivo de la Historia. */
export function promoteStoryCharacterToFandom(
  storyId: string,
  characterId: string,
  input: PromoteStoryCharacterInput,
): Promise<StoryCharacter> {
  return apiClient.post<StoryCharacter>(
    `/stories/${storyId}/characters/${characterId}/promote-to-fandom`,
    input,
  );
}

// --- Relaciones dentro de la Historia -------------------------------------------

export function listStoryRelationships(
  storyId: string,
  characterId?: string,
): Promise<StoryRelationship[]> {
  return apiClient.get<StoryRelationship[]>(`/stories/${storyId}/relationships`, {
    query: { character_id: characterId },
  });
}

export function createStoryRelationship(
  storyId: string,
  input: CreateStoryRelationshipInput,
): Promise<StoryRelationship> {
  return apiClient.post<StoryRelationship>(`/stories/${storyId}/relationships`, input);
}

export function updateStoryRelationship(
  storyId: string,
  relationshipId: string,
  input: UpdateStoryRelationshipInput,
): Promise<StoryRelationship> {
  return apiClient.patch<StoryRelationship>(
    `/stories/${storyId}/relationships/${relationshipId}`,
    input,
  );
}
