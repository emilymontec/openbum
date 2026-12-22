import { useState } from "react";

import { Button } from "@/components/Button";
import { ErrorState } from "@/components/ErrorState";
import { LoadingState } from "@/components/LoadingState";
import { Textarea } from "@/components/Textarea";
import { useNotifications } from "@/hooks/useNotifications";
import { describeApiError } from "@/services/apiClient";
import { formatDateTime } from "@/utils/format";
import {
  useConversationSummary,
  useRegenerateConversationSummary,
  useUpdateConversationSummary,
} from "./hooks";

export interface ConversationSummaryPanelProps {
  storyId: string;
  conversationId: string;
}

/** Resumen de la conversación: inspección, regeneración y corrección manual (Fase 4.4). */
export function ConversationSummaryPanel({ storyId, conversationId }: ConversationSummaryPanelProps) {
  const summaryQuery = useConversationSummary(storyId, conversationId);
  const regenerateMutation = useRegenerateConversationSummary(storyId, conversationId);
  const updateMutation = useUpdateConversationSummary(storyId, conversationId);
  const { success, error: notifyError } = useNotifications();

  const [isEditing, setIsEditing] = useState(false);
  const [draft, setDraft] = useState("");

  function startEditing() {
    setDraft(summaryQuery.data?.summary ?? "");
    setIsEditing(true);
  }

  async function handleRegenerate() {
    try {
      await regenerateMutation.mutateAsync();
      success("Resumen regenerado.");
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  async function handleSave() {
    const trimmed = draft.trim();
    if (trimmed === "") {
      notifyError("El resumen no puede quedar vacío.");
      return;
    }
    try {
      await updateMutation.mutateAsync({ summary: trimmed });
      success("Resumen corregido.");
      setIsEditing(false);
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  if (summaryQuery.isPending) {
    return <LoadingState label="Cargando resumen…" />;
  }
  if (summaryQuery.isError) {
    return (
      <ErrorState
        message={describeApiError(summaryQuery.error).message}
        onRetry={() => void summaryQuery.refetch()}
      />
    );
  }

  const summary = summaryQuery.data;

  return (
    <div className="space-y-2 rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h4 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">
          Resumen de la conversación
        </h4>
        <div className="flex gap-2">
          {!isEditing ? (
            <>
              <Button variant="ghost" size="sm" onClick={startEditing}>
                Corregir manualmente
              </Button>
              <Button
                variant="secondary"
                size="sm"
                loading={regenerateMutation.isPending}
                onClick={() => void handleRegenerate()}
              >
                Regenerar
              </Button>
            </>
          ) : null}
        </div>
      </div>

      {isEditing ? (
        <div className="space-y-2">
          <Textarea
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            rows={5}
            autoFocus
          />
          <div className="flex justify-end gap-2">
            <Button variant="secondary" size="sm" onClick={() => setIsEditing(false)}>
              Cancelar
            </Button>
            <Button size="sm" loading={updateMutation.isPending} onClick={() => void handleSave()}>
              Guardar corrección
            </Button>
          </div>
        </div>
      ) : summary?.summary ? (
        <p className="whitespace-pre-wrap text-sm text-zinc-700 dark:text-zinc-300">
          {summary.summary}
        </p>
      ) : (
        <p className="text-sm text-zinc-500 dark:text-zinc-400">
          Todavía no hay resumen generado para esta conversación.
        </p>
      )}

      {summary ? (
        <p className="text-xs text-zinc-500 dark:text-zinc-400">
          Versión {summary.summary_version} · cubre hasta el mensaje n.º{" "}
          {summary.summarized_through_sequence} · actualizado {formatDateTime(summary.summary_updated_at)}
        </p>
      ) : null}
    </div>
  );
}
