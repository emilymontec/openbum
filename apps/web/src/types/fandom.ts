/** Tipos del dominio de fandoms, personajes y relaciones (Fase 5). */

export type FandomStatus = "active" | "archived" | "merged";
export type CharacterOrigin =
  | "user_input"
  | "import"
  | "extracted"
  | "ai_suggested"
  | "ai_inferred"
  | "user_confirmed";
export type ConfirmationState = "canon" | "interpretation" | "fanon";
export type CharacterKind = "adaptation" | "original";

export interface HistoryEntry {
  at: string;
  by: string;
  change: string;
  previous?: Record<string, unknown>;
}

export interface Fandom {
  id: string;
  name: string;
  description: string | null;
  notes: string | null;
  status: FandomStatus;
  merged_into_id: string | null;
  created_at: string;
  updated_at: string;
  archived_at: string | null;
}

export interface CreateFandomInput {
  name: string;
  description?: string | null;
  notes?: string | null;
}

/** Respuesta de `POST /fandoms`: incluye posibles duplicados (RF-05.1). */
export interface CreateFandomResponse {
  fandom: Fandom;
  duplicate_candidates: DuplicateCandidate[];
}

export interface MergeFandomInput {
  duplicate_id: string;
}

export interface StoryUsingFandom {
  story_id: string;
  story_title: string;
  story_fandom_id: string;
  linked_at: string;
}

export interface DiscardSuggestionInput {
  reason?: string | null;
}

export interface PromoteStoryCharacterInput {
  fandom_id: string;
}

export interface UpdateFandomInput {
  name?: string;
  description?: string | null;
  notes?: string | null;
}

export interface FandomSource {
  id: string;
  fandom_id: string;
  source_type: string;
  location: string | null;
  notes: string | null;
  created_at: string;
}

export interface CreateFandomSourceInput {
  source_type?: string;
  location?: string | null;
  notes?: string | null;
}

export interface DuplicateCandidate {
  entry_id: string;
  name: string;
  similarity: number;
}

export interface FandomCharacter {
  id: string;
  fandom_id: string;
  name: string;
  aliases: string[];
  profile: Record<string, unknown>;
  notes: string | null;
  origin: CharacterOrigin;
  status: FandomStatus;
  merged_into_id: string | null;
  history: HistoryEntry[];
  created_at: string;
  updated_at: string;
  archived_at: string | null;
}

export interface CreateFandomCharacterInput {
  name: string;
  aliases?: string[];
  profile?: Record<string, unknown>;
  notes?: string | null;
  origin?: CharacterOrigin;
}

export interface CreateFandomCharacterResponse {
  character: FandomCharacter;
  duplicate_candidates: DuplicateCandidate[];
}

export interface UpdateFandomCharacterInput {
  name?: string;
  aliases?: string[];
  profile?: Record<string, unknown>;
  notes?: string | null;
  origin?: CharacterOrigin;
}

export interface MergeFandomCharacterInput {
  duplicate_id: string;
}

export interface FandomRelationship {
  id: string;
  fandom_id: string;
  from_character_id: string;
  to_character_id: string;
  kind: string;
  confirmation_state: ConfirmationState;
  notes: string | null;
  evolution: Array<Record<string, unknown>>;
  created_at: string;
  updated_at: string;
}

export interface CreateFandomRelationshipInput {
  from_character_id: string;
  to_character_id: string;
  kind?: string;
  confirmation_state?: ConfirmationState;
  notes?: string | null;
}

export interface StoryFandom {
  id: string;
  story_id: string;
  fandom_id: string;
  local_notes: Record<string, unknown>;
  created_at: string;
  fandom?: Fandom | null;
}

export interface LinkFandomInput {
  fandom_id: string;
  local_notes?: Record<string, unknown>;
}

export interface EffectiveCharacter {
  base: Record<string, unknown> | null;
  overrides: Record<string, unknown>;
  effective: Record<string, unknown>;
}

export interface StoryCharacter {
  id: string;
  story_id: string;
  base_character_id: string | null;
  name: string;
  kind: CharacterKind;
  profile: Record<string, unknown>;
  overrides: Record<string, unknown>;
  notes: string | null;
  origin: CharacterOrigin;
  status: FandomStatus;
  created_at: string;
  updated_at: string;
  archived_at: string | null;
  view?: EffectiveCharacter | null;
}

export interface CreateStoryCharacterInput {
  name: string;
  base_character_id?: string | null;
  profile?: Record<string, unknown>;
  overrides?: Record<string, unknown>;
  notes?: string | null;
  origin?: CharacterOrigin;
}

export interface UpdateStoryCharacterInput {
  name?: string;
  profile?: Record<string, unknown>;
  overrides?: Record<string, unknown>;
  notes?: string | null;
}

export interface StoryRelationship {
  id: string;
  story_id: string;
  from_character_id: string;
  to_character_id: string;
  kind: string;
  perspective: Record<string, unknown>;
  confirmation_state: ConfirmationState;
  notes: string | null;
  evolution: Array<Record<string, unknown>>;
  created_at: string;
  updated_at: string;
}

export interface CreateStoryRelationshipInput {
  from_character_id: string;
  to_character_id: string;
  kind?: string;
  perspective?: Record<string, unknown>;
  confirmation_state?: ConfirmationState;
  notes?: string | null;
}

export interface UpdateStoryRelationshipInput {
  kind?: string;
  perspective?: Record<string, unknown>;
  confirmation_state?: ConfirmationState;
  notes?: string | null;
  add_evolution_event?: string;
}

export interface ReferenceNode {
  node_id: string;
  node_name: string;
}

export interface SetReferenceNodeInput {
  node_id: string;
}
