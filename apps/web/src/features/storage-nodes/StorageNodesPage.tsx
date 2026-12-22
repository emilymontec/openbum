import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { Badge } from "@/components/Badge";
import { Button } from "@/components/Button";
import { CapacityBar } from "@/components/CapacityBar";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { LoadingState } from "@/components/LoadingState";
import { Modal } from "@/components/Modal";
import { PageHeader } from "@/components/PageHeader";
import { Pagination } from "@/components/Pagination";
import { SaveStateIndicator } from "@/components/SaveStateIndicator";
import { StatusDot } from "@/components/StatusDot";
import { Table } from "@/components/Table";
import type { Column } from "@/components/Table";
import { useConfirm } from "@/hooks/useConfirm";
import { useNotifications } from "@/hooks/useNotifications";
import { useSaveState } from "@/hooks/useSaveState";
import { describeApiError, generateRequestId } from "@/services/apiClient";
import { createNode, deleteNode, listNodes, updateNode } from "@/services/nodesApi";
import type { CreateNodeInput, NodeState, StorageNode, UpdateNodeInput } from "@/types/node";
import { formatDateTime } from "@/utils/format";
import { NODE_STATE_LABELS, NODE_STATE_OPTIONS, nodeStateTone } from "@/utils/nodeStatus";

import { NodeDetailPanel } from "./NodeDetailPanel";
import { NodeForm } from "./NodeForm";

const PAGE_SIZE = 20;

