import type { PersistenceInfo } from "./api";

/** Tipos del dominio de Historias (sección 6 del contrato). */

export type StoryStatus = "active" | "archived";

export interface Story {
  id: string;
  title: string;
  description: string | null;
  language: string;
  status: StoryStatus;
  version: number;
  created_at: string;
  updated_at: string;
  archived_at: string | null;
  node_id?: string | null;
}

export interface StoryAssignment {
  story_id: string;
  node_id: string;
  placement_policy: string;
  placement_reason: string;
  assigned_at: string;
  updated_at: string;
}

export interface CreateStoryInput {
  title: string;
  description?: string | null;
  language?: string;
  node_id?: string | null;
}

export interface UpdateStoryInput {
  title?: string;
  description?: string | null;
  language?: string;
  version: number;
}

/** Respuesta de `POST /stories`: incluye el bloque de persistencia. */
export interface CreateStoryResponse {
  story: Story;
  assignment: StoryAssignment;
  persistence: PersistenceInfo;
}

/**
 * Respuesta de `PATCH /stories/{id}`. El bloque `persistence` puede estar
 * presente; si no lo está, el frontend marca el guardado como pendiente.
 */
export type StoryUpdateResponse = Story & { persistence?: PersistenceInfo };

/** Configuración del AU de una Historia (`GET /stories/{id}/settings`). */
export interface StorySettings {
  story_id: string;
  general_instructions: Record<string, unknown>;
  writing_preferences: Record<string, unknown>;
  ai_config: Record<string, unknown>;
  updated_at: string;
}

export interface UpdateStorySettingsInput {
  general_instructions?: Record<string, unknown>;
  writing_preferences?: Record<string, unknown>;
  ai_config?: Record<string, unknown>;
}

/** Respuesta de `PATCH /stories/{id}/settings`. */
export type StorySettingsUpdateResponse = StorySettings & { persistence?: PersistenceInfo };

/** `GET /stories/active` y `PUT /stories/active`. */
export interface ActiveStory {
  active_story_id: string | null;
}

export interface SetActiveStoryInput {
  story_id: string | null;
}
