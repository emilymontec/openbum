import { useRef, useState } from "react";
import type { ReactNode } from "react";

import { Badge } from "@/components/Badge";
import { Button } from "@/components/Button";
import { Checkbox } from "@/components/Checkbox";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { Input } from "@/components/Input";
import { LoadingState } from "@/components/LoadingState";
import { Table } from "@/components/Table";
import { useConfirm } from "@/hooks/useConfirm";
import { useNotifications } from "@/hooks/useNotifications";
import { describeApiError } from "@/services/apiClient";
import type {
  Attachment,
  AttachmentSearchHit,
  AttachmentStatus,
} from "@/types/attachments";
import { formatBytes, formatDateTime } from "@/utils/format";

import {
  downloadFandomAttachmentToDisk,
  downloadStoryAttachmentToDisk,
  useAttachmentsAiConsent,
  useDeleteFandomAttachment,
  useDeleteStoryAttachment,
  useFandomAttachments,
  useReplaceFandomAttachment,
  useReplaceStoryAttachment,
  useSearchFandomAttachments,
  useSearchStoryAttachments,
  useStoryAttachments,
  useUpdateAttachmentsAiConsent,
  useUploadFandomAttachment,
  useUploadStoryAttachment,
} from "./hooks";

export interface AttachmentsPanelProps {
  /** Exactamente uno de los dos: una Historia o un fandom. */
  scope: { storyId: string; conversationId?: string | null } | { fandomId: string };
}

/**
 * Despacha a una de las dos variantes de alcance. Nunca alterna entre ellas
 * dentro de la misma instancia (el `scope` lo decide la página contenedora
 * al montar, no cambia en caliente), así que cada rama mantiene su propio
 * orden fijo de hooks, como exige React.
 */
export function AttachmentsPanel({ scope }: AttachmentsPanelProps) {
  if ("storyId" in scope) {
    return <StoryAttachmentsPanel storyId={scope.storyId} conversationId={scope.conversationId} />;
  }
  return <FandomAttachmentsPanel fandomId={scope.fandomId} />;
}

function statusBadge(status: AttachmentStatus) {
  if (status === "processed") return <Badge variant="success">Procesado</Badge>;
  if (status === "processing") return <Badge variant="info">Procesando…</Badge>;
  if (status === "failed") return <Badge variant="danger">Falló la extracción</Badge>;
  return <Badge variant="neutral">Subido</Badge>;
}

interface AttachmentsPanelBodyProps {
  listQuery: {
    isLoading: boolean;
    isError: boolean;
    error: unknown;
    data: { items: Attachment[] } | undefined;
    refetch: () => void;
  };
  searchQuery: {
    isLoading: boolean;
    isError: boolean;
    error: unknown;
    data: AttachmentSearchHit[] | undefined;
  };
  query: string;
  onQueryChange: (value: string) => void;
  onUpload: (file: File) => Promise<void>;
  uploading: boolean;
  onReplace: (attachment: Attachment, file: File) => Promise<void>;
  onDownload: (attachment: Attachment) => Promise<void>;
  onDelete: (attachment: Attachment) => Promise<void>;
  aiConsentSlot?: ReactNode;
}

