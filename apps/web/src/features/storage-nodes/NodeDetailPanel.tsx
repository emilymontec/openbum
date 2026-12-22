import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";

import { Badge } from "@/components/Badge";
import { Button } from "@/components/Button";
import { CapacityBar } from "@/components/CapacityBar";
import { CodeBlock } from "@/components/CodeBlock";
import { ErrorState } from "@/components/ErrorState";
import { FormField } from "@/components/FormField";
import { Input } from "@/components/Input";
import { LoadingState } from "@/components/LoadingState";
import { Modal } from "@/components/Modal";
import { Pagination } from "@/components/Pagination";
import { Select } from "@/components/Select";
import { StatusDot } from "@/components/StatusDot";
import { useConfirm } from "@/hooks/useConfirm";
import { useNotifications } from "@/hooks/useNotifications";
import { describeApiError } from "@/services/apiClient";
import {
  changeNodeState,
  checkNode,
  getNodeMetrics,
  listNodeHealthChecks,
  setupNode,
  testNode,
} from "@/services/nodesApi";
import type { StorageNode } from "@/types/node";
import { ALLOWED_STATE_TRANSITIONS } from "@/types/node";
import { formatBytes, formatDateTime, formatPercent } from "@/utils/format";
import { NODE_STATE_LABELS, nodeStateTone } from "@/utils/nodeStatus";

export interface NodeDetailPanelProps {
  node: StorageNode;
  onClose: () => void;
  /** Notifica al padre que los datos del nodo han cambiado. */
  onChanged: () => void;
}

const HEALTH_CHECKS_PAGE = 5;

