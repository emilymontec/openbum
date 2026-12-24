import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { Badge } from "@/components/Badge";
import { Button } from "@/components/Button";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { LoadingState } from "@/components/LoadingState";
import { Modal } from "@/components/Modal";
import { PageHeader } from "@/components/PageHeader";
import { Tabs } from "@/components/Tabs";
import { AttachmentsPanel } from "@/features/attachments/AttachmentsPanel";
import { useConfirm } from "@/hooks/useConfirm";
import { useNotifications } from "@/hooks/useNotifications";
import { describeApiError } from "@/services/apiClient";
import type { DuplicateCandidate, FandomCharacter, FandomStatus } from "@/types/fandom";
import { formatDateTime } from "@/utils/format";

import { FandomCharacterForm } from "./FandomCharacterForm";
import type { FandomCharacterFormValues } from "./FandomCharacterForm";
import { FandomForm } from "./FandomForm";
import type { FandomFormValues } from "./FandomForm";
import { FandomRelationshipForm } from "./FandomRelationshipForm";
import type { FandomRelationshipFormValues } from "./FandomRelationshipForm";
import { FandomSourceForm } from "./FandomSourceForm";
import type { FandomSourceFormValues } from "./FandomSourceForm";
import {
  useArchiveFandom,
  useArchiveFandomCharacter,
  useCreateFandomCharacter,
  useCreateFandomRelationship,
  useCreateFandomSource,
  useDeleteFandom,
  useDiscardFandomCharacterSuggestion,
  useFandom,
  useFandomCharacters,
  useFandomRelationships,
  useFandomSources,
  useMergeFandomCharacter,
  useRestoreFandom,
  useStoriesUsingFandom,
  useUpdateFandom,
} from "./hooks";

type TabKey = "info" | "sources" | "characters" | "relationships" | "attachments" | "stories";

const TABS: Array<{ key: TabKey; label: string }> = [
  { key: "info", label: "Información" },
  { key: "sources", label: "Fuentes" },
  { key: "characters", label: "Personajes" },
  { key: "relationships", label: "Relaciones" },
  { key: "attachments", label: "Archivos y referencias" },
  { key: "stories", label: "Historias asociadas" },
];

function isAiOrigin(origin: FandomCharacter["origin"]) {
  return origin === "ai_suggested" || origin === "ai_inferred";
}

function statusBadge(status: FandomStatus) {
  if (status === "active") return <Badge variant="success">Activo</Badge>;
  if (status === "merged") return <Badge variant="neutral">Fusionado</Badge>;
  return <Badge variant="neutral">Archivado</Badge>;
}

function characterStatusBadge(status: FandomStatus) {
  if (status === "active") return <Badge variant="success">Activo</Badge>;
  if (status === "merged") return <Badge variant="neutral">Fusionado</Badge>;
  return <Badge variant="neutral">Archivado</Badge>;
}

