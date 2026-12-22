/**
 * Tipos de detección híbrida de Historias y configuración sugerida
 * (RF-02.3/02.4). En la Fase 2 el análisis es heurístico y local; nunca
 * presenta una inferencia como hecho.
 */

export type DetectionAction = "assign" | "ask" | "create_new";
export type DetectionConfidence = "high" | "medium" | "low";
export type DetectionBasis = "explicit" | "inferred";

export interface DetectionRequest {
  text: string;
  active_story_id?: string | null;
}

export interface DetectionCandidate {
  story_id: string;
  title: string;
  score: number;
  matched_indicators: string[];
  basis: DetectionBasis;
}

export interface DetectionIndicators {
  au_markers: string[];
  fandom_mentions: string[];
  character_mentions: string[];
}

export interface DetectionResult {
  recommended_action: DetectionAction;
  confidence: DetectionConfidence;
  active_story_id: string | null;
  candidates: DetectionCandidate[];
  indicators: DetectionIndicators;
  reasons: string[];
  notes: string[];
}

export interface ConfigProposalRequest {
  text: string;
  story_id?: string | null;
}

/** Propuesta de configuración separada por origen. Nada se aplica automáticamente. */
export interface ConfigProposal {
  explicit: Record<string, unknown>;
  inferred: Record<string, unknown>;
  suggested: Record<string, unknown>;
  requires_approval: boolean;
  notes: string[];
}