export function NodeDetailPanel({ node, onClose, onChanged }: NodeDetailPanelProps) {
  const confirm = useConfirm();
  const { success, error: notifyError } = useNotifications();

  const [targetState, setTargetState] = useState("");
  const [reason, setReason] = useState("");
  const [checksOffset, setChecksOffset] = useState(0);

  const metricsQuery = useQuery({
    queryKey: ["node-metrics", node.id],
    queryFn: () => getNodeMetrics(node.id),
    retry: 0,
  });

  const checksQuery = useQuery({
    queryKey: ["node-health-checks", node.id, checksOffset],
    queryFn: () => listNodeHealthChecks(node.id, { limit: HEALTH_CHECKS_PAGE, offset: checksOffset }),
    retry: 0,
  });

  const testMutation = useMutation({
    mutationFn: () => testNode(node.id),
    onSuccess: (result) => {
      if (result.ok) {
        success(
          `Conexión correcta (${result.latency_ms ?? "—"} ms, versión ${result.server_version ?? "desconocida"}).`,
        );
      } else {
        notifyError(result.error ?? "El nodo no superó las comprobaciones.");
      }
      onChanged();
    },
    onError: (err) => notifyError(describeApiError(err).message),
  });

  const setupMutation = useMutation({
    mutationFn: () => setupNode(node.id),
    onSuccess: (result) => {
      success(
        result.already_up_to_date
          ? "El esquema del nodo ya estaba actualizado."
          : `Esquema inicializado (${result.schema_version}). Estado: ${result.state}.`,
      );
      onChanged();
    },
    onError: (err) => {
      const { message, code } = describeApiError(err);
      notifyError(code ? `[${code}] ${message}` : message);
    },
  });

  const checkMutation = useMutation({
    mutationFn: () => checkNode(node.id),
    onSuccess: () => {
      success("Comprobación de salud ejecutada.");
      void checksQuery.refetch();
      onChanged();
    },
    onError: (err) => notifyError(describeApiError(err).message),
  });

  const stateMutation = useMutation({
    mutationFn: (input: { state: string; reason: string }) =>
      changeNodeState(node.id, {
        state: input.state as StorageNode["state"],
        reason: input.reason || undefined,
        confirm: true,
      }),
    onSuccess: () => {
      success("Estado del nodo actualizado.");
      setTargetState("");
      setReason("");
      onChanged();
    },
    onError: (err) => {
      const { message, code } = describeApiError(err);
      notifyError(code ? `[${code}] ${message}` : message);
    },
  });

  const allowedTransitions = ALLOWED_STATE_TRANSITIONS[node.state] ?? [];

  async function handleStateChange() {
    if (!targetState) {
      return;
    }
    const isCritical = targetState !== "active";
    if (isCritical) {
      const confirmed = await confirm({
        title: "Cambiar estado del nodo",
        message: `Se cambiará el estado del nodo «${node.name}» a «${NODE_STATE_LABELS[node.state]} → ${NODE_STATE_LABELS[targetState as StorageNode["state"]]}». Esta operación afecta a la disponibilidad del almacenamiento.`,
        confirmLabel: "Aplicar cambio",
        danger: true,
      });
      if (!confirmed) {
        return;
      }
    }
    stateMutation.mutate({ state: targetState, reason });
  }

  const busy =
    testMutation.isPending ||
    setupMutation.isPending ||
    checkMutation.isPending ||
    stateMutation.isPending;

  return (
    <Modal
      open
      onClose={onClose}
      size="lg"
      title={`Nodo: ${node.name}`}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            Cerrar
          </Button>
          <Button
            variant="secondary"
            loading={testMutation.isPending}
            disabled={busy && !testMutation.isPending}
            onClick={() => testMutation.mutate()}
          >
            Probar conexión
          </Button>
          <Button
            loading={setupMutation.isPending}
            disabled={busy && !setupMutation.isPending}
            onClick={() => setupMutation.mutate()}
          >
            Inicializar esquema
          </Button>
        </>
      }
    >
      <div className="space-y-6">
        <section className="space-y-3">
          <h3 className="text-sm font-semibold uppercase tracking-wide text-zinc-500 dark:text-zinc-400">
            Información del nodo
          </h3>
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <p className="text-xs uppercase text-zinc-500 dark:text-zinc-400">Estado</p>
              <StatusDot
                tone={nodeStateTone(node.state)}
                label={NODE_STATE_LABELS[node.state]}
                className="mt-1"
              />
            </div>
            <div>
              <p className="text-xs uppercase text-zinc-500 dark:text-zinc-400">Proveedor</p>
              <p className="mt-1 text-sm">
                {node.provider} · {node.service_type}
              </p>
            </div>
            <div>
              <p className="text-xs uppercase text-zinc-500 dark:text-zinc-400">Conexión</p>
              <p className="mt-1 text-sm">
                {node.host}:{node.port} (SSL: {node.ssl_mode})
              </p>
            </div>
            <div>
              <p className="text-xs uppercase text-zinc-500 dark:text-zinc-400">Base de datos</p>
              <p className="mt-1 text-sm">{node.database_name}</p>
            </div>
            <div>
              <p className="text-xs uppercase text-zinc-500 dark:text-zinc-400">Historias asignadas</p>
              <p className="mt-1 text-sm">{node.stories_count}</p>
            </div>
            <div>
              <p className="text-xs uppercase text-zinc-500 dark:text-zinc-400">Versión del esquema</p>
              <p className="mt-1 text-sm">{node.schema_version ?? "—"}</p>
            </div>
            <div>
              <p className="text-xs uppercase text-zinc-500 dark:text-zinc-400">Estado de migración</p>
              <p className="mt-1 text-sm">{node.migration_state}</p>
            </div>
            <div>
              <p className="text-xs uppercase text-zinc-500 dark:text-zinc-400">Última comprobación</p>
              <p className="mt-1 text-sm">{formatDateTime(node.last_check_at)}</p>
            </div>
            <div className="sm:col-span-2">
              <p className="text-xs uppercase text-zinc-500 dark:text-zinc-400">Credenciales</p>
              <p className="mt-1 text-sm">
                {node.has_credentials ? (
                  <Badge variant="success">Configuradas (cifradas)</Badge>
                ) : (
                  <Badge variant="warning">Sin credenciales</Badge>
                )}
              </p>
            </div>
          </div>
          <CodeBlock label="Identificador del nodo" code={node.id} />
        </section>

        <section className="space-y-3">
          <h3 className="text-sm font-semibold uppercase tracking-wide text-zinc-500 dark:text-zinc-400">
            Cambiar estado
          </h3>
          {allowedTransitions.length === 0 ? (
            <p className="text-sm text-zinc-500 dark:text-zinc-400">
              No hay transiciones de estado disponibles desde «{NODE_STATE_LABELS[node.state]}».
            </p>
          ) : (
            <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
              <div className="sm:w-56">
                <FormField id={`state-${node.id}`} label="Nuevo estado">
                  <Select
                    id={`state-${node.id}`}
                    value={targetState}
                    onChange={(event) => setTargetState(event.target.value)}
                  >
                    <option value="">Selecciona un estado</option>
                    {allowedTransitions.map((state) => (
                      <option key={state} value={state}>
                        {NODE_STATE_LABELS[state]}
                      </option>
                    ))}
                  </Select>
                </FormField>
              </div>
              <div className="flex-1">
                <FormField id={`reason-${node.id}`} label="Motivo">
                  <Input
                    id={`reason-${node.id}`}
                    value={reason}
                    onChange={(event) => setReason(event.target.value)}
                    placeholder="Motivo del cambio (comprobaciones, mantenimiento…)"
                  />
                </FormField>
              </div>
              <Button
                onClick={() => void handleStateChange()}
                disabled={!targetState || stateMutation.isPending}
                loading={stateMutation.isPending}
              >
                Aplicar estado
              </Button>
            </div>
          )}
        </section>

        <section className="space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold uppercase tracking-wide text-zinc-500 dark:text-zinc-400">
              Métricas
            </h3>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => void metricsQuery.refetch()}
              disabled={metricsQuery.isFetching}
            >
              Actualizar
            </Button>
          </div>
          {metricsQuery.isPending ? <LoadingState label="Cargando métricas…" /> : null}
          {metricsQuery.isError ? (
            <ErrorState
              message={describeApiError(metricsQuery.error).message}
              code={describeApiError(metricsQuery.error).code}
              onRetry={() => void metricsQuery.refetch()}
            />
          ) : null}
          {metricsQuery.isSuccess ? (
            <div className="space-y-2">
              <CapacityBar used={metricsQuery.data.used_bytes} capacity={metricsQuery.data.capacity_bytes} warningPercent={node.capacity_warning_percent} />
              <p className="text-sm text-zinc-600 dark:text-zinc-300">
                Uso: {formatPercent(metricsQuery.data.used_percent)} · Disponible:{" "}
                {formatBytes(metricsQuery.data.available_bytes)} · Historias:{" "}
                {metricsQuery.data.stories_count}
              </p>
              {metricsQuery.data.connections ? (
                <p className="text-sm text-zinc-600 dark:text-zinc-300">
                  Conexiones: activas {metricsQuery.data.connections.active ?? "—"} · máximas{" "}
                  {metricsQuery.data.connections.max ?? "—"} · pool {metricsQuery.data.connections.pool ?? "—"}
                </p>
              ) : null}
              <p className="text-xs text-zinc-500 dark:text-zinc-400">
                Medido: {formatDateTime(metricsQuery.data.measured_at)}
              </p>
            </div>
          ) : null}
        </section>

        <section className="space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold uppercase tracking-wide text-zinc-500 dark:text-zinc-400">
              Historial de comprobaciones
            </h3>
            <Button
              variant="secondary"
              size="sm"
              loading={checkMutation.isPending}
              onClick={() => checkMutation.mutate()}
            >
              Ejecutar comprobación
            </Button>
          </div>
          {checksQuery.isPending ? <LoadingState label="Cargando historial…" /> : null}
          {checksQuery.isError ? (
            <ErrorState
              message={describeApiError(checksQuery.error).message}
              code={describeApiError(checksQuery.error).code}
              onRetry={() => void checksQuery.refetch()}
            />
          ) : null}
          {checksQuery.isSuccess ? (
            <>
              {checksQuery.data.items.length === 0 ? (
                <p className="text-sm text-zinc-500 dark:text-zinc-400">
                  Todavía no hay comprobaciones registradas.
                </p>
              ) : (
                <ul className="space-y-2">
                  {checksQuery.data.items.map((check) => (
                    <li
                      key={check.id}
                      className="flex flex-wrap items-center gap-3 rounded-md border border-zinc-200 px-3 py-2 text-sm dark:border-zinc-800"
                    >
                      <StatusDot
                        tone={check.ok ? "success" : "danger"}
                        label={check.ok ? "Correcta" : "Fallida"}
                      />
                      <span className="text-zinc-600 dark:text-zinc-300">
                        {NODE_STATE_LABELS[check.state]}
                      </span>
                      <span className="text-zinc-500 dark:text-zinc-400">
                        {check.latency_ms != null ? `${check.latency_ms} ms` : "—"}
                      </span>
                      <span className="text-zinc-500 dark:text-zinc-400">
                        {formatDateTime(check.checked_at)}
                      </span>
                      {check.message ? (
                        <span className="text-zinc-500 dark:text-zinc-400">{check.message}</span>
                      ) : null}
                    </li>
                  ))}
                </ul>
              )}
              <Pagination
                total={checksQuery.data.total}
                limit={HEALTH_CHECKS_PAGE}
                offset={checksOffset}
                onChange={setChecksOffset}
              />
            </>
          ) : null}
        </section>
      </div>
    </Modal>
  );
}
