import { useState } from "react";

import { Button } from "@/components/Button";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { Input } from "@/components/Input";
import { LoadingState } from "@/components/LoadingState";
import { Modal } from "@/components/Modal";
import { Select } from "@/components/Select";
import { useConfirm } from "@/hooks/useConfirm";
import { useNotifications } from "@/hooks/useNotifications";
import { describeApiError } from "@/services/apiClient";
import type { MemoryEntry, MemoryStatus, UpdateMemoryEntryInput } from "@/types/memory";
import { ConversationSummaryPanel } from "./ConversationSummaryPanel";
import { MemoryEntryCard } from "./MemoryEntryCard";
import { MemoryEntryEditForm } from "./MemoryEntryEditForm";
import { MemoryEntryForm } from "./MemoryEntryForm";
import type { MemoryEntryFormValues } from "./MemoryEntryForm";
import {
  useApproveMemoryEntry,
  useCreateConversationMemory,
  useDiscardMemoryEntry,
  useMemoryEntries,
  usePromoteMemoryEntry,
  useRejectMemoryEntry,
  useUpdateMemoryEntry,
} from "./hooks";

export interface ConversationMemoryPanelProps {
  storyId: string;
  conversationId: string;
}

const STATUS_FILTERS: Array<{ value: "all" | MemoryStatus; label: string }> = [
  { value: "all", label: "Todos los estados" },
  { value: "pending_approval", label: "Pendientes de aprobación" },
  { value: "canon_confirmed", label: "Canon confirmado" },
  { value: "stable", label: "Estable" },
  { value: "temporary", label: "Temporal" },
  { value: "contextual", label: "Contextual" },
  { value: "hypothesis", label: "Hipótesis" },
  { value: "discarded", label: "Descartado" },
];

