import { useState } from "react";

import { Badge } from "@/components/Badge";
import { Button } from "@/components/Button";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { LoadingState } from "@/components/LoadingState";
import { Modal } from "@/components/Modal";
import { Table } from "@/components/Table";
import type { Column } from "@/components/Table";
import { useConfirm } from "@/hooks/useConfirm";
import { useNotifications } from "@/hooks/useNotifications";
import { describeApiError, generateRequestId } from "@/services/apiClient";
import type { AiWritingProfile } from "@/types/ai";

import {
  useCreateWritingProfile,
  useDeleteWritingProfile,
  useUpdateWritingProfile,
  useWritingProfiles,
} from "./hooks";
import { WritingProfileForm } from "./WritingProfileForm";
import type { WritingProfileFormValues } from "./WritingProfileForm";

const STYLE_SUMMARY_FIELDS: Array<keyof AiWritingProfile> = [
  "tone",
  "point_of_view",
  "pacing",
  "length_preference",
];

/**
 * Administración de perfiles de escritura globales (Fase 8, ADR-0020).
 *
 * Un perfil global es la capa más general de preferencias de estilo para la orquestación
 * multiagente: una Historia puede anular estos valores desde su configuración, y una
 * conversación puede anularlos de forma temporal al enviar un mensaje orquestado.
 */
export function WritingProfilesSection() {
  const profilesQuery = useWritingProfiles({ limit: 100 });
  const createMutation = useCreateWritingProfile();
  const updateMutation = useUpdateWritingProfile();
  const deleteMutation = useDeleteWritingProfile();

  const confirm = useConfirm();
  const { success, error: notifyError } = useNotifications();

  const [formMode, setFormMode] = useState<"create" | "edit" | null>(null);
  const [editing, setEditing] = useState<AiWritingProfile | null>(null);

  function handleSubmit(values: WritingProfileFormValues) {
    const payload = {
      name: values.name,
      description: values.description.trim() === "" ? null : values.description,
      is_default: values.is_default,
      tone: values.tone || null,
      point_of_view: values.point_of_view || null,
      verb_tense: values.verb_tense || null,
      pacing: values.pacing || null,
      detail_level: values.detail_level || null,
      dialogue_style: values.dialogue_style || null,
      emotional_intensity: values.emotional_intensity || null,
      length_preference: values.length_preference || null,
    };

    if (formMode === "edit" && editing) {
      updateMutation.mutate(
        { profileId: editing.id, input: payload },
        {
          onSuccess: (profile) => {
            success(`Perfil «${profile.name}» actualizado.`);
            setFormMode(null);
            setEditing(null);
          },
          onError: (err) => notifyError(describeApiError(err).message),
        },
      );
      return;
    }

    createMutation.mutate(
      { input: payload, idempotencyKey: generateRequestId() },
      {
        onSuccess: (profile) => {
          success(`Perfil «${profile.name}» creado.`);
          setFormMode(null);
        },
        onError: (err) => notifyError(describeApiError(err).message),
      },
    );
  }

  async function handleDelete(profile: AiWritingProfile) {
    const confirmed = await confirm({
      title: "Eliminar perfil de escritura",
      message: `Se eliminará el perfil «${profile.name}». Las Historias que lo referencien dejarán de aplicarlo, sin que esto produzca un error.`,
      confirmLabel: "Eliminar perfil",
      danger: true,
    });
    if (!confirmed) {
      return;
    }
    deleteMutation.mutate(profile.id, {
      onSuccess: () => success("Perfil eliminado."),
      onError: (err) => notifyError(describeApiError(err).message),
    });
  }

  const profiles = profilesQuery.data?.items ?? [];

  const columns: Array<Column<AiWritingProfile>> = [
    {
      key: "name",
      header: "Perfil",
      render: (profile) => (
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <p className="font-medium text-zinc-900 dark:text-zinc-100">{profile.name}</p>
            {profile.is_default ? <Badge variant="success">Por defecto</Badge> : null}
          </div>
          {profile.description ? (
            <p className="text-xs text-zinc-500 dark:text-zinc-400">{profile.description}</p>
          ) : null}
        </div>
      ),
    },
    {
      key: "style",
      header: "Estilo",
      render: (profile) => {
        const defined = STYLE_SUMMARY_FIELDS.map((key) => profile[key]).filter(
          (value): value is string => Boolean(value),
        );
        return defined.length === 0 ? (
          <span className="text-xs text-zinc-500 dark:text-zinc-400">Sin definir</span>
        ) : (
          <span className="text-xs text-zinc-600 dark:text-zinc-300">{defined.join(" · ")}</span>
        );
      },
    },
    {
      key: "actions",
      header: "Acciones",
      render: (profile) => (
        <div className="flex flex-wrap gap-2">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              setEditing(profile);
              setFormMode("edit");
            }}
          >
            Editar
          </Button>
          <Button variant="ghost" size="sm" onClick={() => void handleDelete(profile)}>
            Eliminar
          </Button>
        </div>
      ),
    },
  ];

  return (
    <section className="mt-8">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-semibold text-zinc-900 dark:text-zinc-50">
          Perfiles de escritura
        </h2>
        <Button
          variant="secondary"
          size="sm"
          onClick={() => {
            setEditing(null);
            setFormMode("create");
          }}
        >
          Nuevo perfil
        </Button>
      </div>
      <p className="mb-4 text-sm text-zinc-500 dark:text-zinc-400">
        Preferencias de estilo reutilizables para la orquestación multiagente (tono, punto de
        vista, ritmo…). Cada Historia puede anularlas desde su configuración, y cada conversación
        puede anularlas de forma temporal al enviar un mensaje.
      </p>

      {profilesQuery.isPending ? <LoadingState label="Cargando perfiles…" /> : null}

      {profilesQuery.isError ? (
        <ErrorState
          message={describeApiError(profilesQuery.error).message}
          code={describeApiError(profilesQuery.error).code}
          onRetry={() => void profilesQuery.refetch()}
        />
      ) : null}

      {profilesQuery.isSuccess ? (
        <Table
          caption="Perfiles de escritura globales"
          columns={columns}
          rows={profiles}
          getRowKey={(profile) => profile.id}
          emptyState={
            <EmptyState
              title="No hay perfiles de escritura"
              description="Crea un perfil para reutilizar preferencias de estilo en varias Historias y conversaciones."
              action={
                <Button
                  onClick={() => {
                    setEditing(null);
                    setFormMode("create");
                  }}
                >
                  Nuevo perfil
                </Button>
              }
            />
          }
        />
      ) : null}

      <Modal
        open={formMode !== null}
        onClose={() => {
          setFormMode(null);
          setEditing(null);
        }}
        title={formMode === "edit" ? "Editar perfil de escritura" : "Nuevo perfil de escritura"}
      >
        <WritingProfileForm
          initialProfile={editing ?? undefined}
          submitting={createMutation.isPending || updateMutation.isPending}
          onSubmit={handleSubmit}
          onCancel={() => {
            setFormMode(null);
            setEditing(null);
          }}
        />
      </Modal>
    </section>
  );
}
