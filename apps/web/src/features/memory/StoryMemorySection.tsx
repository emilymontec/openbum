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
import type { MemoryEntry, MemoryEntryType, MemoryStatus, UpdateMemoryEntryInput } from "@/types/memory";
import { MemoryEntryCard } from "./MemoryEntryCard";
import { MemoryEntryEditForm } from "./MemoryEntryEditForm";
import { MemoryEntryForm } from "./MemoryEntryForm";
import type { MemoryEntryFormValues } from "./MemoryEntryForm";
import {
  useApproveMemoryEntry,
  useCreateStoryMemory,
  useDiscardMemoryEntry,
  useMemoryEntries,
  useRejectMemoryEntry,
  useUpdateMemoryEntry,
} from "./hooks";

export interface StoryMemorySectionProps {
  storyId: string;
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

const ENTRY_TYPE_FILTERS: Array<{ value: "all" | MemoryEntryType; label: string }> = [
  { value: "all", label: "Todos los tipos" },
  { value: "rule", label: "Regla del AU" },
  { value: "character", label: "Personaje" },
  { value: "relationship", label: "Relación" },
  { value: "event", label: "Acontecimiento" },
  { value: "fact", label: "Hecho confirmado" },
  { value: "instruction", label: "Instrucción general" },
  { value: "note", label: "Nota" },
  { value: "other", label: "Otro" },
];

/** Memoria narrativa compartida de la Historia (RF-05.5 / Fase 4): híbrida, con aprobación. */
export function StoryMemorySection({ storyId }: StoryMemorySectionProps) {
  const [statusFilter, setStatusFilter] = useState<"all" | MemoryStatus>("all");
  const [entryTypeFilter, setEntryTypeFilter] = useState<"all" | MemoryEntryType>("all");
  const [search, setSearch] = useState("");
  const [isFormOpen, setIsFormOpen] = useState(false);
  const [editingEntry, setEditingEntry] = useState<MemoryEntry | null>(null);

  const entriesQuery = useMemoryEntries(storyId, {
    scope: "story",
    status: statusFilter === "all" ? undefined : statusFilter,
    entry_type: entryTypeFilter === "all" ? undefined : entryTypeFilter,
    q: search.trim() || undefined,
    limit: 100,
  });
  const createMutation = useCreateStoryMemory(storyId);
  const updateMutation = useUpdateMemoryEntry(storyId);
  const approveMutation = useApproveMemoryEntry(storyId);
  const rejectMutation = useRejectMemoryEntry(storyId);
  const discardMutation = useDiscardMemoryEntry(storyId);
  const confirm = useConfirm();
  const { success, error: notifyError } = useNotifications();

  const entries = entriesQuery.data?.items ?? [];

  async function handleCreate(values: MemoryEntryFormValues) {
    try {
      const response = await createMutation.mutateAsync(values);
      if (response.classification.decision === "propose") {
        success("Guardado como propuesta: quedará pendiente de tu aprobación.");
      } else {
        success("Guardado en la memoria de la Historia.");
      }
      setIsFormOpen(false);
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

  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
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
          <Select
            aria-label="Filtrar por tipo"
            value={entryTypeFilter}
            onChange={(event) => setEntryTypeFilter(event.target.value as "all" | MemoryEntryType)}
            className="max-w-xs"
          >
            {ENTRY_TYPE_FILTERS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </Select>
          <Input
            aria-label="Buscar en la memoria"
            placeholder="Buscar…"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            className="max-w-xs"
          />
        </div>
        <Button onClick={() => setIsFormOpen(true)}>Añadir a la memoria</Button>
      </div>

      {entriesQuery.isPending ? (
        <LoadingState label="Cargando memoria…" />
      ) : entriesQuery.isError ? (
        <ErrorState
          message={describeApiError(entriesQuery.error).message}
          onRetry={() => void entriesQuery.refetch()}
        />
      ) : entries.length === 0 ? (
        <EmptyState
          title="Sin entradas de memoria"
          description="La memoria compartida guarda reglas del AU, hechos confirmados y acontecimientos que la IA debe respetar en todas las conversaciones de esta Historia."
          action={<Button onClick={() => setIsFormOpen(true)}>Añadir a la memoria</Button>}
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
              approving={approveMutation.isPending && approveMutation.variables?.entryId === entry.id}
              rejecting={rejectMutation.isPending && rejectMutation.variables?.entryId === entry.id}
              discarding={discardMutation.isPending && discardMutation.variables === entry.id}
            />
          ))}
        </ul>
      )}

      <Modal open={isFormOpen} onClose={() => setIsFormOpen(false)} title="Añadir a la memoria">
        <MemoryEntryForm
          submitting={createMutation.isPending}
          onSubmit={(values) => void handleCreate(values)}
          onCancel={() => setIsFormOpen(false)}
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
    </section>
  );
}