function AttachmentsPanelBody({
  listQuery,
  searchQuery,
  query,
  onQueryChange,
  onUpload,
  uploading,
  onReplace,
  onDownload,
  onDelete,
  aiConsentSlot,
}: AttachmentsPanelBodyProps) {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const replaceInputRef = useRef<HTMLInputElement>(null);
  const [replacingId, setReplacingId] = useState<string | null>(null);

  if (listQuery.isLoading) {
    return <LoadingState label="Cargando adjuntos…" />;
  }
  if (listQuery.isError) {
    const { message, code } = describeApiError(listQuery.error);
    return <ErrorState message={message} code={code} onRetry={listQuery.refetch} />;
  }

  const attachments = listQuery.data?.items ?? [];
  const trimmedQuery = query.trim();
  const showingSearch = trimmedQuery.length > 0;
  const searchHits = searchQuery.data ?? [];

  return (
    <div className="flex flex-col gap-6">
      {aiConsentSlot}

      <div className="flex flex-wrap items-center gap-3">
        <Button onClick={() => fileInputRef.current?.click()} disabled={uploading}>
          {uploading ? "Subiendo…" : "Subir adjunto"}
        </Button>
        <input
          ref={fileInputRef}
          type="file"
          className="hidden"
          onChange={(event) => {
            const file = event.target.files?.[0];
            if (file) void onUpload(file);
            event.target.value = "";
          }}
        />
        <Input
          type="search"
          placeholder="Buscar en el texto extraído de los adjuntos…"
          value={query}
          onChange={(event) => onQueryChange(event.target.value)}
          className="min-w-64 flex-1"
        />
      </div>

      {showingSearch ? (
        searchQuery.isLoading ? (
          <LoadingState label="Buscando…" />
        ) : searchQuery.isError ? (
          <ErrorState
            message={describeApiError(searchQuery.error).message}
            code={describeApiError(searchQuery.error).code}
          />
        ) : searchHits.length === 0 ? (
          <EmptyState
            title="Sin resultados"
            description="Ningún fragmento procesado coincide con la búsqueda."
          />
        ) : (
          <ul className="flex flex-col gap-3">
            {searchHits.map((hit) => (
              <li
                key={hit.chunk.id}
                className="rounded-lg border border-zinc-200 p-3 text-sm dark:border-zinc-800"
              >
                <div className="mb-1 flex items-center gap-2 font-medium text-zinc-800 dark:text-zinc-200">
                  {hit.attachment.filename}
                  {hit.chunk.page_number !== null ? (
                    <Badge variant="neutral">pág. {hit.chunk.page_number}</Badge>
                  ) : null}
                </div>
                <p className="text-zinc-600 dark:text-zinc-400">{hit.chunk.content}</p>
              </li>
            ))}
          </ul>
        )
      ) : attachments.length === 0 ? (
        <EmptyState
          title="Sin adjuntos todavía"
          description="Sube documentos (TXT, Markdown, PDF, DOCX, RTF, EPUB) para tenerlos como referencia."
        />
      ) : (
        <Table<Attachment>
          columns={[
            {
              key: "filename",
              header: "Nombre",
              render: (row) => (
                <div className="flex flex-col">
                  <span className="font-medium text-zinc-800 dark:text-zinc-200">
                    {row.filename}
                  </span>
                  {row.extension_mismatch ? (
                    <span className="text-xs text-amber-600 dark:text-amber-400">
                      La extensión no coincide con el contenido detectado ({row.format}).
                    </span>
                  ) : null}
                  {row.status === "failed" && row.error_message ? (
                    <span className="text-xs text-red-600 dark:text-red-400">
                      {row.error_message}
                    </span>
                  ) : null}
                </div>
              ),
            },
            { key: "status", header: "Estado", render: (row) => statusBadge(row.status) },
            { key: "size", header: "Tamaño", render: (row) => formatBytes(row.size_bytes) },
            { key: "version", header: "Versión", render: (row) => `v${row.version}` },
            {
              key: "updated_at",
              header: "Actualizado",
              render: (row) => formatDateTime(row.updated_at),
            },
            {
              key: "actions",
              header: "Acciones",
              render: (row) => (
                <div className="flex flex-wrap gap-2">
                  <Button variant="ghost" onClick={() => void onDownload(row)}>
                    Descargar
                  </Button>
                  <Button
                    variant="ghost"
                    onClick={() => {
                      setReplacingId(row.id);
                      replaceInputRef.current?.click();
                    }}
                  >
                    Reemplazar
                  </Button>
                  <Button variant="danger" onClick={() => void onDelete(row)}>
                    Eliminar
                  </Button>
                </div>
              ),
            },
          ]}
          rows={attachments}
          getRowKey={(row) => row.id}
        />
      )}
      <input
        ref={replaceInputRef}
        type="file"
        className="hidden"
        onChange={(event) => {
          const file = event.target.files?.[0];
          const attachment = attachments.find((item) => item.id === replacingId);
          if (attachment && file) {
            void onReplace(attachment, file);
          }
          event.target.value = "";
          setReplacingId(null);
        }}
      />
    </div>
  );
}

