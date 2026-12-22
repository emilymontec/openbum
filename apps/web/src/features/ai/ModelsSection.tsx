import { useState } from "react";

import { Badge } from "@/components/Badge";
import { Button } from "@/components/Button";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { FormField } from "@/components/FormField";
import { Input } from "@/components/Input";
import { LoadingState } from "@/components/LoadingState";
import { Modal } from "@/components/Modal";
import { StatusDot } from "@/components/StatusDot";
import type { StatusTone } from "@/components/StatusDot";
import { Table } from "@/components/Table";
import type { Column } from "@/components/Table";
import { useNotifications } from "@/hooks/useNotifications";
import { describeApiError } from "@/services/apiClient";
import type { AiModel, ConnectionStatus } from "@/types/ai";
import { formatDateTime } from "@/utils/format";

import { useModels, useUpdateModel } from "./hooks";

const STATUS_LABELS: Record<ConnectionStatus, string> = {
  unknown: "Sin comprobar",
  online: "En línea",
  offline: "Sin conexión",
  error: "Error",
};

const STATUS_TONES: Record<ConnectionStatus, StatusTone> = {
  unknown: "neutral",
  online: "success",
  offline: "warning",
  error: "danger",
};

export function ModelsSection() {
  const modelsQuery = useModels({ limit: 100 });
  const updateMutation = useUpdateModel();
  const { success, error: notifyError } = useNotifications();

  const [editing, setEditing] = useState<AiModel | null>(null);
  const [displayName, setDisplayName] = useState("");
  const [contextWindow, setContextWindow] = useState("");

  function openEdit(model: AiModel) {
    setEditing(model);
    setDisplayName(model.display_name ?? "");
    setContextWindow(model.context_window !== null ? String(model.context_window) : "");
  }

  function handleSave() {
    if (!editing) {
      return;
    }
    const parsedContext = contextWindow.trim() === "" ? null : Number(contextWindow);
    if (parsedContext !== null && (!Number.isInteger(parsedContext) || parsedContext < 1)) {
      notifyError("La ventana de contexto debe ser un número entero mayor que cero.");
      return;
    }
    updateMutation.mutate(
      {
        modelId: editing.id,
        input: {
          display_name: displayName.trim() === "" ? null : displayName.trim(),
          context_window: parsedContext,
        },
      },
      {
        onSuccess: () => {
          success("Modelo actualizado.");
          setEditing(null);
        },
        onError: (err) => notifyError(describeApiError(err).message),
      },
    );
  }

  function toggleEnabled(model: AiModel) {
    updateMutation.mutate(
      { modelId: model.id, input: { enabled: !model.enabled } },
      {
        onSuccess: () =>
          success(model.enabled ? "Modelo desactivado." : "Modelo activado y disponible."),
        onError: (err) => notifyError(describeApiError(err).message),
      },
    );
  }

  const models = modelsQuery.data?.items ?? [];

  const columns: Array<Column<AiModel>> = [
    {
      key: "model",
      header: "Modelo",
      render: (model) => (
        <div className="space-y-1">
          <p className="font-medium text-zinc-900 dark:text-zinc-100">
            {model.display_name ?? model.model_name}
          </p>
          <p className="font-mono text-xs text-zinc-500 dark:text-zinc-400">{model.model_name}</p>
        </div>
      ),
    },
    {
      key: "connection",
      header: "Conexión",
      render: (model) => (
        <div className="space-y-1">
          <p>{model.connection_name}</p>
          <div className="flex flex-wrap gap-1">
            <Badge variant="neutral">{model.provider}</Badge>
            {model.is_local ? (
              <Badge variant="success">Local</Badge>
            ) : (
              <Badge variant="info">Remoto</Badge>
            )}
          </div>
        </div>
      ),
    },
    {
      key: "context",
      header: "Contexto",
      render: (model) =>
        model.context_window !== null ? (
          <span>{model.context_window.toLocaleString("es-ES")} tokens</span>
        ) : (
          <span className="text-xs text-zinc-500 dark:text-zinc-400">Desconocido</span>
        ),
    },
    {
      key: "status",
      header: "Estado observado",
      render: (model) => (
        <div className="space-y-1">
          <StatusDot tone={STATUS_TONES[model.last_status]} label={STATUS_LABELS[model.last_status]} />
          {model.last_seen_at ? (
            <p className="text-xs text-zinc-500 dark:text-zinc-400">
              {formatDateTime(model.last_seen_at)}
            </p>
          ) : null}
        </div>
      ),
    },
    {
      key: "enabled",
      header: "Disponible",
      render: (model) =>
        model.enabled ? (
          <Badge variant="success">Activo</Badge>
        ) : (
          <Badge variant="neutral">Desactivado</Badge>
        ),
    },
    {
      key: "actions",
      header: "Acciones",
      render: (model) => (
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" size="sm" onClick={() => openEdit(model)}>
            Editar
          </Button>
          <Button
            variant="ghost"
            size="sm"
            loading={updateMutation.isPending && updateMutation.variables?.modelId === model.id}
            onClick={() => toggleEnabled(model)}
          >
            {model.enabled ? "Desactivar" : "Activar"}
          </Button>
        </div>
      ),
    },
  ];

  return (
    <section className="mt-8">
      <h2 className="mb-3 text-lg font-semibold text-zinc-900 dark:text-zinc-50">
        Modelos registrados
      </h2>
      <p className="mb-4 text-sm text-zinc-500 dark:text-zinc-400">
        Los modelos aparecen al comprobar una conexión. Solo se muestran las capacidades y el tamaño
        de contexto que el proveedor ha confirmado; lo desconocido se indica como tal.
      </p>

      {modelsQuery.isPending ? <LoadingState label="Cargando modelos…" /> : null}

      {modelsQuery.isError ? (
        <ErrorState
          message={describeApiError(modelsQuery.error).message}
          code={describeApiError(modelsQuery.error).code}
          onRetry={() => void modelsQuery.refetch()}
        />
      ) : null}

      {modelsQuery.isSuccess ? (
        <Table
          caption="Modelos de IA registrados"
          columns={columns}
          rows={models}
          getRowKey={(model) => model.id}
          emptyState={
            <EmptyState
              title="No hay modelos registrados"
              description="Comprueba una conexión con «Probar conexión» para descubrir y registrar sus modelos."
            />
          }
        />
      ) : null}

      <Modal
        open={editing !== null}
        onClose={() => setEditing(null)}
        title="Editar modelo"
        footer={
          <>
            <Button variant="secondary" onClick={() => setEditing(null)}>
              Cancelar
            </Button>
            <Button loading={updateMutation.isPending} onClick={handleSave}>
              Guardar cambios
            </Button>
          </>
        }
      >
        <div className="space-y-4">
          <FormField
            id="ai-model-display-name"
            label="Nombre visible"
            hint="Opcional. Únicamente afecta a cómo se muestra el modelo en la interfaz."
          >
            <Input
              id="ai-model-display-name"
              value={displayName}
              placeholder={editing?.model_name ?? ""}
              onChange={(event) => setDisplayName(event.target.value)}
            />
          </FormField>

          <FormField
            id="ai-model-context"
            label="Ventana de contexto"
            hint="Número máximo de tokens que el modelo admite, si se conoce. Déjalo vacío si no está confirmado."
          >
            <Input
              id="ai-model-context"
              type="number"
              min={1}
              value={contextWindow}
              placeholder="Sin confirmar"
              onChange={(event) => setContextWindow(event.target.value)}
            />
          </FormField>
        </div>
      </Modal>
    </section>
  );
}
