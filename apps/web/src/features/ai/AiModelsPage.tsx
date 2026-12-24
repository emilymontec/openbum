import { useState } from "react";

import { Badge } from "@/components/Badge";
import { Button } from "@/components/Button";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { LoadingState } from "@/components/LoadingState";
import { Modal } from "@/components/Modal";
import { Notice } from "@/components/Notice";
import { PageHeader } from "@/components/PageHeader";
import { StatusDot } from "@/components/StatusDot";
import { Table } from "@/components/Table";
import type { Column } from "@/components/Table";
import { useConfirm } from "@/hooks/useConfirm";
import { useNotifications } from "@/hooks/useNotifications";
import { describeApiError, generateRequestId } from "@/services/apiClient";
import type { ConnectionProbeResult, ModelConnection } from "@/types/ai";

import { ConnectionForm } from "./ConnectionForm";
import type { ConnectionFormValues } from "./ConnectionForm";
import {
  useConnections,
  useCreateConnection,
  useDeleteConnection,
  useProbeConnection,
  useSetRemoteConsent,
  useUpdateConnection,
} from "./hooks";
import { ModelsSection } from "./ModelsSection";
import { WritingProfilesSection } from "./WritingProfilesSection";

const PAGE_SIZE = 50;

export function AiModelsPage() {
  const connectionsQuery = useConnections({ limit: PAGE_SIZE });
  const createMutation = useCreateConnection();
  const updateMutation = useUpdateConnection();
  const deleteMutation = useDeleteConnection();
  const probeMutation = useProbeConnection();
  const consentMutation = useSetRemoteConsent();

  const confirm = useConfirm();
  const { success, error: notifyError } = useNotifications();

  const [formMode, setFormMode] = useState<"create" | "edit" | null>(null);
  const [editing, setEditing] = useState<ModelConnection | null>(null);
  const [probeResult, setProbeResult] = useState<ConnectionProbeResult | null>(null);
  const [probeName, setProbeName] = useState<string>("");

  function handleSubmit(values: ConnectionFormValues) {
    if (formMode === "edit" && editing) {
      const input = {
        name: values.name,
        provider: values.provider,
        base_url: values.base_url,
        is_local: values.is_local,
        enabled: values.enabled,
        ...(values.api_key !== "" ? { api_key: values.api_key } : {}),
        ...(values.clear_api_key ? { clear_api_key: true } : {}),
      };
      updateMutation.mutate(
        { connectionId: editing.id, input },
        {
          onSuccess: (connection) => {
            success(`Conexión «${connection.name}» actualizada.`);
            setFormMode(null);
            setEditing(null);
          },
          onError: (err) => notifyError(describeApiError(err).message),
        },
      );
      return;
    }
    createMutation.mutate(
      { input: {
        name: values.name,
        provider: values.provider,
        base_url: values.base_url,
        api_key: values.api_key !== "" ? values.api_key : null,
        is_local: values.is_local,
        enabled: values.enabled,
      }, idempotencyKey: generateRequestId() },
      {
        onSuccess: (connection) => {
          success(
            `Conexión «${connection.name}» registrada. Ejecuta «Probar conexión» para descubrir sus modelos.`,
          );
          setFormMode(null);
        },
        onError: (err) => notifyError(describeApiError(err).message),
      },
    );
  }

  async function handleProbe(connection: ModelConnection) {
    try {
      const result = await probeMutation.mutateAsync(connection.id);
      setProbeName(connection.name);
      setProbeResult(result);
      if (result.ok) {
        success(
          `Conexión verificada. ${result.models.length} modelo(s) disponible(s), ${result.synced_models} sincronizado(s).`,
        );
      } else {
        notifyError(
          result.error_message
            ? `La conexión falló: ${result.error_message}`
            : "La conexión no pudo verificarse.",
        );
      }
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  async function handleConsent(connection: ModelConnection, granted: boolean) {
    try {
      await consentMutation.mutateAsync({ connectionId: connection.id, granted });
      success(
        granted
          ? "Autorización de envío remoto otorgada. Podrás revocarla en cualquier momento."
          : "Autorización de envío remoto revocada.",
      );
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  async function handleDelete(connection: ModelConnection) {
    const confirmed = await confirm({
      title: "Eliminar conexión",
      message: `Se eliminará la conexión «${connection.name}» y, en cascada, todos sus modelos registrados. Esta acción no se puede deshacer.`,
      confirmLabel: "Eliminar conexión",
      danger: true,
    });
    if (!confirmed) {
      return;
    }
    deleteMutation.mutate(connection.id, {
      onSuccess: () => success("Conexión eliminada."),
      onError: (err) => notifyError(describeApiError(err).message),
    });
  }

  const connections = connectionsQuery.data?.items ?? [];
  const remoteConnections = connections.filter((connection) => !connection.is_local);
  const remoteActive = remoteConnections.filter((connection) => connection.enabled).length;

  const columns: Array<Column<ModelConnection>> = [
    {
      key: "name",
      header: "Conexión",
      render: (connection) => (
        <div className="space-y-1">
          <p className="font-medium text-zinc-900 dark:text-zinc-100">{connection.name}</p>
          <p className="text-xs text-zinc-500 dark:text-zinc-400">{connection.base_url}</p>
        </div>
      ),
    },
    {
      key: "provider",
      header: "Proveedor",
      render: (connection) => (
        <div className="space-y-1">
          <p>{connection.provider}</p>
          {connection.is_local ? (
            <Badge variant="success">Local</Badge>
          ) : (
            <Badge variant="info">Remoto</Badge>
          )}
        </div>
      ),
    },
    {
      key: "credential",
      header: "Credencial",
      render: (connection) =>
        connection.has_api_key ? (
          <Badge variant="neutral">Guardada (cifrada)</Badge>
        ) : (
          <span className="text-xs text-zinc-500 dark:text-zinc-400">Sin credencial</span>
        ),
    },
    {
      key: "consent",
      header: "Envío remoto",
      render: (connection) => {
        if (connection.is_local) {
          return <span className="text-xs text-zinc-500 dark:text-zinc-400">No aplica</span>;
        }
        return connection.remote_consent_granted ? (
          <Badge variant="success">Autorizado</Badge>
        ) : (
          <Badge variant="warning">Requiere consentimiento</Badge>
        );
      },
    },
    {
      key: "state",
      header: "Estado",
      render: (connection) => (
        <StatusDot
          tone={connection.enabled ? "success" : "neutral"}
          label={connection.enabled ? "Activa" : "Desactivada"}
        />
      ),
    },
    {
      key: "actions",
      header: "Acciones",
      render: (connection) => (
        <div className="flex flex-wrap gap-2">
          <Button
            variant="secondary"
            size="sm"
            loading={probeMutation.isPending && probeMutation.variables === connection.id}
            onClick={() => void handleProbe(connection)}
          >
            Probar conexión
          </Button>
          {!connection.is_local ? (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => void handleConsent(connection, !connection.remote_consent_granted)}
            >
              {connection.remote_consent_granted ? "Revocar consentimiento" : "Autorizar envío"}
            </Button>
          ) : null}
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              setEditing(connection);
              setFormMode("edit");
            }}
          >
            Editar
          </Button>
          <Button variant="ghost" size="sm" onClick={() => void handleDelete(connection)}>
            Eliminar
          </Button>
        </div>
      ),
    },
  ];

  return (
    <div>
      <PageHeader
        title="Modelos de IA"
        description="Registra proveedores locales o remotos, comprueba su conexión y activa los modelos que quieras usar. Ninguna credencial se muestra una vez guardada; los datos narrativos completos nunca se envían a un proveedor remoto."
        actions={
          <Button
            onClick={() => {
              setEditing(null);
              setFormMode("create");
            }}
          >
            Registrar conexión
          </Button>
        }
      />

      <Notice variant="warning" className="mb-6">
        Antes del primer envío a un proveedor remoto se solicita autorización explícita. Puedes
        desactivar una conexión remota en cualquier momento: dejará de estar disponible para el chat.
        <span className="mt-1 block font-medium">
          {remoteConnections.length === 0
            ? "No hay conexiones remotas registradas: todo permanece en tu entorno."
            : `${remoteActive} de ${remoteConnections.length} conexión(es) remota(s) activa(s). Solo se envía el contexto necesario y nunca sin autorización.`}
        </span>
      </Notice>

      <h2 className="mb-3 text-lg font-semibold text-zinc-900 dark:text-zinc-50">Conexiones</h2>

      {connectionsQuery.isPending ? <LoadingState label="Cargando conexiones…" /> : null}

      {connectionsQuery.isError ? (
        <ErrorState
          message={describeApiError(connectionsQuery.error).message}
          code={describeApiError(connectionsQuery.error).code}
          onRetry={() => void connectionsQuery.refetch()}
        />
      ) : null}

      {connectionsQuery.isSuccess ? (
        <Table
          caption="Conexiones de IA"
          columns={columns}
          rows={connections}
          getRowKey={(connection) => connection.id}
          emptyState={
            <EmptyState
              title="No hay conexiones registradas"
              description="Registra una conexión local (por ejemplo, Ollama) o un proveedor remoto compatible con la API de OpenAI para poder conversar con un modelo."
              action={
                <Button
                  onClick={() => {
                    setEditing(null);
                    setFormMode("create");
                  }}
                >
                  Registrar conexión
                </Button>
              }
            />
          }
        />
      ) : null}

      <ModelsSection />

      <WritingProfilesSection />

      <Modal
        open={formMode !== null}
        onClose={() => {
          setFormMode(null);
          setEditing(null);
        }}
        title={formMode === "edit" ? "Editar conexión" : "Registrar conexión"}
      >
        <ConnectionForm
          initialConnection={editing ?? undefined}
          submitting={createMutation.isPending || updateMutation.isPending}
          onSubmit={handleSubmit}
          onCancel={() => {
            setFormMode(null);
            setEditing(null);
          }}
        />
      </Modal>

      <Modal
        open={probeResult !== null}
        onClose={() => setProbeResult(null)}
        title={`Resultado de la comprobación: ${probeName}`}
      >
        {probeResult ? (
          <div className="space-y-4">
            <div className="flex items-center gap-3">
              <StatusDot
                tone={probeResult.ok ? "success" : "danger"}
                label={probeResult.ok ? "Conexión verificada" : "Conexión fallida"}
              />
              {probeResult.latency_ms !== null ? (
                <span className="text-sm text-zinc-500 dark:text-zinc-400">
                  {probeResult.latency_ms} ms
                </span>
              ) : null}
            </div>

            {!probeResult.ok ? (
              <p className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800 dark:border-red-900 dark:bg-red-950/50 dark:text-red-200">
                {probeResult.error_code ? `[${probeResult.error_code}] ` : ""}
                {probeResult.error_message ?? "El proveedor rechazó la comprobación."}
              </p>
            ) : null}

            <div>
              <p className="mb-2 text-sm font-medium text-zinc-700 dark:text-zinc-200">
                Modelos descubiertos ({probeResult.models.length}) · sincronizados:{" "}
                {probeResult.synced_models}
              </p>
              {probeResult.models.length === 0 ? (
                <p className="text-sm text-zinc-500 dark:text-zinc-400">
                  El proveedor no devolvió ningún modelo.
                </p>
              ) : (
                <ul className="space-y-1">
                  {probeResult.models.map((model) => (
                    <li
                      key={model.name}
                      className="flex items-center justify-between gap-2 rounded-md border border-zinc-200 px-3 py-2 text-sm dark:border-zinc-800"
                    >
                      <span className="font-mono text-xs text-zinc-700 dark:text-zinc-200">
                        {model.name}
                      </span>
                      <span className="text-xs text-zinc-500 dark:text-zinc-400">
                        {model.context_window ? `contexto ${model.context_window}` : "contexto desconocido"}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        ) : null}
      </Modal>
    </div>
  );
}
