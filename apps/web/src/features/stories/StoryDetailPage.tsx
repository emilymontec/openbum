import { useEffect, useId, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { Badge } from "@/components/Badge";
import { Button } from "@/components/Button";
import { CodeBlock } from "@/components/CodeBlock";
import { ErrorState } from "@/components/ErrorState";
import { FormField } from "@/components/FormField";
import { Input } from "@/components/Input";
import { LoadingState } from "@/components/LoadingState";
import { Notice } from "@/components/Notice";
import { PageHeader } from "@/components/PageHeader";
import { SaveStateIndicator } from "@/components/SaveStateIndicator";
import { Select } from "@/components/Select";
import { Tabs } from "@/components/Tabs";
import { Textarea } from "@/components/Textarea";
import { AttachmentsPanel } from "@/features/attachments/AttachmentsPanel";
import { ConversationsPanel } from "@/features/conversations/ConversationsPanel";
import { StoryMemorySection } from "@/features/memory/StoryMemorySection";
import { useNotifications } from "@/hooks/useNotifications";
import { useSaveState } from "@/hooks/useSaveState";
import { describeApiError } from "@/services/apiClient";
import { formatDateTime } from "@/utils/format";

import {
  useActiveStory,
  useSetActiveStory,
  useStory,
  useStoryAssignment,
  useUpdateStory,
} from "./hooks";
import { StoryActivity } from "./StoryActivity";
import { StoryCharactersSection } from "./StoryCharactersSection";
import { StoryDataSection } from "./StoryDataSection";
import { StoryFandomsSection } from "./StoryFandomsSection";
import { StoryManuscriptSection } from "./StoryManuscriptSection";
import { StorySettingsForm } from "./StorySettingsForm";

const LANGUAGE_OPTIONS = ["es", "en", "fr", "de", "pt"];

type TabKey =
  | "info"
  | "conversations"
  | "fandoms"
  | "characters"
  | "memory"
  | "manuscript"
  | "attachments"
  | "settings"
  | "data"
  | "activity";

const TABS: Array<{ key: TabKey; label: string }> = [
  { key: "info", label: "Información general" },
  { key: "conversations", label: "Conversaciones" },
  { key: "fandoms", label: "Fandoms" },
  { key: "characters", label: "Personajes" },
  { key: "memory", label: "Memoria" },
  { key: "manuscript", label: "Manuscrito" },
  { key: "attachments", label: "Archivos y referencias" },
  { key: "settings", label: "Ajustes" },
  { key: "data", label: "Datos y privacidad" },
  { key: "activity", label: "Actividad reciente" },
];

export function StoryDetailPage() {
  const { storyId } = useParams<{ storyId: string }>();
  const storyQuery = useStory(storyId);
  const assignmentQuery = useStoryAssignment(storyId);
  const activeStoryQuery = useActiveStory();
  const updateMutation = useUpdateStory(storyId ?? "");
  const setActiveMutation = useSetActiveStory();
  const saveState = useSaveState();
  const { success, error: notifyError } = useNotifications();

  const ids = useId();
  const [tab, setTab] = useState<TabKey>("info");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [language, setLanguage] = useState("es");
  const [titleError, setTitleError] = useState<string | undefined>(undefined);

  useEffect(() => {
    if (storyQuery.data) {
      setTitle(storyQuery.data.title);
      setDescription(storyQuery.data.description ?? "");
      setLanguage(storyQuery.data.language);
    }
  }, [storyQuery.data]);

  async function handleSave() {
    const story = storyQuery.data;
    if (!story) {
      return;
    }
    if (title.trim() === "") {
      setTitleError("El título es obligatorio.");
      return;
    }
    setTitleError(undefined);
    saveState.markSaving();
    try {
      const response = await updateMutation.mutateAsync({
        title: title.trim(),
        description: description.trim() || null,
        language,
        version: story.version,
      });
      saveState.markConfirmed(response.persistence);
      if (response.persistence?.confirmed) {
        success("Cambios guardados y confirmados por el servidor.");
      } else {
        notifyError(
          "El servidor no confirmó la persistencia de los cambios. No se puede afirmar que estén guardados.",
        );
      }
    } catch (err) {
      saveState.markError(err);
      const { message, code } = describeApiError(err);
      notifyError(code ? `[${code}] ${message}` : message);
    }
  }

  async function handleToggleActive(isActive: boolean) {
    try {
      await setActiveMutation.mutateAsync({ story_id: isActive ? null : (storyId ?? null) });
      success(isActive ? "La Historia ya no está activa." : "Historia definida como activa.");
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  if (storyQuery.isPending) {
    return <LoadingState label="Cargando la Historia…" />;
  }

  if (storyQuery.isError) {
    const { message, code } = describeApiError(storyQuery.error);
    return (
      <div>
        <PageHeader title="Detalle de la Historia" />
        <ErrorState message={message} code={code} onRetry={() => void storyQuery.refetch()} />
      </div>
    );
  }

  const story = storyQuery.data;
  if (!story) {
    return (
      <ErrorState
        title="Historia no encontrada"
        message="No se pudo cargar la Historia solicitada."
        code="NOT_FOUND"
      />
    );
  }

  const assignment = assignmentQuery.data;
  const isActive = activeStoryQuery.data?.active_story_id === story.id;

  return (
    <div>
      <PageHeader
        title={story.title}
        description={story.description ?? "Sin descripción."}
        actions={
          <>
            <SaveStateIndicator status={saveState.status} detail={saveState.detail} />
            {isActive ? (
              <>
                <Badge variant="success">Historia activa</Badge>
                <Button
                  variant="secondary"
                  loading={setActiveMutation.isPending}
                  onClick={() => void handleToggleActive(true)}
                >
                  Quitar como activa
                </Button>
              </>
            ) : (
              <Button
                variant="secondary"
                loading={setActiveMutation.isPending}
                onClick={() => void handleToggleActive(false)}
              >
                Definir como activa
              </Button>
            )}
            <Link
              to="/stories"
              className="rounded-md px-3 py-2 text-sm font-medium text-zinc-700 hover:bg-zinc-50 dark:text-zinc-400 dark:hover:bg-zinc-950"
            >
              Volver al listado
            </Link>
          </>
        }
      />

      <Tabs aria-label="Secciones de la Historia" items={TABS} value={tab} onChange={setTab} />

      {tab === "info" ? (
        <>
          {!assignmentQuery.isPending && !assignmentQuery.isSuccess ? (
            <Notice variant="warning" role="alert" className="mb-4">
              No se pudo confirmar el nodo de almacenamiento asignado a esta Historia. Los datos
              podrían no estar disponibles hasta recuperar la información de asignación.
            </Notice>
          ) : null}

          <div className="grid gap-6 lg:grid-cols-3">
            <section className="space-y-4 rounded-lg border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900 lg:col-span-2">
              <h2 className="text-lg font-semibold text-zinc-900 dark:text-zinc-50">
                Información general
              </h2>
              <dl className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <dt className="text-xs uppercase tracking-wide text-zinc-500 dark:text-zinc-400">
                    Estado
                  </dt>
                  <dd className="mt-1">
                    {story.status === "active" ? (
                      <Badge variant="success">Activa</Badge>
                    ) : (
                      <Badge variant="neutral">Archivada</Badge>
                    )}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs uppercase tracking-wide text-zinc-500 dark:text-zinc-400">
                    Versión
                  </dt>
                  <dd className="mt-1 text-sm text-zinc-800 dark:text-zinc-100">
                    v{story.version}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs uppercase tracking-wide text-zinc-500 dark:text-zinc-400">
                    Creada
                  </dt>
                  <dd className="mt-1 text-sm text-zinc-800 dark:text-zinc-100">
                    {formatDateTime(story.created_at)}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs uppercase tracking-wide text-zinc-500 dark:text-zinc-400">
                    Última modificación
                  </dt>
                  <dd className="mt-1 text-sm text-zinc-800 dark:text-zinc-100">
                    {formatDateTime(story.updated_at)}
                  </dd>
                </div>
              </dl>
              <CodeBlock label="Identificador" code={story.id} />
            </section>

            <section className="space-y-3 rounded-lg border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900">
              <h2 className="text-lg font-semibold text-zinc-900 dark:text-zinc-50">
                Almacenamiento
              </h2>
              {assignmentQuery.isPending ? (
                <p className="text-sm text-zinc-500 dark:text-zinc-400">Cargando asignación…</p>
              ) : assignment ? (
                <dl className="space-y-3">
                  <div>
                    <dt className="text-xs uppercase tracking-wide text-zinc-500 dark:text-zinc-400">
                      Nodo asignado
                    </dt>
                    <dd className="mt-1 text-sm text-zinc-800 dark:text-zinc-100">
                      {assignment.node_id}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs uppercase tracking-wide text-zinc-500 dark:text-zinc-400">
                      Política de asignación
                    </dt>
                    <dd className="mt-1 text-sm text-zinc-800 dark:text-zinc-100">
                      {assignment.placement_policy}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs uppercase tracking-wide text-zinc-500 dark:text-zinc-400">
                      Motivo
                    </dt>
                    <dd className="mt-1 text-sm text-zinc-800 dark:text-zinc-100">
                      {assignment.placement_reason}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs uppercase tracking-wide text-zinc-500 dark:text-zinc-400">
                      Asignada
                    </dt>
                    <dd className="mt-1 text-sm text-zinc-800 dark:text-zinc-100">
                      {formatDateTime(assignment.assigned_at)}
                    </dd>
                  </div>
                </dl>
              ) : (
                <p className="text-sm text-zinc-500 dark:text-zinc-400">
                  Sin información de asignación disponible.
                </p>
              )}
            </section>
          </div>

          <section className="mt-6 space-y-4 rounded-lg border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900">
            <h2 className="text-lg font-semibold text-zinc-900 dark:text-zinc-50">
              Editar información
            </h2>
            <p className="text-sm text-zinc-500 dark:text-zinc-400">
              Los cambios se envían al servidor. El indicador de guardado solo mostrará «guardado
              confirmado» cuando el backend confirme la persistencia en el nodo.
            </p>
            <FormField id={`${ids}-title`} label="Título" required error={titleError}>
              <Input
                id={`${ids}-title`}
                value={title}
                invalid={Boolean(titleError)}
                onChange={(event) => setTitle(event.target.value)}
              />
            </FormField>
            <FormField id={`${ids}-description`} label="Descripción">
              <Textarea
                id={`${ids}-description`}
                value={description}
                onChange={(event) => setDescription(event.target.value)}
              />
            </FormField>
            <FormField id={`${ids}-language`} label="Idioma">
              <Select
                id={`${ids}-language`}
                value={language}
                onChange={(event) => setLanguage(event.target.value)}
              >
                {LANGUAGE_OPTIONS.map((option) => (
                  <option key={option} value={option}>
                    {option}
                  </option>
                ))}
              </Select>
            </FormField>
            <div className="flex justify-end">
              <Button onClick={() => void handleSave()} loading={updateMutation.isPending}>
                Guardar cambios
              </Button>
            </div>
          </section>
        </>
      ) : null}

      {tab === "conversations" ? (
        storyId ? <ConversationsPanel storyId={storyId} /> : null
      ) : null}

      {tab === "fandoms" ? (storyId ? <StoryFandomsSection storyId={storyId} /> : null) : null}

      {tab === "characters" ? (
        storyId ? <StoryCharactersSection storyId={storyId} /> : null
      ) : null}

      {tab === "memory" ? (storyId ? <StoryMemorySection storyId={storyId} /> : null) : null}
      {tab === "manuscript" ? (storyId ? <StoryManuscriptSection storyId={storyId} /> : null) : null}

      {tab === "attachments" ? (
        storyId ? <AttachmentsPanel scope={{ storyId }} /> : null
      ) : null}

      {tab === "settings" ? (
        storyId ? <StorySettingsForm storyId={storyId} /> : null
      ) : null}

      {tab === "data" ? (
        <StoryDataSection storyId={story.id} storyTitle={story.title} />
      ) : null}

      {tab === "activity" ? storyId ? <StoryActivity storyId={storyId} /> : null : null}
    </div>
  );
}
