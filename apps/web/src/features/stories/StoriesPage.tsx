import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";

import { Badge } from "@/components/Badge";
import { Button } from "@/components/Button";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { Input } from "@/components/Input";
import { LoadingState } from "@/components/LoadingState";
import { Modal } from "@/components/Modal";
import { PageHeader } from "@/components/PageHeader";
import { Pagination } from "@/components/Pagination";
import { SaveStateIndicator } from "@/components/SaveStateIndicator";
import { Select } from "@/components/Select";
import { Table } from "@/components/Table";
import type { Column } from "@/components/Table";
import { useConfirm } from "@/hooks/useConfirm";
import { useNotifications } from "@/hooks/useNotifications";
import { useSaveState } from "@/hooks/useSaveState";
import { describeApiError, generateRequestId } from "@/services/apiClient";
import { listNodes } from "@/services/nodesApi";
import type { Story, StoryStatus } from "@/types/story";
import { formatDateTime } from "@/utils/format";

import {
  useArchiveStory,
  useCreateStory,
  useDeleteStory,
  useRestoreStory,
  useStories,
} from "./hooks";
import { StoryForm } from "./StoryForm";
import type { StoryFormValues } from "./StoryForm";

const PAGE_SIZE = 20;

function statusBadge(status: StoryStatus) {
  return status === "active" ? (
    <Badge variant="success">Activa</Badge>
  ) : (
    <Badge variant="neutral">Archivada</Badge>
  );
}