export function FandomDetailPage() {
  const { fandomId } = useParams<{ fandomId: string }>();
  const [tab, setTab] = useState<TabKey>("info");

  const navigate = useNavigate();
  const fandomQuery = useFandom(fandomId);
  const updateMutation = useUpdateFandom(fandomId ?? "");
  const archiveMutation = useArchiveFandom();
  const restoreMutation = useRestoreFandom();
  const deleteMutation = useDeleteFandom();
  const confirm = useConfirm();
  const { success, error: notifyError } = useNotifications();

  async function handleUpdate(values: FandomFormValues) {
    try {
      await updateMutation.mutateAsync({
        name: values.name,
        description: values.description || null,
        notes: values.notes || null,
      });
      success("Fandom actualizado.");
    } catch (err) {
      const { message, code } = describeApiError(err);
      notifyError(code ? `[${code}] ${message}` : message);
    }
  }

  async function handleArchive() {
    if (!fandomId) return;
    const confirmed = await confirm({
      title: "Archivar fandom",
      message:
        "El fandom se archivará pero se conservará junto con sus fichas y fuentes. Podrás restaurarlo más tarde.",
      confirmLabel: "Archivar",
    });
    if (!confirmed) return;
    try {
      await archiveMutation.mutateAsync(fandomId);
      success("Fandom archivado.");
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  async function handleRestore() {
    if (!fandomId) return;
    try {
      await restoreMutation.mutateAsync(fandomId);
      success("Fandom restaurado.");
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  async function handleDelete() {
    if (!fandomId) return;
    const confirmed = await confirm({
      title: "Eliminar fandom definitivamente",
      message:
        "Esta operación es irreversible y solo se permite si ninguna Historia usa este fandom. Si alguna Historia lo usa, la eliminación se rechazará.",
      confirmLabel: "Eliminar definitivamente",
    });
    if (!confirmed) return;
    try {
      await deleteMutation.mutateAsync(fandomId);
      success("Fandom eliminado.");
      navigate("/fandoms");
    } catch (err) {
      const { message, code } = describeApiError(err);
      notifyError(code ? `[${code}] ${message}` : message);
    }
  }

  if (fandomQuery.isPending) {
    return <LoadingState label="Cargando fandom…" />;
  }

  if (fandomQuery.isError) {
    return (
      <div>
        <PageHeader title="Detalle del fandom" />
        <ErrorState
          message={describeApiError(fandomQuery.error).message}
          code={describeApiError(fandomQuery.error).code}
          onRetry={() => void fandomQuery.refetch()}
        />
      </div>
    );
  }

  const fandom = fandomQuery.data;
  if (!fandom) {
    return <ErrorState title="Fandom no encontrado" message="No se pudo cargar el fandom." />;
  }

  return (
    <div>
      <PageHeader
        title={fandom.name}
        description={fandom.description ?? "Sin descripción."}
        actions={
          <>
            {statusBadge(fandom.status)}
            {fandom.status === "active" ? (
              <Button variant="secondary" loading={archiveMutation.isPending} onClick={() => void handleArchive()}>
                Archivar
              </Button>
            ) : fandom.status === "archived" ? (
              <Button variant="secondary" loading={restoreMutation.isPending} onClick={() => void handleRestore()}>
                Restaurar
              </Button>
            ) : null}
            <Button variant="danger" loading={deleteMutation.isPending} onClick={() => void handleDelete()}>
              Eliminar
            </Button>
            <Link
              to="/fandoms"
              className="rounded-md px-3 py-2 text-sm font-medium text-zinc-700 hover:bg-zinc-50 dark:text-zinc-400 dark:hover:bg-zinc-950"
            >
              Volver al listado
            </Link>
          </>
        }
      />

      <Tabs aria-label="Secciones del fandom" items={TABS} value={tab} onChange={setTab} />

      {tab === "info" ? (
        <section className="max-w-2xl space-y-4 rounded-lg border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900">
          <dl className="grid grid-cols-2 gap-3 text-sm">
            <div>
              <dt className="text-xs uppercase tracking-wide text-zinc-500 dark:text-zinc-400">
                Creado
              </dt>
              <dd className="mt-1 text-zinc-800 dark:text-zinc-100">
                {formatDateTime(fandom.created_at)}
              </dd>
            </div>
            <div>
              <dt className="text-xs uppercase tracking-wide text-zinc-500 dark:text-zinc-400">
                Última modificación
              </dt>
              <dd className="mt-1 text-zinc-800 dark:text-zinc-100">
                {formatDateTime(fandom.updated_at)}
              </dd>
            </div>
          </dl>
          <FandomForm
            initialValues={{
              name: fandom.name,
              description: fandom.description ?? "",
              notes: fandom.notes ?? "",
            }}
            submitLabel="Guardar cambios"
            submitting={updateMutation.isPending}
            onSubmit={(values) => void handleUpdate(values)}
          />
        </section>
      ) : null}

      {tab === "sources" ? <FandomSourcesSection fandomId={fandom.id} /> : null}
      {tab === "characters" ? <FandomCharactersSection fandomId={fandom.id} /> : null}
      {tab === "relationships" ? <FandomRelationshipsSection fandomId={fandom.id} /> : null}
      {tab === "attachments" ? (
        <AttachmentsPanel scope={{ fandomId: fandom.id }} />
      ) : null}
      {tab === "stories" ? <FandomStoriesSection fandomId={fandom.id} /> : null}
    </div>
  );
}

function FandomStoriesSection({ fandomId }: { fandomId: string }) {
  const storiesQuery = useStoriesUsingFandom(fandomId);

  if (storiesQuery.isPending) {
    return <LoadingState label="Cargando Historias asociadas…" />;
  }
  if (storiesQuery.isError) {
    return (
      <ErrorState
        message={describeApiError(storiesQuery.error).message}
        onRetry={() => void storiesQuery.refetch()}
      />
    );
  }

  const stories = storiesQuery.data ?? [];

  return (
    <section className="space-y-4">
      <p className="text-sm text-zinc-600 dark:text-zinc-400">
        Historias que tienen este fandom asociado. Se consulta cada nodo de almacenamiento activo,
        ya que todavía no existe un índice central de asignaciones (ver Fase 4.5).
      </p>
      {stories.length === 0 ? (
        <EmptyState
          title="Ninguna Historia usa este fandom"
          description="Este fandom puede eliminarse de forma definitiva si ya no lo necesitas."
        />
      ) : (
        <ul className="space-y-2">
          {stories.map((story) => (
            <li
              key={story.story_fandom_id}
              className="flex items-center justify-between rounded-lg border border-zinc-200 bg-white p-4 text-sm dark:border-zinc-800 dark:bg-zinc-900"
            >
              <Link
                to={`/stories/${story.story_id}`}
                className="font-medium text-zinc-800 hover:underline dark:text-zinc-100"
              >
                {story.story_title}
              </Link>
              <span className="text-xs text-zinc-500 dark:text-zinc-400">
                Asociado: {formatDateTime(story.linked_at)}
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function FandomSourcesSection({ fandomId }: { fandomId: string }) {
  const [isFormOpen, setIsFormOpen] = useState(false);
  const sourcesQuery = useFandomSources(fandomId);
  const createMutation = useCreateFandomSource(fandomId);
  const { success, error: notifyError } = useNotifications();

  async function handleCreate(values: FandomSourceFormValues) {
    try {
      await createMutation.mutateAsync({
        source_type: values.source_type,
        location: values.location || null,
        notes: values.notes || null,
      });
      success("Fuente añadida.");
      setIsFormOpen(false);
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  if (sourcesQuery.isPending) {
    return <LoadingState label="Cargando fuentes…" />;
  }
  if (sourcesQuery.isError) {
    return (
      <ErrorState
        message={describeApiError(sourcesQuery.error).message}
        onRetry={() => void sourcesQuery.refetch()}
      />
    );
  }

  const sources = sourcesQuery.data ?? [];

  return (
    <section className="space-y-4">
      <div className="flex justify-end">
        <Button onClick={() => setIsFormOpen(true)}>Añadir fuente</Button>
      </div>
      {sources.length === 0 ? (
        <EmptyState
          title="Sin fuentes registradas"
          description="Registra dónde procede la información de este fandom (obra, wiki, documento)."
        />
      ) : (
        <ul className="space-y-2">
          {sources.map((source) => (
            <li
              key={source.id}
              className="rounded-lg border border-zinc-200 bg-white p-4 text-sm dark:border-zinc-800 dark:bg-zinc-900"
            >
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="neutral">{source.source_type}</Badge>
                {source.location ? (
                  <span className="font-medium text-zinc-800 dark:text-zinc-100">
                    {source.location}
                  </span>
                ) : null}
              </div>
              {source.notes ? (
                <p className="mt-2 text-zinc-600 dark:text-zinc-400">{source.notes}</p>
              ) : null}
            </li>
          ))}
        </ul>
      )}
      <Modal open={isFormOpen} onClose={() => setIsFormOpen(false)} title="Añadir fuente">
        <FandomSourceForm
          submitting={createMutation.isPending}
          onSubmit={(values) => void handleCreate(values)}
          onCancel={() => setIsFormOpen(false)}
        />
      </Modal>
    </section>
  );
}

function FandomCharactersSection({ fandomId }: { fandomId: string }) {
  const [isFormOpen, setIsFormOpen] = useState(false);
  const [duplicates, setDuplicates] = useState<{
    character: FandomCharacter;
    candidates: DuplicateCandidate[];
  } | null>(null);

  const charactersQuery = useFandomCharacters(fandomId, { status: "active", limit: 100 });
  const createMutation = useCreateFandomCharacter(fandomId);
  const archiveMutation = useArchiveFandomCharacter();
  const mergeMutation = useMergeFandomCharacter();
  const discardMutation = useDiscardFandomCharacterSuggestion();
  const confirm = useConfirm();
  const { success, error: notifyError } = useNotifications();

  async function handleCreate(values: FandomCharacterFormValues) {
    try {
      const response = await createMutation.mutateAsync({
        name: values.name,
        aliases: values.aliases,
        profile: values.profile,
        notes: values.notes || null,
        origin: values.origin,
      });
      success(`Personaje «${response.character.name}» creado.`);
      setIsFormOpen(false);
      if (response.duplicate_candidates.length > 0) {
        setDuplicates({ character: response.character, candidates: response.duplicate_candidates });
      }
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  async function handleArchive(character: FandomCharacter) {
    const confirmed = await confirm({
      title: "Archivar personaje",
      message: `«${character.name}» se archivará. Las adaptaciones que lo referencian en alguna Historia conservarán sus datos locales.`,
      confirmLabel: "Archivar",
    });
    if (!confirmed) return;
    try {
      await archiveMutation.mutateAsync(character.id);
      success("Personaje archivado.");
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  async function handleDiscard(character: FandomCharacter) {
    const confirmed = await confirm({
      title: "Descartar sugerencia",
      message: `«${character.name}» fue sugerido por IA y no ha sido confirmado. Se marcará como descartado (distinto de archivar datos ya confirmados por ti).`,
      confirmLabel: "Descartar sugerencia",
    });
    if (!confirmed) return;
    try {
      await discardMutation.mutateAsync({ characterId: character.id });
      success("Sugerencia descartada.");
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  async function handleMerge(duplicateId: string) {
    if (!duplicates) return;
    const confirmed = await confirm({
      title: "Fusionar personaje duplicado",
      message:
        "El duplicado quedará archivado y enlazado al principal; sus alias se añadirán al personaje principal. Esta operación es revisable: nunca se elimina el registro.",
      confirmLabel: "Fusionar",
    });
    if (!confirmed) return;
    try {
      await mergeMutation.mutateAsync({ characterId: duplicates.character.id, duplicateId });
      success("Personajes fusionados.");
      setDuplicates(null);
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  if (charactersQuery.isPending) {
    return <LoadingState label="Cargando personajes…" />;
  }
  if (charactersQuery.isError) {
    return (
      <ErrorState
        message={describeApiError(charactersQuery.error).message}
        onRetry={() => void charactersQuery.refetch()}
      />
    );
  }

  const characters = charactersQuery.data?.items ?? [];

  return (
    <section className="space-y-4">
      <div className="flex justify-end">
        <Button onClick={() => setIsFormOpen(true)}>Crear personaje</Button>
      </div>

      {characters.length === 0 ? (
        <EmptyState
          title="Sin personajes en este fandom"
          description="Crea la primera ficha base de personaje para empezar a construir el repositorio canónico."
          action={<Button onClick={() => setIsFormOpen(true)}>Crear personaje</Button>}
        />
      ) : (
        <ul className="grid gap-3 sm:grid-cols-2">
          {characters.map((character) => (
            <li
              key={character.id}
              className="space-y-2 rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900"
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <p className="font-medium text-zinc-900 dark:text-zinc-50">{character.name}</p>
                  {character.aliases.length > 0 ? (
                    <p className="text-xs text-zinc-500 dark:text-zinc-400">
                      {character.aliases.join(" · ")}
                    </p>
                  ) : null}
                </div>
                {characterStatusBadge(character.status)}
              </div>
              {character.notes ? (
                <p className="text-sm text-zinc-600 dark:text-zinc-400">{character.notes}</p>
              ) : null}
              <div className="flex justify-end gap-2">
                {isAiOrigin(character.origin) ? (
                  <Button
                    variant="ghost"
                    size="sm"
                    loading={discardMutation.isPending}
                    onClick={() => void handleDiscard(character)}
                  >
                    Descartar sugerencia
                  </Button>
                ) : null}
                <Button variant="ghost" size="sm" onClick={() => void handleArchive(character)}>
                  Archivar
                </Button>
              </div>
            </li>
          ))}
        </ul>
      )}

      <Modal open={isFormOpen} onClose={() => setIsFormOpen(false)} title="Crear personaje base" size="lg">
        <FandomCharacterForm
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
              «{duplicates.character.name}» se parece a los siguientes personajes ya existentes
              (por nombre o alias). Puedes fusionarlos ahora o dejarlos como están: nunca se
              fusiona nada automáticamente.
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
    </section>
  );
}

function FandomRelationshipsSection({ fandomId }: { fandomId: string }) {
  const [isFormOpen, setIsFormOpen] = useState(false);
  const charactersQuery = useFandomCharacters(fandomId, { status: "active", limit: 200 });
  const relationshipsQuery = useFandomRelationships(fandomId);
  const createMutation = useCreateFandomRelationship(fandomId);
  const { success, error: notifyError } = useNotifications();

  const characters = charactersQuery.data?.items ?? [];
  const characterName = (id: string) => characters.find((c) => c.id === id)?.name ?? id;

  async function handleCreate(values: FandomRelationshipFormValues) {
    try {
      await createMutation.mutateAsync({
        from_character_id: values.from_character_id,
        to_character_id: values.to_character_id,
        kind: values.kind,
        confirmation_state: values.confirmation_state,
        notes: values.notes || null,
      });
      success("Relación registrada.");
      setIsFormOpen(false);
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  if (relationshipsQuery.isPending || charactersQuery.isPending) {
    return <LoadingState label="Cargando relaciones…" />;
  }
  if (relationshipsQuery.isError) {
    return (
      <ErrorState
        message={describeApiError(relationshipsQuery.error).message}
        onRetry={() => void relationshipsQuery.refetch()}
      />
    );
  }

  const relationships = relationshipsQuery.data ?? [];

  return (
    <section className="space-y-4">
      <div className="flex justify-end">
        <Button onClick={() => setIsFormOpen(true)}>Añadir relación</Button>
      </div>

      {relationships.length === 0 ? (
        <EmptyState
          title="Sin relaciones registradas"
          description="Registra las relaciones canónicas entre los personajes base de este fandom."
        />
      ) : (
        <ul className="space-y-2">
          {relationships.map((relationship) => (
            <li
              key={relationship.id}
              className="rounded-lg border border-zinc-200 bg-white p-4 text-sm dark:border-zinc-800 dark:bg-zinc-900"
            >
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-medium text-zinc-900 dark:text-zinc-50">
                  {characterName(relationship.from_character_id)}
                </span>
                <span className="text-zinc-500 dark:text-zinc-400">— {relationship.kind} →</span>
                <span className="font-medium text-zinc-900 dark:text-zinc-50">
                  {characterName(relationship.to_character_id)}
                </span>
                <Badge
                  variant={
                    relationship.confirmation_state === "canon"
                      ? "success"
                      : relationship.confirmation_state === "fanon"
                        ? "warning"
                        : "neutral"
                  }
                >
                  {relationship.confirmation_state}
                </Badge>
              </div>
              {relationship.notes ? (
                <p className="mt-2 text-zinc-600 dark:text-zinc-400">{relationship.notes}</p>
              ) : null}
            </li>
          ))}
        </ul>
      )}

      <Modal open={isFormOpen} onClose={() => setIsFormOpen(false)} title="Añadir relación">
        <FandomRelationshipForm
          characters={characters}
          submitting={createMutation.isPending}
          onSubmit={(values) => void handleCreate(values)}
          onCancel={() => setIsFormOpen(false)}
        />
      </Modal>
    </section>
  );
}
