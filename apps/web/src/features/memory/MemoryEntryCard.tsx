import { useState } from "react";

import { Badge } from "@/components/Badge";
import type { BadgeVariant } from "@/components/Badge";
import { Button } from "@/components/Button";
import { useMemoryEntry } from "./hooks";
import type { MemoryEntry, MemoryStatus } from "@/types/memory";
import { formatDateTime } from "@/utils/format";

const MEMORY_STATUS_LABEL: Record<MemoryStatus, { label: string; variant: BadgeVariant }> = {
  canon_confirmed: { label: "Canon confirmado", variant: "success" },
  stable: { label: "Estable", variant: "success" },
  temporary: { label: "Temporal", variant: "info" },
  contextual: { label: "Contextual", variant: "info" },
  hypothesis: { label: "Hipótesis", variant: "warning" },
  pending_approval: { label: "Pendiente de aprobación", variant: "warning" },
  discarded: { label: "Descartado", variant: "neutral" },
};

/** Enlace navegable a otro recuerdo relacionado: lo busca solo al expandirlo. */
function RelatedEntryLink({ storyId, entryId }: { storyId: string; entryId: string }) {
  const [expanded, setExpanded] = useState(false);
  const relatedQuery = useMemoryEntry(storyId, entryId, expanded);

  return (
    <div className="text-xs">
      <button
        type="button"
        onClick={() => setExpanded((value) => !value)}
        className="rounded border border-zinc-300 px-1.5 py-0.5 text-zinc-600 underline-offset-2 hover:underline dark:border-zinc-700 dark:text-zinc-300"
      >
        {expanded ? "Ocultar" : "Ver"} recuerdo relacionado
      </button>
      {expanded ? (
        <p className="mt-1 rounded bg-zinc-50 p-2 text-zinc-700 dark:bg-zinc-950 dark:text-zinc-300">
          {relatedQuery.isPending
            ? "Cargando…"
            : relatedQuery.isError
              ? "No se pudo cargar (puede haber sido descartado)."
              : relatedQuery.data?.content}
        </p>
      ) : null}
    </div>
  );
}

export interface MemoryEntryCardProps {
  storyId: string;
  entry: MemoryEntry;
  onApprove: (entry: MemoryEntry) => void;
  onReject: (entry: MemoryEntry) => void;
  onDiscard: (entry: MemoryEntry) => void;
  onEdit: (entry: MemoryEntry) => void;
  onPromote?: (entry: MemoryEntry) => void;
  approving: boolean;
  rejecting: boolean;
  discarding: boolean;
  promoting?: boolean;
}

/** Tarjeta de un recuerdo: usada tanto en memoria de Historia como de conversación. */
export function MemoryEntryCard({
  storyId,
  entry,
  onApprove,
  onReject,
  onDiscard,
  onEdit,
  onPromote,
  approving,
  rejecting,
  discarding,
  promoting = false,
}: MemoryEntryCardProps) {
  const [showHistory, setShowHistory] = useState(false);
  const statusInfo = MEMORY_STATUS_LABEL[entry.status];
  const isPending = entry.status === "pending_approval";
  const isDiscarded = entry.status === "discarded";

  return (
    <li className="space-y-2 rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900">
      <div className="flex items-start justify-between gap-2">
        <div className="flex flex-wrap gap-1.5">
          <Badge variant={statusInfo.variant}>{statusInfo.label}</Badge>
          <Badge variant="neutral">{entry.entry_type}</Badge>
          {entry.scope === "conversation" ? <Badge variant="neutral">Conversación</Badge> : null}
          {entry.author === "ai" ? <Badge variant="info">Propuesto por la IA</Badge> : null}
        </div>
      </div>
      <p className="whitespace-pre-wrap text-sm text-zinc-800 dark:text-zinc-200">{entry.content}</p>
      {entry.classification_notes.length > 0 ? (
        <ul className="list-inside list-disc text-xs text-zinc-500 dark:text-zinc-400">
          {entry.classification_notes.map((note, index) => (
            <li key={index}>{note}</li>
          ))}
        </ul>
      ) : null}

      {entry.source ? (
        <p className="text-xs text-zinc-500 dark:text-zinc-400">Origen: {entry.source}</p>
      ) : null}

      {entry.related_entry_ids.length > 0 ? (
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs text-zinc-500 dark:text-zinc-400">Relacionados:</span>
          {entry.related_entry_ids.map((relatedId) => (
            <RelatedEntryLink key={relatedId} storyId={storyId} entryId={relatedId} />
          ))}
        </div>
      ) : null}

      {entry.history.length > 0 ? (
        <div className="text-xs">
          <button
            type="button"
            onClick={() => setShowHistory((value) => !value)}
            className="text-zinc-600 underline-offset-2 hover:underline dark:text-zinc-300"
          >
            {showHistory ? "Ocultar" : "Ver"} historial de cambios ({entry.history.length})
          </button>
          {showHistory ? (
            <ol className="mt-1 space-y-1 border-l border-zinc-200 pl-3 dark:border-zinc-800">
              {entry.history.map((record, index) => (
                <li key={index} className="text-zinc-600 dark:text-zinc-400">
                  <span className="font-medium">{formatDateTime(record.at)}</span>
                  {" — "}
                  {record.change} ({record.by}). Antes:{" "}
                  <span className="italic">
                    “{record.previous_content}” [{MEMORY_STATUS_LABEL[record.previous_status]?.label ?? record.previous_status}]
                  </span>
                </li>
              ))}
            </ol>
          ) : null}
        </div>
      ) : null}

      <div className="flex flex-wrap justify-end gap-2 pt-1">
        {isPending ? (
          <>
            <Button variant="ghost" size="sm" loading={rejecting} onClick={() => onReject(entry)}>
              Rechazar
            </Button>
            <Button size="sm" loading={approving} onClick={() => onApprove(entry)}>
              Aprobar
            </Button>
          </>
        ) : (
          <>
            {onPromote && entry.scope === "conversation" ? (
              <Button
                variant="ghost"
                size="sm"
                loading={promoting}
                onClick={() => onPromote(entry)}
              >
                Promover a Historia
              </Button>
            ) : null}
            <Button variant="ghost" size="sm" onClick={() => onEdit(entry)}>
              Editar
            </Button>
            {!isDiscarded ? (
              <Button
                variant="ghost"
                size="sm"
                loading={discarding}
                onClick={() => onDiscard(entry)}
              >
                Descartar
              </Button>
            ) : null}
          </>
        )}
      </div>
    </li>
  );
}
