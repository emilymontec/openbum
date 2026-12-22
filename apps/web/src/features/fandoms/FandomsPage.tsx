import { useState } from "react";
import { Link } from "react-router-dom";

import { Badge } from "@/components/Badge";
import { Button } from "@/components/Button";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { Input } from "@/components/Input";
import { LoadingState } from "@/components/LoadingState";
import { Modal } from "@/components/Modal";
import { PageHeader } from "@/components/PageHeader";
import { Pagination } from "@/components/Pagination";
import { Select } from "@/components/Select";
import { Table } from "@/components/Table";
import type { Column } from "@/components/Table";
import { useConfirm } from "@/hooks/useConfirm";
import { useNotifications } from "@/hooks/useNotifications";
import { describeApiError } from "@/services/apiClient";
import type { DuplicateCandidate, Fandom, FandomStatus } from "@/types/fandom";
import { formatDateTime } from "@/utils/format";

import { useCreateFandom, useFandoms, useMergeFandom } from "./hooks";
import { FandomForm } from "./FandomForm";
import type { FandomFormValues } from "./FandomForm";

const PAGE_SIZE = 20;

function statusBadge(status: FandomStatus) {
  if (status === "active") {
    return <Badge variant="success">Activo</Badge>;
  }
  if (status === "merged") {
    return <Badge variant="neutral">Fusionado</Badge>;
  }
  return <Badge variant="neutral">Archivado</Badge>;
}

/**
 * Repositorio de fandoms (Fase 5): fichas base reutilizables entre
 * Historias, vivas en el nodo de referencia (ADR-0011).
 */
