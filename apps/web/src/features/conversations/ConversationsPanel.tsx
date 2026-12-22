import { useState } from "react";

import { Badge } from "@/components/Badge";
import { Button } from "@/components/Button";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { Input } from "@/components/Input";
import { LoadingState } from "@/components/LoadingState";
import { Modal } from "@/components/Modal";
import { Pagination } from "@/components/Pagination";
import { Select } from "@/components/Select";
import { useConfirm } from "@/hooks/useConfirm";
import { useNotifications } from "@/hooks/useNotifications";
import { describeApiError } from "@/services/apiClient";
import type { Conversation, ConversationStatus } from "@/types/conversation";
import { cn } from "@/utils/cn";
import { formatDateTime } from "@/utils/format";

import { ConversationChat } from "./ConversationChat";
import { ConversationForm } from "./ConversationForm";
import type { ConversationFormValues } from "./ConversationForm";
import {
  useArchiveConversation,
  useConversations,
  useCreateConversation,
  useDeleteConversation,
  useRestoreConversation,
  useUpdateConversation,
} from "./hooks";

const PAGE_SIZE = 20;

export interface ConversationsPanelProps {
  storyId: string;
}

/**
 * Múltiples conversaciones por Historia con historial persistente (RF-02/03).
 * El listado y el historial viven en el nodo de almacenamiento de la Historia.
 */
