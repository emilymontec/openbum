import { useEffect, useId, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { Badge } from "@/components/Badge";
import { Button } from "@/components/Button";
import { Checkbox } from "@/components/Checkbox";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { FormField } from "@/components/FormField";
import { Input } from "@/components/Input";
import { LoadingState } from "@/components/LoadingState";
import { PageHeader } from "@/components/PageHeader";
import { SaveStateIndicator } from "@/components/SaveStateIndicator";
import { Select } from "@/components/Select";
import { StatusDot } from "@/components/StatusDot";
import type { StatusTone } from "@/components/StatusDot";
import { useNotifications } from "@/hooks/useNotifications";
import { useSaveState } from "@/hooks/useSaveState";
import { describeApiError } from "@/services/apiClient";
import { listNodes } from "@/services/nodesApi";
import {
  getRoutingConfig,
  previewPlacement,
  updateRoutingConfig,
} from "@/services/routingApi";
import type { PlacementPreview, RoutingConfig, RoutingPolicy } from "@/types/routing";
import { ROUTING_POLICY_LABELS } from "@/types/routing";
import { formatBytes } from "@/utils/format";
import { NODE_STATE_LABELS } from "@/utils/nodeStatus";

const POLICY_OPTIONS = Object.keys(ROUTING_POLICY_LABELS) as RoutingPolicy[];

function candidateTone(eligible: boolean): StatusTone {
  return eligible ? "success" : "neutral";
}

/** Configuración del Storage Router y vista previa de asignación. */
export function RoutingPage() {
  const ids = useId();
  const queryClient = useQueryClient();
  const { success, error: notifyError } = useNotifications();
  const saveState = useSaveState();

  const configQuery = useQuery({
    queryKey: ["routing", "config"],
    queryFn: getRoutingConfig,
  });
  const nodesQuery = useQuery({
    queryKey: ["nodes", "list", { limit: 200 }],
    queryFn: () => listNodes({ limit: 200 }),
  });

  const [policy, setPolicy] = useState<RoutingPolicy>("capacity_balanced");
  const [warningPercent, setWarningPercent] = useState("85");
  const [autoAssign, setAutoAssign] = useState(true);
  const [warningError, setWarningError] = useState<string | undefined>(undefined);

  const [preferredNodeId, setPreferredNodeId] = useState("");
  const [capacityBytes, setCapacityBytes] = useState("");
  const [capacityError, setCapacityError] = useState<string | undefined>(undefined);
  const [preview, setPreview] = useState<PlacementPreview | null>(null);

  useEffect(() => {
    if (configQuery.data) {
      applyConfig(configQuery.data);
    }
  }, [configQuery.data]);

  function applyConfig(config: RoutingConfig) {
    setPolicy(config.active_policy);
    setWarningPercent(String(config.capacity_warning_percent));
    setAutoAssign(config.auto_assign_enabled);
  }

  const saveMutation = useMutation({
    mutationFn: updateRoutingConfig,
    onSuccess: (config) => {
      applyConfig(config);
      success("Política de enrutamiento actualizada.");
      void queryClient.invalidateQueries({ queryKey: ["routing"] });
      saveState.reset();
    },
    onError: (err) => {
      saveState.markError(err);
      const { message, code } = describeApiError(err);
      notifyError(code ? `[${code}] ${message}` : message);
    },
  });

  const previewMutation = useMutation({
    mutationFn: previewPlacement,
    onSuccess: (result) => {
      setPreview(result);
    },
    onError: (err) => {
      setPreview(null);
      const { message, code } = describeApiError(err);
      notifyError(code ? `[${code}] ${message}` : message);
    },
  });

  function validateConfig(): boolean {
    const parsed = Number(warningPercent);
    if (warningPercent.trim() === "" || !Number.isInteger(parsed) || parsed < 0 || parsed > 100) {
      setWarningError("El umbral debe ser un número entero entre 0 y 100.");
      return false;
    }
    setWarningError(undefined);
    return true;
  }

  function handleSaveConfig() {
    if (!validateConfig()) {
      return;
    }
    saveState.markSaving();
    saveMutation.mutate({
      active_policy: policy,
      capacity_warning_percent: Number(warningPercent),
      auto_assign_enabled: autoAssign,
    });
  }

  function validatePreview(): boolean {
    if (capacityBytes.trim() === "") {
      setCapacityError(undefined);
      return true;
    }
    const parsed = Number(capacityBytes);
    if (!Number.isInteger(parsed) || parsed < 0) {
      setCapacityError("Introduce un tamaño en bytes entero y no negativo, o déjalo en blanco.");
      return false;
    }
    setCapacityError(undefined);
    return true;
  }

  function handlePreview() {
    if (!validatePreview()) {
      return;
    }
    previewMutation.mutate({
      preferred_node_id: preferredNodeId || null,
      capacity_bytes: capacityBytes.trim() === "" ? null : Number(capacityBytes),
    });
  }

  const nodes = nodesQuery.data?.items ?? [];

  return (
    <div>
      <PageHeader
        title="Enrutamiento y asignación"
        description="Define la política con la que el Storage Router elige el nodo PostgreSQL que almacenará cada Historia. La vista previa calcula el destino sin crear la Historia."
        actions={<SaveStateIndicator status={saveState.status} detail={saveState.detail} />}
      />

      {configQuery.isPending ? <LoadingState label="Cargando configuración de enrutamiento…" /> : null}

      {configQuery.isError ? (
        <ErrorState
          message={describeApiError(configQuery.error).message}
          code={describeApiError(configQuery.error).code}
          onRetry={() => void configQuery.refetch()}
        />
      ) : null}

      {configQuery.isSuccess ? (
        <div className="space-y-6">
          <section className="space-y-4 rounded-lg border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-lg font-semibold text-zinc-900 dark:text-zinc-50">
                Configuración activa
              </h2>
              <Badge variant="info">{ROUTING_POLICY_LABELS[policy]}</Badge>
              <Badge variant={autoAssign ? "success" : "neutral"}>
                {autoAssign ? "Asignación automática activada" : "Asignación automática desactivada"}
              </Badge>
              <Badge variant="warning">Umbral de capacidad {warningPercent || "—"} %</Badge>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <FormField id={`${ids}-policy`} label="Política de asignación" required>
                <Select
                  id={`${ids}-policy`}
                  value={policy}
                  onChange={(event) => setPolicy(event.target.value as RoutingPolicy)}
                >
                  {POLICY_OPTIONS.map((option) => (
                    <option key={option} value={option}>
                      {ROUTING_POLICY_LABELS[option]}
                    </option>
                  ))}
                </Select>
              </FormField>

              <FormField
                id={`${ids}-warning`}
                label="Umbral de aviso de capacidad (%)"
                required
                error={warningError}
                hint="Porcentaje de uso a partir del cual el nodo se marca como próximo a completarse."
              >
                <Input
                  id={`${ids}-warning`}
                  type="number"
                  min={0}
                  max={100}
                  step={1}
                  value={warningPercent}
                  invalid={Boolean(warningError)}
                  onChange={(event) => setWarningPercent(event.target.value)}
                />
              </FormField>
            </div>

            <Checkbox
              id={`${ids}-auto`}
              label="Activar la asignación automática de nodos al crear Historias"
              checked={autoAssign}
              onChange={(event) => setAutoAssign(event.target.checked)}
            />

            <div className="flex justify-end">
              <Button onClick={handleSaveConfig} loading={saveMutation.isPending}>
                Guardar configuración
              </Button>
            </div>
          </section>

          <section className="space-y-4 rounded-lg border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900">
            <h2 className="text-lg font-semibold text-zinc-900 dark:text-zinc-50">
              Vista previa de asignación
            </h2>
            <p className="text-sm text-zinc-500 dark:text-zinc-400">
              Calcula a qué nodo se asignaría una Historia nueva y con qué motivo, sin crearla.
            </p>

            {nodesQuery.isSuccess && nodes.length === 0 ? (
              <EmptyState
                title="No hay nodos registrados"
                description="Registra y activa al menos un nodo para poder previsualizar la asignación."
              />
            ) : (
              <div className="grid gap-4 sm:grid-cols-2">
                <FormField
                  id={`${ids}-preferred`}
                  label="Nodo preferido (opcional)"
                  hint="Si se indica, la política lo tiene en cuenta como candidato preferente."
                >
                  <Select
                    id={`${ids}-preferred`}
                    value={preferredNodeId}
                    onChange={(event) => setPreferredNodeId(event.target.value)}
                  >
                    <option value="">Ninguno</option>
                    {nodes.map((node) => (
                      <option key={node.id} value={node.id}>
                        {node.name} ({NODE_STATE_LABELS[node.state]})
                      </option>
                    ))}
                  </Select>
                </FormField>

                <FormField
                  id={`${ids}-capacity`}
                  label="Tamaño estimado (bytes, opcional)"
                  error={capacityError}
                  hint="Déjalo en blanco si la capacidad de la Historia es desconocida."
                >
                  <Input
                    id={`${ids}-capacity`}
                    type="number"
                    min={0}
                    step={1}
                    value={capacityBytes}
                    invalid={Boolean(capacityError)}
                    onChange={(event) => setCapacityBytes(event.target.value)}
                    placeholder="Sin especificar"
                  />
                </FormField>
              </div>
            )}

            <div className="flex flex-wrap items-center gap-2">
              <Button
                variant="secondary"
                onClick={handlePreview}
                loading={previewMutation.isPending}
                disabled={nodes.length === 0 && nodesQuery.isSuccess}
              >
                Calcular asignación prevista
              </Button>
              {preview ? (
                <Button variant="ghost" onClick={() => setPreview(null)}>
                  Limpiar resultado
                </Button>
              ) : null}
            </div>

            {previewMutation.isPending ? <LoadingState label="Calculando destino…" /> : null}

            {previewMutation.isError ? (
              <ErrorState
                message={describeApiError(previewMutation.error).message}
                code={describeApiError(previewMutation.error).code}
                onRetry={handlePreview}
              />
            ) : null}

            {preview ? (
              <div className="space-y-4">
                <div className="rounded-md border border-zinc-200 p-4 dark:border-zinc-800">
                  <p className="text-xs uppercase tracking-wide text-zinc-500 dark:text-zinc-400">
                    Nodo seleccionado
                  </p>
                  <p className="mt-1 text-sm font-medium text-zinc-900 dark:text-zinc-100">
                    {preview.selected_node_id ?? "Ninguno (no hay candidato válido)"}
                  </p>
                  <p className="mt-3 text-xs uppercase tracking-wide text-zinc-500 dark:text-zinc-400">
                    Política aplicada
                  </p>
                  <p className="mt-1 text-sm text-zinc-800 dark:text-zinc-200">
                    {ROUTING_POLICY_LABELS[preview.policy as RoutingPolicy] ?? preview.policy}
                  </p>
                  <p className="mt-3 text-xs uppercase tracking-wide text-zinc-500 dark:text-zinc-400">
                    Motivo de la elección
                  </p>
                  <p className="mt-1 text-sm text-zinc-800 dark:text-zinc-200" role="status">
                    {preview.reason}
                  </p>
                </div>

                <div className="space-y-2">
                  <h3 className="text-sm font-semibold uppercase tracking-wide text-zinc-500 dark:text-zinc-400">
                    Candidatos evaluados
                  </h3>
                  {preview.candidates.length === 0 ? (
                    <p className="text-sm text-zinc-500 dark:text-zinc-400">
                      No se evaluó ningún nodo candidato.
                    </p>
                  ) : (
                    <ul className="space-y-2">
                      {preview.candidates.map((candidate) => {
                        const node = nodes.find((item) => item.id === candidate.node_id);
                        return (
                          <li
                            key={candidate.node_id}
                            className="flex flex-wrap items-center gap-3 rounded-md border border-zinc-200 px-3 py-2 text-sm dark:border-zinc-800"
                          >
                            <StatusDot
                              tone={candidateTone(candidate.eligible)}
                              label={candidate.eligible ? "Elegible" : "No elegible"}
                            />
                            <span className="font-medium text-zinc-900 dark:text-zinc-100">
                              {node ? node.name : candidate.node_id}
                            </span>
                            {node ? (
                              <span className="text-zinc-500 dark:text-zinc-400">
                                {NODE_STATE_LABELS[node.state]} · {formatBytes(node.available_bytes)}{" "}
                                disponible
                              </span>
                            ) : null}
                            <span className="text-zinc-500 dark:text-zinc-400">
                              Puntuación: {candidate.score.toFixed(3)}
                            </span>
                            {candidate.reason ? (
                              <span className="text-zinc-500 dark:text-zinc-400">
                                {candidate.reason}
                              </span>
                            ) : null}
                          </li>
                        );
                      })}
                    </ul>
                  )}
                </div>
              </div>
            ) : null}
          </section>
        </div>
      ) : null}
    </div>
  );
}
