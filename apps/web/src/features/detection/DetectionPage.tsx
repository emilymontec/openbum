import { useState } from "react";
import { Link } from "react-router-dom";

import { Badge } from "@/components/Badge";
import type { BadgeVariant } from "@/components/Badge";
import { Button } from "@/components/Button";
import { PageHeader } from "@/components/PageHeader";
import { Select } from "@/components/Select";
import { Textarea } from "@/components/Textarea";
import { useNotifications } from "@/hooks/useNotifications";
import { describeApiError } from "@/services/apiClient";
import type { DetectionAction, DetectionConfidence, DetectionResult } from "@/types/detection";
import type { ConfigProposal } from "@/types/detection";

import { useActiveStory, useSetActiveStory, useStories } from "@/features/stories/hooks";

import { useAnalyzeDetection, useConfigProposal } from "./hooks";

const ACTION_LABELS: Record<DetectionAction, string> = {
  assign: "Asignar a una Historia existente",
  ask: "Preguntar antes de decidir",
  create_new: "Proponer crear una Historia nueva",
};

const CONFIDENCE_LABELS: Record<DetectionConfidence, string> = {
  high: "Alta",
  medium: "Media",
  low: "Baja",
};

const CONFIDENCE_VARIANTS: Record<DetectionConfidence, BadgeVariant> = {
  high: "success",
  medium: "warning",
  low: "neutral",
};

function formatValue(value: unknown): string {
  if (value === null || value === undefined) {
    return "—";
  }
  if (typeof value === "string") {
    return value;
  }
  if (typeof value === "number" || typeof value === "boolean") {
    return String(value);
  }
  return JSON.stringify(value);
}

function DictList({ data, emptyLabel }: { data: Record<string, unknown>; emptyLabel: string }) {
  const entries = Object.entries(data);
  if (entries.length === 0) {
    return <p className="text-sm text-zinc-500 dark:text-zinc-400">{emptyLabel}</p>;
  }
  return (
    <dl className="space-y-1">
      {entries.map(([key, value]) => (
        <div key={key} className="flex flex-wrap gap-x-2 text-sm">
          <dt className="font-medium text-zinc-700 dark:text-zinc-200">{key}:</dt>
          <dd className="text-zinc-600 dark:text-zinc-300">{formatValue(value)}</dd>
        </div>
      ))}
    </dl>
  );
}

function TagList({ label, values }: { label: string; values: string[] }) {
  return (
    <div className="space-y-1">
      <p className="text-xs uppercase tracking-wide text-zinc-500 dark:text-zinc-400">{label}</p>
      {values.length === 0 ? (
        <p className="text-sm text-zinc-500 dark:text-zinc-400">Ninguno detectado.</p>
      ) : (
        <div className="flex flex-wrap gap-2">
          {values.map((value) => (
            <Badge key={value} variant="info">
              {value}
            </Badge>
          ))}
        </div>
      )}
    </div>
  );
}

/**
 * Detección híbrida de Historias y configuración inicial sugerida (RF-02.3/02.4).
 *
 * En la Fase 2 el análisis es heurístico y local (el AI Gateway llega en la
 * Fase 3). Nunca se presenta una inferencia como hecho: cada indicio se etiqueta
 * como explícito o inferido y toda decisión queda en manos del usuario.
 */