export function StoriesPage() {
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<"all" | StoryStatus>("all");
  const [offset, setOffset] = useState(0);
  const [isFormOpen, setIsFormOpen] = useState(false);

  const confirm = useConfirm();
  const { success, error: notifyError } = useNotifications();
  const saveState = useSaveState();

  const storiesQuery = useStories({
    limit: PAGE_SIZE,
    offset,
    q: search.trim() || undefined,
    status: statusFilter === "all" ? undefined : statusFilter,
  });
  const nodesQuery = useQuery({
    queryKey: ["nodes", "list", { limit: 200 }],
    queryFn: () => listNodes({ limit: 200 }),
  });

  const createMutation = useCreateStory();
  const archiveMutation = useArchiveStory();
  const restoreMutation = useRestoreStory();
  const deleteMutation = useDeleteStory();

  const stories = storiesQuery.data?.items ?? [];
  const total = storiesQuery.data?.total ?? 0;

  async function handleCreate(values: StoryFormValues) {
    try {
      const response = await createMutation.mutateAsync({
        input: {
          title: values.title,
          description: values.description || null,
          language: values.language,
          node_id: values.node_id || null,
        },
        idempotencyKey: generateRequestId(),
      });
      saveState.markConfirmed(response.persistence);
      if (response.persistence?.confirmed) {
        success(`Historia «${response.story.title}» creada y guardada en el nodo asignado.`);
      } else {
        notifyError(
          "La Historia se creó, pero el servidor no confirmó su persistencia. No se puede garantizar que esté guardada.",
        );
      }
      setIsFormOpen(false);
      setOffset(0);
    } catch (err) {
      saveState.markError(err);
      const { message, code } = describeApiError(err);
      notifyError(code ? `[${code}] ${message}` : message);
    }
  }

  async function handleArchive(story: Story) {
    try {
      await archiveMutation.mutateAsync(story.id);
      success(`Historia «${story.title}» archivada.`);
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  async function handleRestore(story: Story) {
    try {
      await restoreMutation.mutateAsync(story.id);
      success(`Historia «${story.title}» restaurada.`);
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  async function handleDelete(story: Story) {
    const confirmed = await confirm({
      title: "Eliminar Historia",
      message:
        `Se eliminará la Historia «${story.title}» y sus datos narrativos del nodo asignado. ` +
        "Las copias de seguridad ya creadas se conservan y permiten restaurar el contenido desde " +
        "«Copias de seguridad». Esta acción no se puede deshacer desde la interfaz.",
      confirmLabel: "Eliminar definitivamente",
      danger: true,
    });
    if (!confirmed) {
      return;
    }
    try {
      await deleteMutation.mutateAsync(story.id);
      success(`Historia «${story.title}» eliminada.`);
    } catch (err) {
      const { message, code } = describeApiError(err);
      notifyError(code ? `[${code}] ${message}` : message);
    }
  }

  const columns: Array<Column<Story>> = [
    {
      key: "title",
      header: "Título",
      render: (story) => (
        <Link
          to={`/stories/${story.id}`}
          className="font-medium text-zinc-700 hover:underline dark:text-zinc-400"
        >
          {story.title}
        </Link>
      ),
    },
    {
      key: "status",
      header: "Estado",
      render: (story) => statusBadge(story.status),
    },
    {
      key: "language",
      header: "Idioma",
      render: (story) => story.language,
    },
    {
      key: "version",
      header: "Versión",
      render: (story) => `v${story.version}`,
    },
    {
      key: "updated_at",
      header: "Última modificación",
      render: (story) => formatDateTime(story.updated_at),
    },
    {
      key: "actions",
      header: "Acciones",
      render: (story) => (
        <div className="flex flex-wrap gap-2">
          <Link
            to={`/stories/${story.id}`}
            className="rounded-md px-2 py-1 text-xs font-medium text-zinc-700 hover:bg-zinc-50 dark:text-zinc-400 dark:hover:bg-zinc-950"
          >
            Ver detalle
          </Link>
          {story.status === "active" ? (
            <Button variant="ghost" size="sm" onClick={() => void handleArchive(story)}>
              Archivar
            </Button>
          ) : (
            <Button variant="ghost" size="sm" onClick={() => void handleRestore(story)}>
              Restaurar
            </Button>
          )}
          <Button variant="ghost" size="sm" onClick={() => void handleDelete(story)}>
            Eliminar
          </Button>
        </div>
      ),
    },
  ];

  return (
    <div>
      <PageHeader
        title="Historias"
        description="Cada Historia es un universo alternativo independiente. La asignación de almacenamiento la gestiona el sistema Multi-DB."
        actions={
          <>
            <SaveStateIndicator status={saveState.status} detail={saveState.detail} />
            <Button onClick={() => setIsFormOpen(true)}>Crear Historia</Button>
          </>
        }
      />

      <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-end">
        <div className="flex-1">
          <label
            htmlFor="stories-search"
            className="mb-1 block text-sm font-medium text-zinc-700 dark:text-zinc-200"
          >
            Buscar por título
          </label>
          <Input
            id="stories-search"
            type="search"
            value={search}
            onChange={(event) => {
              setSearch(event.target.value);
              setOffset(0);
            }}
            placeholder="Título de la Historia"
          />
        </div>
        <div className="sm:w-56">
          <label
            htmlFor="stories-status"
            className="mb-1 block text-sm font-medium text-zinc-700 dark:text-zinc-200"
          >
            Estado
          </label>
          <Select
            id="stories-status"
            value={statusFilter}
            onChange={(event) => {
              setStatusFilter(event.target.value as "all" | StoryStatus);
              setOffset(0);
            }}
          >
            <option value="all">Todas</option>
            <option value="active">Activas</option>
            <option value="archived">Archivadas</option>
          </Select>
        </div>
      </div>

      {storiesQuery.isPending ? <LoadingState label="Cargando Historias…" /> : null}

      {storiesQuery.isError ? (
        <ErrorState
          message={describeApiError(storiesQuery.error).message}
          code={describeApiError(storiesQuery.error).code}
          onRetry={() => void storiesQuery.refetch()}
        />
      ) : null}

      {storiesQuery.isSuccess ? (
        <>
          <Table
            caption="Listado de Historias"
            columns={columns}
            rows={stories}
            getRowKey={(story) => story.id}
            emptyState={
              <EmptyState
                title="No hay Historias que mostrar"
                description="Crea una Historia para empezar o ajusta los filtros de búsqueda."
                action={<Button onClick={() => setIsFormOpen(true)}>Crear Historia</Button>}
              />
            }
          />
          <Pagination total={total} limit={PAGE_SIZE} offset={offset} onChange={setOffset} />
        </>
      ) : null}

      <Modal
        open={isFormOpen}
        onClose={() => setIsFormOpen(false)}
        title="Crear Historia"
      >
        <StoryForm
          nodes={nodesQuery.data?.items ?? []}
          submitting={createMutation.isPending}
          onSubmit={(values) => void handleCreate(values)}
          onCancel={() => setIsFormOpen(false)}
        />
      </Modal>
    </div>
  );
}