export function ConversationsPanel({ storyId }: ConversationsPanelProps) {
  const confirm = useConfirm();
  const { success, error: notifyError } = useNotifications();

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<"all" | ConversationStatus>("all");
  const [offset, setOffset] = useState(0);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [renameTarget, setRenameTarget] = useState<Conversation | null>(null);

  const conversationsQuery = useConversations(storyId, {
    limit: PAGE_SIZE,
    offset,
    q: search.trim() || undefined,
    status: statusFilter === "all" ? undefined : statusFilter,
    sort: "-last_activity_at",
  });

  const createMutation = useCreateConversation(storyId);
  const updateMutation = useUpdateConversation(storyId);
  const archiveMutation = useArchiveConversation(storyId);
  const restoreMutation = useRestoreConversation(storyId);
  const deleteMutation = useDeleteConversation(storyId);

  const conversations = conversationsQuery.data?.items ?? [];
  const total = conversationsQuery.data?.total ?? 0;
  const selected = conversations.find((conversation) => conversation.id === selectedId) ?? null;

  async function handleCreate(values: ConversationFormValues) {
    try {
      const response = await createMutation.mutateAsync({
        title: values.title,
        purpose: values.purpose || null,
      });
      if (response.persistence?.confirmed) {
        success(`Conversación «${response.conversation.title}» creada.`);
        setSelectedId(response.conversation.id);
        setShowCreate(false);
        setOffset(0);
      } else {
        notifyError("El servidor no confirmó la creación de la conversación.");
      }
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  async function handleRename(values: ConversationFormValues) {
    if (!renameTarget) {
      return;
    }
    try {
      await updateMutation.mutateAsync({
        conversationId: renameTarget.id,
        input: { title: values.title, purpose: values.purpose || null },
      });
      success("Conversación actualizada.");
      setRenameTarget(null);
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  async function handleToggleArchive(conversation: Conversation) {
    try {
      if (conversation.status === "active") {
        await archiveMutation.mutateAsync(conversation.id);
        success("Conversación archivada.");
      } else {
        await restoreMutation.mutateAsync(conversation.id);
        success("Conversación restaurada.");
      }
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  async function handleDelete(conversation: Conversation) {
    const confirmed = await confirm({
      title: "Eliminar conversación",
      message: `Se eliminará la conversación «${conversation.title}» y todo su historial de mensajes. Esta acción no se puede deshacer.`,
      confirmLabel: "Eliminar conversación",
      danger: true,
    });
    if (!confirmed) {
      return;
    }
    try {
      await deleteMutation.mutateAsync(conversation.id);
      success("Conversación eliminada.");
      if (selectedId === conversation.id) {
        setSelectedId(null);
      }
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  return (
    <div>
      <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-end">
        <div className="flex-1">
          <label
            htmlFor="conversations-search"
            className="mb-1 block text-sm font-medium text-zinc-700 dark:text-zinc-200"
          >
            Buscar conversación
          </label>
          <Input
            id="conversations-search"
            type="search"
            value={search}
            placeholder="Título de la conversación"
            onChange={(event) => {
              setSearch(event.target.value);
              setOffset(0);
            }}
          />
        </div>
        <div className="sm:w-48">
          <label
            htmlFor="conversations-status"
            className="mb-1 block text-sm font-medium text-zinc-700 dark:text-zinc-200"
          >
            Estado
          </label>
          <Select
            id="conversations-status"
            value={statusFilter}
            onChange={(event) => {
              setStatusFilter(event.target.value as "all" | ConversationStatus);
              setOffset(0);
            }}
          >
            <option value="all">Todas</option>
            <option value="active">Activas</option>
            <option value="archived">Archivadas</option>
          </Select>
        </div>
        <Button onClick={() => setShowCreate(true)}>Nueva conversación</Button>
      </div>

      {conversationsQuery.isPending ? <LoadingState label="Cargando conversaciones…" /> : null}

      {conversationsQuery.isError ? (
        <ErrorState
          message={describeApiError(conversationsQuery.error).message}
          code={describeApiError(conversationsQuery.error).code}
          onRetry={() => void conversationsQuery.refetch()}
        />
      ) : null}

      {conversationsQuery.isSuccess ? (
        conversations.length === 0 ? (
          <EmptyState
            title="No hay conversaciones"
            description="Crea una conversación para empezar a escribir dentro de esta Historia."
            action={<Button onClick={() => setShowCreate(true)}>Nueva conversación</Button>}
          />
        ) : (
          <div className="grid gap-4 lg:grid-cols-[20rem_1fr]">
            <ul className="space-y-2">
              {conversations.map((conversation) => (
                <li key={conversation.id}>
                  <button
                    type="button"
                    onClick={() => setSelectedId(conversation.id)}
                    aria-current={selectedId === conversation.id ? "true" : undefined}
                    className={cn(
                      "w-full rounded-lg border p-3 text-left transition-colors",
                      selectedId === conversation.id
                        ? "border-zinc-400 bg-zinc-50 dark:border-zinc-700 dark:bg-zinc-950/40"
                        : "border-zinc-200 bg-white hover:bg-zinc-50 dark:border-zinc-800 dark:bg-zinc-900 dark:hover:bg-zinc-800/60",
                    )}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="truncate text-sm font-medium text-zinc-800 dark:text-zinc-100">
                        {conversation.title}
                      </span>
                      {conversation.status === "archived" ? (
                        <Badge variant="neutral">Archivada</Badge>
                      ) : null}
                    </div>
                    <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">
                      {conversation.message_count} mensajes ·{" "}
                      {formatDateTime(conversation.last_activity_at)}
                    </p>
                    {conversation.purpose ? (
                      <p className="mt-1 truncate text-xs text-zinc-500 dark:text-zinc-400">
                        {conversation.purpose}
                      </p>
                    ) : null}
                  </button>
                </li>
              ))}
            </ul>

            <div>
              {selected ? (
                <section className="rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900">
                  <header className="mb-4 flex flex-col gap-3 border-b border-zinc-200 pb-3 dark:border-zinc-800 sm:flex-row sm:items-start sm:justify-between">
                    <div className="min-w-0">
                      <h3 className="truncate text-lg font-semibold text-zinc-900 dark:text-zinc-50">
                        {selected.title}
                      </h3>
                      {selected.purpose ? (
                        <p className="mt-1 text-sm text-zinc-500 dark:text-zinc-400">
                          {selected.purpose}
                        </p>
                      ) : null}
                      <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">
                        Creada {formatDateTime(selected.created_at)} · Última actividad{" "}
                        {formatDateTime(selected.last_activity_at)} · {selected.message_count} mensajes
                      </p>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <Button variant="secondary" size="sm" onClick={() => setRenameTarget(selected)}>
                        Editar
                      </Button>
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => void handleToggleArchive(selected)}
                      >
                        {selected.status === "active" ? "Archivar" : "Restaurar"}
                      </Button>
                      <Button variant="ghost" size="sm" onClick={() => void handleDelete(selected)}>
                        Eliminar
                      </Button>
                    </div>
                  </header>

                  <ConversationChat storyId={storyId} conversation={selected} />
                </section>
              ) : (
                <EmptyState
                  title="Selecciona una conversación"
                  description="Elige una conversación del listado para ver y continuar su historial."
                />
              )}
            </div>
          </div>
        )
      ) : null}

      {conversationsQuery.isSuccess ? (
        <Pagination total={total} limit={PAGE_SIZE} offset={offset} onChange={setOffset} />
      ) : null}

      <Modal open={showCreate} onClose={() => setShowCreate(false)} title="Nueva conversación">
        <ConversationForm
          submitting={createMutation.isPending}
          onSubmit={(values) => void handleCreate(values)}
          onCancel={() => setShowCreate(false)}
        />
      </Modal>

      <Modal
        open={renameTarget !== null}
        onClose={() => setRenameTarget(null)}
        title="Editar conversación"
      >
        {renameTarget ? (
          <ConversationForm
            initialValues={{
              title: renameTarget.title,
              purpose: renameTarget.purpose ?? "",
            }}
            submitLabel="Guardar cambios"
            submitting={updateMutation.isPending}
            onSubmit={(values) => void handleRename(values)}
            onCancel={() => setRenameTarget(null)}
          />
        ) : null}
      </Modal>
    </div>
  );
}
