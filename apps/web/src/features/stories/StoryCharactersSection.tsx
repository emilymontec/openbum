import { useState } from "react";

import { Badge } from "@/components/Badge";
import { Button } from "@/components/Button";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { LoadingState } from "@/components/LoadingState";
import { Modal } from "@/components/Modal";
import { useConfirm } from "@/hooks/useConfirm";
import { useNotifications } from "@/hooks/useNotifications";
import { Select } from "@/components/Select";
import {
  useArchiveStoryCharacter,
  useCreateStoryCharacter,
  useCreateStoryRelationship,
  useDiscardStoryCharacterSuggestion,
  usePromoteStoryCharacterToFandom,
  useStoryCharacters,
  useStoryFandoms,
  useStoryRelationships,
} from "@/features/fandoms/storyHooks";
import { describeApiError } from "@/services/apiClient";
import type { CharacterKind, FandomStatus, StoryCharacter } from "@/types/fandom";
import { StoryCharacterForm } from "./StoryCharacterForm";
import type { StoryCharacterFormValues } from "./StoryCharacterForm";
import { StoryRelationshipForm } from "./StoryRelationshipForm";
import type { StoryRelationshipFormValues } from "./StoryRelationshipForm";

function isAiOrigin(origin: StoryCharacter["origin"]) {
  return origin === "ai_suggested" || origin === "ai_inferred";
}

function isPromotable(character: StoryCharacter) {
  return character.kind === "original" && !character.base_character_id;
}

export interface StoryCharactersSectionProps {
  storyId: string;
}

function kindBadge(kind: CharacterKind) {
  return kind === "adaptation" ? (
    <Badge variant="info">Adaptación</Badge>
  ) : (
    <Badge variant="neutral">Original</Badge>
  );
}

function statusBadge(status: FandomStatus) {
  if (status === "active") return <Badge variant="success">Activo</Badge>;
  if (status === "merged") return <Badge variant="neutral">Fusionado</Badge>;
  return <Badge variant="neutral">Archivado</Badge>;
}