export function StorageNodesPage() {
  const [stateFilter, setStateFilter] = useState<"all" | NodeState>("all");
  const [offset, setOffset] = useState(0);
  const [formMode, setFormMode] = useState<"create" | "edit" | null>(null);
  const [editingNode, setEditingNode] = useState<StorageNode | null>(null);
  const [detailNode, setDetailNode] = useState<StorageNode | null>(null);

  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const { success, error: notifyError } = useNotifications();
  const saveState = useSaveState();

  const nodesQuery = useQuery({
    queryKey: ["nodes", "list", { state: stateFilter, limit: PAGE_SIZE, offset }],
    queryFn: () =>
      listNodes({
        limit: PAGE_SIZE,
        offset,
        state: stateFilter === "all" ? undefined : stateFilter,
      }),
  });

  function invalidateNodes() {
    void queryClient.invalidateQueries({ queryKey: ["nodes"] });
  }

  const createMutation = useMutation({
    mutationFn: (input: CreateNodeInput) => createNode(input, generateRequestId()),
    onSuccess: (node) => {
      success(
        `Nodo «${node.name}» registrado en estado «${NODE_STATE_LABELS[node.state]}». Ejecuta «Probar conexión» e «Inicializar esquema» para activarlo.`,
      );
      setFormMode(null);
      invalidateNodes();
    },
    onError: (err) => {
      const { message, code } = describeApiError(err);
      notifyError(code ? `[${code}] ${message}` : message);
    },
  });

  const updateMutation = useMutation({
    mutationFn: ({ nodeId, input }: { nodeId: string; input: UpdateNodeInput }) =>
      updateNode(nodeId, input),
    onSuccess: (node) => {
      success(`Nodo «${node.name}» actualizado.`);
      setFormMode(null);
      setEditingNode(null);
      invalidateNodes();
    },
    onError: (err) => {
      const { message, code } = describeApiError(err);
      notifyError(code ? `[${code}] ${message}` : message);
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (nodeId: string) => deleteNode(nodeId, true),
    onSuccess: () => {
      success("Nodo eliminado.");
      invalidateNodes();
    },
    onError: (err) => {
      const { message, code } = describeApiError(err);
      notifyError(code ? `[${code}] ${message}` : message);
    },
  });

  function handleSubmit(input: CreateNodeInput) {
    saveState.markSaving();
    if (formMode === "edit" && editingNode) {
      const updateInput: UpdateNodeInput = { ...input };
      updateMutation.mutate(
        { nodeId: editingNode.id, input: updateInput },
        { onSettled: () => saveState.reset() },
      );
      return;
    }
    createMutation.mutate(input, { onSettled: () => saveState.reset() });
  }

  async function handleDelete(node: StorageNode) {
    if (node.stories_count > 0) {
      notifyError(
        `El nodo «${node.name}» tiene ${node.stories_count} Historia(s) asignada(s). Reasígnalas antes de eliminar el nodo.`,
      );
      return;
    }
    const confirmed = await confirm({
      title: "Eliminar nodo de almacenamiento",
      message: `Se eliminará el registro del nodo «${node.name}» de la Control Database. No contiene Historias asignadas. Esta acción requiere confirmación explícita.`,
      confirmLabel: "Eliminar nodo",
      danger: true,
    });
    if (!confirmed) {
      return;
    }
    deleteMutation.mutate(node.id);
  }

  const nodes = nodesQuery.data?.items ?? [];
  const total = nodesQuery.data?.total ?? 0;

  const columns: Array<Column<StorageNode>> = [
    {
      key: "name",
      header: "Nombre",
      render: (node) => (
        <div className="space-y-1">
          <p className="font-medium text-zinc-900 dark:text-zinc-100">{node.name}</p>
          <p className="text-xs text-zinc-500 dark:text-zinc-400">
            {node.host}:{node.port} · {node.database_name}
          </p>
        </div>
      ),
    },
    {
      key: "provider",
      header: "Proveedor",
      render: (node) => (
        <div className="space-y-1">
          <p>{node.provider}</p>
          <p className="text-xs text-zinc-500 dark:text-zinc-400">{node.service_type}</p>
        </div>
      ),
    },
    {
      key: "state",
      header: "Estado",
      render: (node) => (
        <StatusDot tone={nodeStateTone(node.state)} label={NODE_STATE_LABELS[node.state]} />
      ),
    },
    {
      key: "capacity",
      header: "Capacidad",
      render: (node) => (
        <CapacityBar
          used={node.used_bytes}
          capacity={node.capacity_bytes}
          warningPercent={node.capacity_warning_percent}
        />
      ),
    },
    {
      key: "stories",
      header: "Historias",
      render: (node) => (
        <Badge variant={node.stories_count > 0 ? "info" : "neutral"}>{node.stories_count}</Badge>
      ),
    },
    {
      key: "last_check",
      header: "Última comprobación",
      render: (node) => formatDateTime(node.last_check_at),
    },
    {
      key: "actions",
      header: "Acciones",
      render: (node) => (
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" size="sm" onClick={() => setDetailNode(node)}>
            Detalles
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              setEditingNode(node);
              setFormMode("edit");
            }}
          >
            Editar
          </Button>
          <Button variant="ghost" size="sm" onClick={() => void handleDelete(node)}>
            Eliminar
          </Button>
        </div>
      ),
    },
  ];

  return (
    <div>
      <PageHeader
        title="Nodos de almacenamiento"
        description="Administra las bases de datos PostgreSQL que contienen los datos narrativos. Un nodo no se considera válido hasta superar las comprobaciones de conexión, permisos y compatibilidad."
        actions={
          <>
            <SaveStateIndicator status={saveState.status} detail={saveState.detail} />
            <Button
              onClick={() => {
                setEditingNode(null);
                setFormMode("create");
              }}
            >
              Registrar nodo
            </Button>
          </>
        }
      />

      <div className="mb-4 sm:w-64">
        <label
          htmlFor="nodes-state"
          className="mb-1 block text-sm font-medium text-zinc-700 dark:text-zinc-200"
        >
          Filtrar por estado
        </label>
        <select
          id="nodes-state"
          value={stateFilter}
          onChange={(event) => {
            setStateFilter(event.target.value as "all" | NodeState);
            setOffset(0);
          }}
          className="block w-full rounded-md border-0 bg-white px-3 py-2 text-sm shadow-sm ring-1 ring-inset ring-zinc-300 focus:ring-2 focus:ring-inset focus:ring-zinc-600 dark:bg-zinc-900 dark:ring-zinc-700"
        >
          <option value="all">Todos</option>
          {NODE_STATE_OPTIONS.map((state) => (
            <option key={state} value={state}>
              {NODE_STATE_LABELS[state]}
            </option>
          ))}
        </select>
      </div>

      {nodesQuery.isPending ? <LoadingState label="Cargando nodos…" /> : null}

      {nodesQuery.isError ? (
        <ErrorState
          message={describeApiError(nodesQuery.error).message}
          code={describeApiError(nodesQuery.error).code}
          onRetry={() => void nodesQuery.refetch()}
        />
      ) : null}

      {nodesQuery.isSuccess ? (
        <>
          <Table
            caption="Listado de nodos de almacenamiento"
            columns={columns}
            rows={nodes}
            getRowKey={(node) => node.id}
            emptyState={
              <EmptyState
                title="No hay nodos registrados"
                description="Registra un nodo PostgreSQL para poder guardar Historias. Hasta entonces, no se podrá asignar almacenamiento."
                action={
                  <Button
                    onClick={() => {
                      setEditingNode(null);
                      setFormMode("create");
                    }}
                  >
                    Registrar nodo
                  </Button>
                }
              />
            }
          />
          <Pagination total={total} limit={PAGE_SIZE} offset={offset} onChange={setOffset} />
        </>
      ) : null}

      <Modal
        open={formMode !== null}
        onClose={() => {
          setFormMode(null);
          setEditingNode(null);
        }}
        title={formMode === "edit" ? "Editar nodo" : "Registrar nodo"}
      >
        <NodeForm
          mode={formMode === "edit" ? "edit" : "create"}
          initialNode={editingNode ?? undefined}
          submitting={createMutation.isPending || updateMutation.isPending}
          onSubmit={handleSubmit}
          onCancel={() => {
            setFormMode(null);
            setEditingNode(null);
          }}
        />
      </Modal>

      {detailNode ? (
        <NodeDetailPanel
          node={detailNode}
          onClose={() => setDetailNode(null)}
          onChanged={invalidateNodes}
        />
      ) : null}
    </div>
  );
}