export function FandomsPage() {
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<"all" | FandomStatus>("active");
  const [offset, setOffset] = useState(0);
  const [isFormOpen, setIsFormOpen] = useState(false);
  const [duplicates, setDuplicates] = useState<{
    fandom: Fandom;
    candidates: DuplicateCandidate[];
  } | null>(null);

  const { success, error: notifyError } = useNotifications();
  const createMutation = useCreateFandom();
  const mergeMutation = useMergeFandom(duplicates?.fandom.id ?? "");
  const confirm = useConfirm();

  const fandomsQuery = useFandoms({
    limit: PAGE_SIZE,
    offset,
    q: search.trim() || undefined,
    status: statusFilter === "all" ? undefined : statusFilter,
  });

  const fandoms = fandomsQuery.data?.items ?? [];
  const total = fandomsQuery.data?.total ?? 0;

  async function handleCreate(values: FandomFormValues) {
    try {
      const response = await createMutation.mutateAsync({
        name: values.name,
        description: values.description || null,
        notes: values.notes || null,
      });
      success(`Fandom «${response.fandom.name}» creado.`);
      setIsFormOpen(false);
      setOffset(0);
      if (response.duplicate_candidates.length > 0) {
        setDuplicates({ fandom: response.fandom, candidates: response.duplicate_candidates });
      }
    } catch (err) {
      const { message, code } = describeApiError(err);
      notifyError(code ? `[${code}] ${message}` : message);
    }
  }

  async function handleMerge(duplicateId: string) {
    if (!duplicates) return;
    const confirmed = await confirm({
      title: "Fusionar fandom duplicado",
      message:
        "El duplicado quedará archivado y enlazado al principal; sus personajes, relaciones y fuentes se reasignarán al fandom principal. Esta operación es revisable: nunca se elimina el registro.",
      confirmLabel: "Fusionar",
    });
    if (!confirmed) return;
    try {
      await mergeMutation.mutateAsync(duplicateId);
      success("Fandoms fusionados.");
      setDuplicates(null);
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  const columns: Array<Column<Fandom>> = [
    {
      key: "name",
      header: "Nombre",
      render: (fandom) => (
        <Link
          to={`/fandoms/${fandom.id}`}
          className="font-medium text-zinc-700 hover:underline dark:text-zinc-300"
        >
          {fandom.name}
        </Link>
      ),
    },
    {
      key: "status",
      header: "Estado",
      render: (fandom) => statusBadge(fandom.status),
    },
    {
      key: "description",
      header: "Descripción",
      render: (fandom) => (
        <span className="line-clamp-1 text-zinc-600 dark:text-zinc-400">
          {fandom.description || "—"}
        </span>
      ),
    },
    {
      key: "updated_at",
      header: "Última modificación",
      render: (fandom) => formatDateTime(fandom.updated_at),
    },
    {
      key: "actions",
      header: "Acciones",
      render: (fandom) => (
        <Link
          to={`/fandoms/${fandom.id}`}
          className="rounded-md px-2 py-1 text-xs font-medium text-zinc-700 hover:bg-zinc-100 dark:text-zinc-300 dark:hover:bg-zinc-900"
        >
          Ver detalle
        </Link>
      ),
    },
  ];

  return (
    <div>
      <PageHeader
        title="Fandoms"
        description="Repositorio reutilizable de fichas base: personajes, relaciones canónicas y fuentes, independientes de cualquier Historia."
        actions={<Button onClick={() => setIsFormOpen(true)}>Crear fandom</Button>}
      />

      <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-end">
        <div className="flex-1">
          <label
            htmlFor="fandoms-search"
            className="mb-1 block text-sm font-medium text-zinc-700 dark:text-zinc-200"
          >
            Buscar por nombre
          </label>
          <Input
            id="fandoms-search"
            type="search"
            value={search}
            onChange={(event) => {
              setSearch(event.target.value);
              setOffset(0);
            }}
            placeholder="Nombre del fandom"
          />
        </div>
        <div className="sm:w-56">
          <label
            htmlFor="fandoms-status"
            className="mb-1 block text-sm font-medium text-zinc-700 dark:text-zinc-200"
          >
            Estado
          </label>
          <Select
            id="fandoms-status"
            value={statusFilter}
            onChange={(event) => {
              setStatusFilter(event.target.value as "all" | FandomStatus);
              setOffset(0);
            }}
          >
            <option value="all">Todos</option>
            <option value="active">Activos</option>
            <option value="archived">Archivados</option>
            <option value="merged">Fusionados</option>
          </Select>
        </div>
      </div>

      {fandomsQuery.isPending ? <LoadingState label="Cargando fandoms…" /> : null}

      {fandomsQuery.isError ? (
        <ErrorState
          message={describeApiError(fandomsQuery.error).message}
          code={describeApiError(fandomsQuery.error).code}
          onRetry={() => void fandomsQuery.refetch()}
        />
      ) : null}

      {fandomsQuery.isSuccess ? (
        <>
          <Table
            caption="Listado de fandoms"
            columns={columns}
            rows={fandoms}
            getRowKey={(fandom) => fandom.id}
            emptyState={
              <EmptyState
                title="No hay fandoms que mostrar"
                description="Crea un fandom para empezar a construir su repositorio de personajes y relaciones canónicas."
                action={<Button onClick={() => setIsFormOpen(true)}>Crear fandom</Button>}
              />
            }
          />
          <Pagination total={total} limit={PAGE_SIZE} offset={offset} onChange={setOffset} />
        </>
      ) : null}

      <Modal open={isFormOpen} onClose={() => setIsFormOpen(false)} title="Crear fandom">
        <FandomForm
          submitting={createMutation.isPending}
          onSubmit={(values) => void handleCreate(values)}
          onCancel={() => setIsFormOpen(false)}
        />
      </Modal>

      <Modal
        open={Boolean(duplicates)}
        onClose={() => setDuplicates(null)}
        title="Posibles duplicados detectados"
      >
        {duplicates ? (
          <div className="space-y-4">
            <p className="text-sm text-zinc-600 dark:text-zinc-400">
              «{duplicates.fandom.name}» se parece a los siguientes fandoms ya existentes (por
              nombre). Puedes fusionarlos ahora o dejarlos como están: nunca se fusiona nada
              automáticamente.
            </p>
            <ul className="space-y-2">
              {duplicates.candidates.map((candidate) => (
                <li
                  key={candidate.entry_id}
                  className="flex items-center justify-between gap-3 rounded-lg border border-zinc-200 p-3 dark:border-zinc-800"
                >
                  <div>
                    <p className="font-medium text-zinc-900 dark:text-zinc-50">{candidate.name}</p>
                    <p className="text-xs text-zinc-500 dark:text-zinc-400">
                      Similitud: {Math.round(candidate.similarity * 100)}%
                    </p>
                  </div>
                  <Button
                    size="sm"
                    variant="secondary"
                    loading={mergeMutation.isPending}
                    onClick={() => void handleMerge(candidate.entry_id)}
                  >
                    Fusionar
                  </Button>
                </li>
              ))}
            </ul>
            <div className="flex justify-end">
              <Button variant="ghost" onClick={() => setDuplicates(null)}>
                Dejar como están
              </Button>
            </div>
          </div>
        ) : null}
      </Modal>
    </div>
  );
}