function CharacterCard({
  character,
  onArchive,
  archiving,
  onDiscard,
  discarding,
  onPromote,
}: {
  character: StoryCharacter;
  onArchive: (character: StoryCharacter) => void;
  archiving: boolean;
  onDiscard: (character: StoryCharacter) => void;
  discarding: boolean;
  onPromote: (character: StoryCharacter) => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const view = character.view ?? null;

  return (
    <li className="space-y-2 rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900">
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="font-medium text-zinc-900 dark:text-zinc-50">{character.name}</p>
          <div className="mt-1 flex gap-1.5">
            {kindBadge(character.kind)}
            {statusBadge(character.status)}
          </div>
        </div>
        {character.base_character_id ? (
          <Button variant="ghost" size="sm" onClick={() => setExpanded((value) => !value)}>
            {expanded ? "Ocultar detalle" : "Ver detalle"}
          </Button>
        ) : null}
      </div>

      {character.notes ? (
        <p className="text-sm text-zinc-600 dark:text-zinc-400">{character.notes}</p>
      ) : null}

      {expanded && view ? (
        <div className="space-y-2 rounded-lg bg-zinc-50 p-3 text-xs dark:bg-zinc-800/60">
          <div>
            <p className="font-medium text-zinc-700 dark:text-zinc-300">Overrides en esta Historia</p>
            {Object.keys(view.overrides).length === 0 ? (
              <p className="text-zinc-500 dark:text-zinc-400">Sin cambios respecto a la ficha base.</p>
            ) : (
              <ul className="list-inside list-disc text-zinc-600 dark:text-zinc-400">
                {Object.entries(view.overrides).map(([key, value]) => (
                  <li key={key}>
                    {key}: {String(value)}
                  </li>
                ))}
              </ul>
            )}
          </div>
          <div>
            <p className="font-medium text-zinc-700 dark:text-zinc-300">Vista efectiva (base + overrides)</p>
            <ul className="list-inside list-disc text-zinc-600 dark:text-zinc-400">
              {Object.entries(view.effective).map(([key, value]) => (
                <li key={key}>
                  {key}: {String(value)}
                </li>
              ))}
            </ul>
          </div>
        </div>
      ) : null}

      <div className="flex flex-wrap justify-end gap-2">
        {isAiOrigin(character.origin) ? (
          <Button variant="ghost" size="sm" loading={discarding} onClick={() => onDiscard(character)}>
            Descartar sugerencia
          </Button>
        ) : null}
        {isPromotable(character) ? (
          <Button variant="ghost" size="sm" onClick={() => onPromote(character)}>
            Promover a fandom
          </Button>
        ) : null}
        <Button
          variant="ghost"
          size="sm"
          loading={archiving}
          onClick={() => onArchive(character)}
        >
          Archivar
        </Button>
      </div>
    </li>
  );
}

/** Personajes y relaciones de esta Historia: adaptaciones de fandom y originales (RF-05.4/05.6). */
export function StoryCharactersSection({ storyId }: StoryCharactersSectionProps) {
  const [isCharacterFormOpen, setIsCharacterFormOpen] = useState(false);
  const [isRelationshipFormOpen, setIsRelationshipFormOpen] = useState(false);
  const [promoteCharacter, setPromoteCharacter] = useState<StoryCharacter | null>(null);
  const [promoteFandomId, setPromoteFandomId] = useState("");

  const charactersQuery = useStoryCharacters(storyId, { status: "active", limit: 200 });
  const relationshipsQuery = useStoryRelationships(storyId);
  const storyFandomsQuery = useStoryFandoms(storyId);
  const createCharacterMutation = useCreateStoryCharacter(storyId);
  const archiveCharacterMutation = useArchiveStoryCharacter(storyId);
  const discardCharacterMutation = useDiscardStoryCharacterSuggestion(storyId);
  const promoteCharacterMutation = usePromoteStoryCharacterToFandom(storyId);
  const createRelationshipMutation = useCreateStoryRelationship(storyId);
  const confirm = useConfirm();
  const { success, error: notifyError } = useNotifications();

  const storyFandoms = storyFandomsQuery.data ?? [];

  const characters = charactersQuery.data?.items ?? [];
  const relationships = relationshipsQuery.data ?? [];
  const characterById = new Map(characters.map((character) => [character.id, character]));

  async function handleCreateCharacter(values: StoryCharacterFormValues) {
    try {
      await createCharacterMutation.mutateAsync({
        name: values.name,
        base_character_id: values.base_character_id,
        profile: values.profile,
        overrides: values.overrides,
        notes: values.notes || null,
      });
      success(`Personaje «${values.name}» creado en esta Historia.`);
      setIsCharacterFormOpen(false);
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  async function handleArchiveCharacter(character: StoryCharacter) {
    const confirmed = await confirm({
      title: "Archivar personaje",
      message: `«${character.name}» se archivará en esta Historia. Sus relaciones y menciones en memoria se conservarán.`,
      confirmLabel: "Archivar",
    });
    if (!confirmed) return;
    try {
      await archiveCharacterMutation.mutateAsync(character.id);
      success("Personaje archivado.");
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  async function handleDiscardCharacter(character: StoryCharacter) {
    const confirmed = await confirm({
      title: "Descartar sugerencia",
      message: `«${character.name}» fue sugerido por IA y no ha sido confirmado. Se marcará como descartado (distinto de archivar un personaje que ya confirmaste).`,
      confirmLabel: "Descartar sugerencia",
    });
    if (!confirmed) return;
    try {
      await discardCharacterMutation.mutateAsync({ characterId: character.id });
      success("Sugerencia descartada.");
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  function handleOpenPromote(character: StoryCharacter) {
    setPromoteCharacter(character);
    setPromoteFandomId(storyFandoms[0]?.fandom_id ?? "");
  }

  async function handlePromote() {
    if (!promoteCharacter || !promoteFandomId) return;
    try {
      await promoteCharacterMutation.mutateAsync({
        characterId: promoteCharacter.id,
        input: { fandom_id: promoteFandomId },
      });
      success(`«${promoteCharacter.name}» promovido a ficha de fandom reutilizable.`);
      setPromoteCharacter(null);
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  async function handleCreateRelationship(values: StoryRelationshipFormValues) {
    try {
      await createRelationshipMutation.mutateAsync({
        from_character_id: values.from_character_id,
        to_character_id: values.to_character_id,
        kind: values.kind,
        confirmation_state: values.confirmation_state,
        notes: values.notes || null,
      });
      success("Relación añadida.");
      setIsRelationshipFormOpen(false);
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

  return (
    <div className="space-y-8">
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="text-base font-semibold text-zinc-900 dark:text-zinc-50">Personajes</h3>
          <Button onClick={() => setIsCharacterFormOpen(true)}>Crear personaje</Button>
        </div>

        {characters.length === 0 ? (
          <EmptyState
            title="Sin personajes en esta Historia"
            description="Adapta un personaje de un fandom asociado o crea uno original de esta Historia."
            action={<Button onClick={() => setIsCharacterFormOpen(true)}>Crear personaje</Button>}
          />
        ) : (
          <ul className="grid gap-3 sm:grid-cols-2">
            {characters.map((character) => (
              <CharacterCard
                key={character.id}
                character={character}
                onArchive={(value) => void handleArchiveCharacter(value)}
                archiving={
                  archiveCharacterMutation.isPending &&
                  archiveCharacterMutation.variables === character.id
                }
                onDiscard={(value) => void handleDiscardCharacter(value)}
                discarding={
                  discardCharacterMutation.isPending &&
                  discardCharacterMutation.variables?.characterId === character.id
                }
                onPromote={handleOpenPromote}
              />
            ))}
          </ul>
        )}
      </section>

      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="text-base font-semibold text-zinc-900 dark:text-zinc-50">Relaciones</h3>
          <Button
            variant="secondary"
            onClick={() => setIsRelationshipFormOpen(true)}
            disabled={characters.length < 2}
          >
            Añadir relación
          </Button>
        </div>

        {relationshipsQuery.isPending ? (
          <LoadingState label="Cargando relaciones…" />
        ) : relationshipsQuery.isError ? (
          <ErrorState
            message={describeApiError(relationshipsQuery.error).message}
            onRetry={() => void relationshipsQuery.refetch()}
          />
        ) : relationships.length === 0 ? (
          <EmptyState
            title="Sin relaciones registradas"
            description="Registra cómo se relacionan los personajes de esta Historia entre sí."
          />
        ) : (
          <ul className="space-y-2">
            {relationships.map((relationship) => (
              <li
                key={relationship.id}
                className="rounded-lg border border-zinc-200 bg-white p-3 text-sm dark:border-zinc-800 dark:bg-zinc-900"
              >
                <p className="text-zinc-800 dark:text-zinc-200">
                  <span className="font-medium">
                    {characterById.get(relationship.from_character_id)?.name ??
                      relationship.from_character_id}
                  </span>{" "}
                  — {relationship.kind} →{" "}
                  <span className="font-medium">
                    {characterById.get(relationship.to_character_id)?.name ??
                      relationship.to_character_id}
                  </span>
                </p>
                {relationship.notes ? (
                  <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">{relationship.notes}</p>
                ) : null}
              </li>
            ))}
          </ul>
        )}
      </section>

      <Modal
        open={isCharacterFormOpen}
        onClose={() => setIsCharacterFormOpen(false)}
        title="Crear personaje"
        size="lg"
      >
        <StoryCharacterForm
          storyId={storyId}
          submitting={createCharacterMutation.isPending}
          onSubmit={(values) => void handleCreateCharacter(values)}
          onCancel={() => setIsCharacterFormOpen(false)}
        />
      </Modal>

      <Modal
        open={isRelationshipFormOpen}
        onClose={() => setIsRelationshipFormOpen(false)}
        title="Añadir relación"
      >
        <StoryRelationshipForm
          characters={characters}
          submitting={createRelationshipMutation.isPending}
          onSubmit={(values) => void handleCreateRelationship(values)}
          onCancel={() => setIsRelationshipFormOpen(false)}
        />
      </Modal>

      <Modal
        open={Boolean(promoteCharacter)}
        onClose={() => setPromoteCharacter(null)}
        title="Promover personaje a fandom"
      >
        {promoteCharacter ? (
          <div className="space-y-4">
            <p className="text-sm text-zinc-600 dark:text-zinc-400">
              Se creará una ficha base reutilizable para «{promoteCharacter.name}» en el fandom
              elegido. Esta Historia pasará a usar una adaptación de esa ficha.
            </p>
            {storyFandoms.length === 0 ? (
              <p className="text-sm text-zinc-500 dark:text-zinc-400">
                Esta Historia no tiene fandoms asociados todavía. Asocia uno primero en la sección
                de fandoms de la Historia.
              </p>
            ) : (
              <Select
                value={promoteFandomId}
                onChange={(event) => setPromoteFandomId(event.target.value)}
              >
                {storyFandoms.map((link) => (
                  <option key={link.id} value={link.fandom_id}>
                    {link.fandom?.name ?? link.fandom_id}
                  </option>
                ))}
              </Select>
            )}
            <div className="flex justify-end gap-2">
              <Button variant="ghost" onClick={() => setPromoteCharacter(null)}>
                Cancelar
              </Button>
              <Button
                loading={promoteCharacterMutation.isPending}
                disabled={!promoteFandomId}
                onClick={() => void handlePromote()}
              >
                Promover
              </Button>
            </div>
          </div>
        ) : null}
      </Modal>
    </div>
  );
}