function StoryAttachmentsPanel({
  storyId,
  conversationId,
}: {
  storyId: string;
  conversationId?: string | null;
}) {
  const { success, error: notifyError } = useNotifications();
  const confirm = useConfirm();
  const [query, setQuery] = useState("");

  const listQuery = useStoryAttachments(storyId, conversationId);
  const searchQuery = useSearchStoryAttachments(storyId, query.trim(), conversationId);
  const uploadMutation = useUploadStoryAttachment(storyId, conversationId);
  const replaceMutation = useReplaceStoryAttachment(storyId);
  const deleteMutation = useDeleteStoryAttachment(storyId);
  const consentQuery = useAttachmentsAiConsent(storyId);
  const updateConsentMutation = useUpdateAttachmentsAiConsent(storyId);

  async function handleUpload(file: File) {
    try {
      await uploadMutation.mutateAsync(file);
      success(`"${file.name}" se subió correctamente.`);
    } catch (err) {
      const { message, code } = describeApiError(err);
      notifyError(code ? `[${code}] ${message}` : message);
    }
  }

  async function handleReplace(attachment: Attachment, file: File) {
    try {
      await replaceMutation.mutateAsync({ attachmentId: attachment.id, file });
      success(`El contenido de "${attachment.filename}" se reemplazó.`);
    } catch (err) {
      const { message, code } = describeApiError(err);
      notifyError(code ? `[${code}] ${message}` : message);
    }
  }

  async function handleDownload(attachment: Attachment) {
    try {
      await downloadStoryAttachmentToDisk(storyId, attachment.id, attachment.filename);
    } catch (err) {
      const { message, code } = describeApiError(err);
      notifyError(code ? `[${code}] ${message}` : message);
    }
  }

  async function handleDelete(attachment: Attachment) {
    const confirmed = await confirm({
      title: "Eliminar adjunto",
      message: `¿Eliminar "${attachment.filename}"? Esta acción no se puede deshacer.`,
      confirmLabel: "Eliminar",
      danger: true,
    });
    if (!confirmed) return;
    try {
      await deleteMutation.mutateAsync(attachment.id);
      success(`"${attachment.filename}" se eliminó.`);
    } catch (err) {
      const { message, code } = describeApiError(err);
      notifyError(code ? `[${code}] ${message}` : message);
    }
  }

  async function handleToggleConsent(checked: boolean) {
    try {
      await updateConsentMutation.mutateAsync(checked);
      success(
        checked
          ? "Se autorizó enviar fragmentos de adjuntos a la IA para esta Historia."
          : "Se revocó el envío de fragmentos de adjuntos a la IA para esta Historia."
      );
    } catch (err) {
      const { message, code } = describeApiError(err);
      notifyError(code ? `[${code}] ${message}` : message);
    }
  }

  return (
    <AttachmentsPanelBody
      listQuery={listQuery}
      searchQuery={searchQuery}
      query={query}
      onQueryChange={setQuery}
      onUpload={handleUpload}
      uploading={uploadMutation.isPending}
      onReplace={handleReplace}
      onDownload={handleDownload}
      onDelete={handleDelete}
      aiConsentSlot={
        <div className="rounded-lg border border-zinc-200 bg-zinc-50 p-4 dark:border-zinc-800 dark:bg-zinc-900/40">
          <Checkbox
            id="attachments-ai-consent"
            label="Autorizar el envío de fragmentos de adjuntos de esta Historia a un proveedor de IA"
            checked={Boolean(consentQuery.data?.attachments_ai_consent)}
            disabled={consentQuery.isLoading || updateConsentMutation.isPending}
            onChange={(event) => void handleToggleConsent(event.target.checked)}
          />
          <p className="mt-2 text-xs text-zinc-500 dark:text-zinc-400">
            Sin esta autorización, el asistente nunca recibe texto de tus adjuntos (sección 9.2 de
            las instrucciones del proyecto). Los adjuntos de los fandoms asociados nunca se envían
            por esta vía, solo mediante la búsqueda explícita de aquí abajo.
          </p>
        </div>
      }
    />
  );
}

function FandomAttachmentsPanel({ fandomId }: { fandomId: string }) {
  const { success, error: notifyError } = useNotifications();
  const confirm = useConfirm();
  const [query, setQuery] = useState("");

  const listQuery = useFandomAttachments(fandomId);
  const searchQuery = useSearchFandomAttachments(fandomId, query.trim());
  const uploadMutation = useUploadFandomAttachment(fandomId);
  const replaceMutation = useReplaceFandomAttachment(fandomId);
  const deleteMutation = useDeleteFandomAttachment(fandomId);

  async function handleUpload(file: File) {
    try {
      await uploadMutation.mutateAsync(file);
      success(`"${file.name}" se subió correctamente.`);
    } catch (err) {
      const { message, code } = describeApiError(err);
      notifyError(code ? `[${code}] ${message}` : message);
    }
  }

  async function handleReplace(attachment: Attachment, file: File) {
    try {
      await replaceMutation.mutateAsync({ attachmentId: attachment.id, file });
      success(`El contenido de "${attachment.filename}" se reemplazó.`);
    } catch (err) {
      const { message, code } = describeApiError(err);
      notifyError(code ? `[${code}] ${message}` : message);
    }
  }

  async function handleDownload(attachment: Attachment) {
    try {
      await downloadFandomAttachmentToDisk(fandomId, attachment.id, attachment.filename);
    } catch (err) {
      const { message, code } = describeApiError(err);
      notifyError(code ? `[${code}] ${message}` : message);
    }
  }

  async function handleDelete(attachment: Attachment) {
    const confirmed = await confirm({
      title: "Eliminar adjunto",
      message: `¿Eliminar "${attachment.filename}"? Esta acción no se puede deshacer.`,
      confirmLabel: "Eliminar",
      danger: true,
    });
    if (!confirmed) return;
    try {
      await deleteMutation.mutateAsync(attachment.id);
      success(`"${attachment.filename}" se eliminó.`);
    } catch (err) {
      const { message, code } = describeApiError(err);
      notifyError(code ? `[${code}] ${message}` : message);
    }
  }

  return (
    <AttachmentsPanelBody
      listQuery={listQuery}
      searchQuery={searchQuery}
      query={query}
      onQueryChange={setQuery}
      onUpload={handleUpload}
      uploading={uploadMutation.isPending}
      onReplace={handleReplace}
      onDownload={handleDownload}
      onDelete={handleDelete}
    />
  );
}