export function DetectionPage() {
  const { success, error: notifyError } = useNotifications();
  const analyzeMutation = useAnalyzeDetection();
  const proposalMutation = useConfigProposal();
  const storiesQuery = useStories({ limit: 100 });
  const activeStoryQuery = useActiveStory();
  const setActiveMutation = useSetActiveStory();

  const [text, setText] = useState("");
  const [result, setResult] = useState<DetectionResult | null>(null);
  const [proposal, setProposal] = useState<ConfigProposal | null>(null);
  const [manualStoryId, setManualStoryId] = useState("");

  const stories = storiesQuery.data?.items ?? [];
  const activeStoryId = activeStoryQuery.data?.active_story_id ?? null;

  async function handleAnalyze() {
    const trimmed = text.trim();
    if (trimmed === "") {
      notifyError("Escribe una solicitud antes de analizar.");
      return;
    }
    try {
      const data = await analyzeMutation.mutateAsync({
        text: trimmed,
        active_story_id: activeStoryId,
      });
      setResult(data);
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  async function handleProposal() {
    const trimmed = text.trim();
    if (trimmed === "") {
      notifyError("Escribe una solicitud antes de pedir una propuesta.");
      return;
    }
    try {
      const data = await proposalMutation.mutateAsync({
        text: trimmed,
        story_id: activeStoryId,
      });
      setProposal(data);
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  async function handleSetManualActive() {
    if (manualStoryId === "") {
      return;
    }
    try {
      await setActiveMutation.mutateAsync({ story_id: manualStoryId });
      const story = stories.find((item) => item.id === manualStoryId);
      success(`Historia activa: «${story?.title ?? manualStoryId}».`);
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  return (
    <div>
      <PageHeader
        title="Detección de Historias"
        description="Analiza una solicitud, compárala con tus Historias y propón una asignación. El análisis es heurístico y local: nunca se aplica nada automáticamente ni se presentan inferencias como hechos."
      />

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="space-y-4 rounded-lg border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900">
          <h2 className="text-lg font-semibold text-zinc-900 dark:text-zinc-50">Solicitud</h2>
          <Textarea
            value={text}
            rows={6}
            aria-label="Solicitud a analizar"
            placeholder="Describe lo que quieres escribir: fandom, personajes, si es un AU…"
            onChange={(event) => setText(event.target.value)}
          />
          <div className="flex flex-wrap gap-2">
            <Button loading={analyzeMutation.isPending} onClick={() => void handleAnalyze()}>
              Analizar
            </Button>
            <Button
              variant="secondary"
              loading={proposalMutation.isPending}
              onClick={() => void handleProposal()}
            >
              Proponer configuración
            </Button>
          </div>
          <p className="text-xs text-zinc-500 dark:text-zinc-400">
            Historia activa:{" "}
            {activeStoryId
              ? stories.find((item) => item.id === activeStoryId)?.title ?? activeStoryId
              : "ninguna definida"}
            .
          </p>
        </section>

        <section className="space-y-4 rounded-lg border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900">
          <h2 className="text-lg font-semibold text-zinc-900 dark:text-zinc-50">
            Corrección manual
          </h2>
          <p className="text-sm text-zinc-500 dark:text-zinc-400">
            La asignación siempre puede corregirse a mano. Define la Historia activa para que la
            detección la tenga en cuenta.
          </p>
          <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
            <label className="flex-1 text-sm font-medium text-zinc-700 dark:text-zinc-200">
              Historia
              <span className="mt-1 block">
                <Select
                  value={manualStoryId}
                  aria-label="Historia para asignar como activa"
                  onChange={(event) => setManualStoryId(event.target.value)}
                >
                  <option value="">Selecciona una Historia</option>
                  {stories.map((story) => (
                    <option key={story.id} value={story.id}>
                      {story.title}
                    </option>
                  ))}
                </Select>
              </span>
            </label>
            <Button
              variant="secondary"
              disabled={manualStoryId === ""}
              loading={setActiveMutation.isPending}
              onClick={() => void handleSetManualActive()}
            >
              Definir como activa
            </Button>
          </div>
          <p className="text-sm text-zinc-500 dark:text-zinc-400">
            ¿Nada encaja?{" "}
            <Link to="/stories" className="font-medium text-zinc-700 hover:underline dark:text-zinc-400">
              Crea una Historia nueva
            </Link>{" "}
            y vuelve a analizar.
          </p>
        </section>
      </div>

      {result ? (
        <section className="mt-6 space-y-4 rounded-lg border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900">
          <div className="flex flex-wrap items-center gap-3">
            <h2 className="text-lg font-semibold text-zinc-900 dark:text-zinc-50">Resultado</h2>
            <Badge variant="info">{ACTION_LABELS[result.recommended_action]}</Badge>
            <Badge variant={CONFIDENCE_VARIANTS[result.confidence]}>
              Confianza: {CONFIDENCE_LABELS[result.confidence]}
            </Badge>
          </div>

          <div className="space-y-2">
            <h3 className="text-sm font-semibold text-zinc-800 dark:text-zinc-100">
              Historias candidatas
            </h3>
            {result.candidates.length === 0 ? (
              <p className="text-sm text-zinc-500 dark:text-zinc-400">
                No hay Historias que coincidan.
              </p>
            ) : (
              <ul className="space-y-2">
                {result.candidates.map((candidate) => (
                  <li
                    key={candidate.story_id}
                    className="rounded-md border border-zinc-200 p-3 dark:border-zinc-800"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-medium text-zinc-800 dark:text-zinc-100">
                        {candidate.title}
                      </span>
                      <div className="flex items-center gap-2">
                        <Badge variant={candidate.basis === "explicit" ? "success" : "warning"}>
                          {candidate.basis === "explicit" ? "Explícito" : "Inferido"}
                        </Badge>
                        <span className="text-xs text-zinc-500 dark:text-zinc-400">
                          Coincidencia: {candidate.score.toFixed(2)}
                        </span>
                      </div>
                    </div>
                    {candidate.matched_indicators.length > 0 ? (
                      <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">
                        Indicios: {candidate.matched_indicators.join(", ")}
                      </p>
                    ) : null}
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <TagList label="Marcadores AU" values={result.indicators.au_markers} />
            <TagList label="Fandoms" values={result.indicators.fandom_mentions} />
            <TagList label="Personajes" values={result.indicators.character_mentions} />
          </div>

          {result.reasons.length > 0 ? (
            <div>
              <h3 className="text-sm font-semibold text-zinc-800 dark:text-zinc-100">
                Por qué se propone
              </h3>
              <ul className="mt-1 list-inside list-disc space-y-1 text-sm text-zinc-600 dark:text-zinc-300">
                {result.reasons.map((reason) => (
                  <li key={reason}>{reason}</li>
                ))}
              </ul>
            </div>
          ) : null}

          {result.notes.length > 0 ? (
            <div className="rounded-md bg-zinc-50 p-3 text-sm text-zinc-600 dark:bg-zinc-800/50 dark:text-zinc-300">
              {result.notes.map((note) => (
                <p key={note}>{note}</p>
              ))}
            </div>
          ) : null}
        </section>
      ) : null}

      {proposal ? (
        <section className="mt-6 space-y-4 rounded-lg border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900">
          <div className="flex flex-wrap items-center gap-3">
            <h2 className="text-lg font-semibold text-zinc-900 dark:text-zinc-50">
              Propuesta de configuración
            </h2>
            <Badge variant="warning">Requiere aprobación</Badge>
          </div>
          <p className="text-sm text-zinc-500 dark:text-zinc-400">
            Separada por origen. Nada se aplica automáticamente: revísala y ajústala antes de
            guardarla en los ajustes de la Historia.
          </p>

          <div className="grid gap-4 lg:grid-cols-3">
            <div className="space-y-2">
              <h3 className="text-sm font-semibold text-zinc-800 dark:text-zinc-100">
                Explícito
              </h3>
              <DictList data={proposal.explicit} emptyLabel="Sin datos explícitos." />
            </div>
            <div className="space-y-2">
              <h3 className="text-sm font-semibold text-zinc-800 dark:text-zinc-100">Inferido</h3>
              <DictList data={proposal.inferred} emptyLabel="Sin inferencias." />
            </div>
            <div className="space-y-2">
              <h3 className="text-sm font-semibold text-zinc-800 dark:text-zinc-100">Sugerido</h3>
              <DictList data={proposal.suggested} emptyLabel="Sin sugerencias." />
            </div>
          </div>

          {proposal.notes.length > 0 ? (
            <div className="rounded-md bg-zinc-50 p-3 text-sm text-zinc-600 dark:bg-zinc-800/50 dark:text-zinc-300">
              {proposal.notes.map((note) => (
                <p key={note}>{note}</p>
              ))}
            </div>
          ) : null}
        </section>
      ) : null}
    </div>
  );
}