/** Vista específica de memoria de esta conversación (RF-04.6): separada de la de Historia. */
export function ConversationMemoryPanel({ storyId, conversationId }: ConversationMemoryPanelProps) {
  const [expanded, setExpanded] = useState(false);
  const [statusFilter, setStatusFilter] = useState<"all" | MemoryStatus>("all");
  const [search, setSearch] = useState("");
  const [isCreateOpen, setIsCreateOpen] = useState(false);
  const [editingEntry, setEditingEntry] = useState<MemoryEntry | null>(null);

  const entriesQuery = useMemoryEntries(expanded ? storyId : undefined, {
    scope: "conversation",
    conversation_id: conversationId,
    status: statusFilter === "all" ? undefined : statusFilter,
    q: search.trim() || undefined,
    limit: 100,
  });
  const createMutation = useCreateConversationMemory(storyId, conversationId);
  const updateMutation = useUpdateMemoryEntry(storyId);
  const approveMutation = useApproveMemoryEntry(storyId);
  const rejectMutation = useRejectMemoryEntry(storyId);
  const discardMutation = useDiscardMemoryEntry(storyId);
  const promoteMutation = usePromoteMemoryEntry(storyId);
  const confirm = useConfirm();
  const { success, error: notifyError } = useNotifications();

  const entries = entriesQuery.data?.items ?? [];

  async function handleCreate(values: MemoryEntryFormValues) {
    try {
      const response = await createMutation.mutateAsync(values);
      if (response.classification.decision === "propose") {
        success("Guardado como propuesta: quedará pendiente de tu aprobación.");
      } else {
        success("Guardado en la memoria de esta conversación.");
      }
      setIsCreateOpen(false);
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  async function handleUpdate(values: UpdateMemoryEntryInput) {
    if (!editingEntry) return;
    try {
      await updateMutation.mutateAsync({ entryId: editingEntry.id, input: values });
      success("Entrada actualizada.");
      setEditingEntry(null);
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  async function handleApprove(entry: MemoryEntry) {
    try {
      await approveMutation.mutateAsync({ entryId: entry.id });
      success("Entrada aprobada.");
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  async function handleReject(entry: MemoryEntry) {
    try {
      await rejectMutation.mutateAsync({ entryId: entry.id });
      success("Entrada rechazada.");
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  async function handleDiscard(entry: MemoryEntry) {
    const confirmed = await confirm({
      title: "Descartar entrada de memoria",
      message:
        "La entrada se marcará como descartada; no se elimina y podrás consultarla en el historial.",
      confirmLabel: "Descartar",
    });
    if (!confirmed) return;
    try {
      await discardMutation.mutateAsync(entry.id);
      success("Entrada descartada.");
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  async function handlePromote(entry: MemoryEntry) {
    try {
      await promoteMutation.mutateAsync({ entryId: entry.id });
      success("Propuesta enviada a la memoria compartida de la Historia, pendiente de aprobación.");
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  return (
    <div className="mb-3 rounded-lg border border-zinc-200 dark:border-zinc-800">
      <button
        type="button"
        onClick={() => setExpanded((value) => !value)}
        className="flex w-full items-center justify-between px-4 py-2 text-left text-sm font-medium text-zinc-700 dark:text-zinc-300"
      >
        <span>Memoria y resumen de esta conversación</span>
        <span aria-hidden="true">{expanded ? "▾" : "▸"}</span>
      </button>

      {expanded ? (
        <div className="space-y-4 border-t border-zinc-200 p-4 dark:border-zinc-800">
          <ConversationSummaryPanel storyId={storyId} conversationId={conversationId} />

          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap gap-2">
              <Select
                aria-label="Filtrar por estado"
                value={statusFilter}
                onChange={(event) => setStatusFilter(event.target.value as "all" | MemoryStatus)}
                className="max-w-xs"
              >
                {STATUS_FILTERS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </Select>
              <Input
                aria-label="Buscar en la memoria de esta conversación"
                placeholder="Buscar…"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                className="max-w-xs"
              />
            </div>
            <Button size="sm" onClick={() => setIsCreateOpen(true)}>
              Añadir
            </Button>
          </div>

          {entriesQuery.isPending ? (
            <LoadingState label="Cargando memoria de la conversación…" />
          ) : entriesQuery.isError ? (
            <ErrorState
              message={describeApiError(entriesQuery.error).message}
              onRetry={() => void entriesQuery.refetch()}
            />
          ) : entries.length === 0 ? (
            <EmptyState
              title="Sin notas de esta conversación"
              description="Las decisiones y notas temporales de esta conversación viven aquí, separadas de la memoria compartida de la Historia."
            />
          ) : (
            <ul className="space-y-2">
              {entries.map((entry) => (
                <MemoryEntryCard
                  key={entry.id}
                  storyId={storyId}
                  entry={entry}
                  onApprove={(value) => void handleApprove(value)}
                  onReject={(value) => void handleReject(value)}
                  onDiscard={(value) => void handleDiscard(value)}
                  onEdit={setEditingEntry}
                  onPromote={(value) => void handlePromote(value)}
                  approving={approveMutation.isPending && approveMutation.variables?.entryId === entry.id}
                  rejecting={rejectMutation.isPending && rejectMutation.variables?.entryId === entry.id}
                  discarding={discardMutation.isPending && discardMutation.variables === entry.id}
                  promoting={
                    promoteMutation.isPending && promoteMutation.variables?.entryId === entry.id
                  }
                />
              ))}
            </ul>
          )}
        </div>
      ) : null}

      <Modal
        open={isCreateOpen}
        onClose={() => setIsCreateOpen(false)}
        title="Añadir a la memoria de esta conversación"
      >
        <MemoryEntryForm
          submitting={createMutation.isPending}
          onSubmit={(values) => void handleCreate(values)}
          onCancel={() => setIsCreateOpen(false)}
        />
      </Modal>

      <Modal
        open={editingEntry !== null}
        onClose={() => setEditingEntry(null)}
        title="Editar entrada de memoria"
      >
        {editingEntry ? (
          <MemoryEntryEditForm
            entry={editingEntry}
            submitting={updateMutation.isPending}
            onSubmit={(values) => void handleUpdate(values)}
            onCancel={() => setEditingEntry(null)}
          />
        ) : null}
      </Modal>
    </div>
  );
}
