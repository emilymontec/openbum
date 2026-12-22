import { useId, useState } from "react";
import type { FormEvent } from "react";

import { Button } from "@/components/Button";
import { FormField } from "@/components/FormField";
import { Input } from "@/components/Input";
import { KeyValueEditor } from "@/components/KeyValueEditor";
import { Select } from "@/components/Select";
import { Textarea } from "@/components/Textarea";
import { useFandomCharacters } from "@/features/fandoms/hooks";
import { useStoryFandoms } from "@/features/fandoms/storyHooks";

export interface StoryCharacterFormValues {
  name: string;
  base_character_id: string | null;
  notes: string;
  profile: Record<string, unknown>;
  overrides: Record<string, unknown>;
}

export interface StoryCharacterFormProps {
  storyId: string;
  submitting?: boolean;
  onSubmit: (values: StoryCharacterFormValues) => void;
  onCancel?: () => void;
}

const NO_FANDOM = "__original__";

export function StoryCharacterForm({
  storyId,
  submitting = false,
  onSubmit,
  onCancel,
}: StoryCharacterFormProps) {
  const ids = useId();
  const [name, setName] = useState("");
  const [fandomId, setFandomId] = useState(NO_FANDOM);
  const [baseCharacterId, setBaseCharacterId] = useState("");
  const [notes, setNotes] = useState("");
  const [profile, setProfile] = useState<Record<string, unknown>>({});
  const [overrides, setOverrides] = useState<Record<string, unknown>>({});
  const [nameError, setNameError] = useState<string | undefined>(undefined);

  const linkedFandomsQuery = useStoryFandoms(storyId);
  const linkedFandoms = linkedFandomsQuery.data ?? [];

  const selectedFandom = linkedFandoms.find((link) => link.fandom_id === fandomId);
  const baseCharactersQuery = useFandomCharacters(
    fandomId !== NO_FANDOM ? fandomId : undefined,
    { status: "active", limit: 200 },
  );
  const baseCharacters = baseCharactersQuery.data?.items ?? [];

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = name.trim();
    if (trimmed === "") {
      setNameError("El nombre es obligatorio.");
      return;
    }
    setNameError(undefined);
    onSubmit({
      name: trimmed,
      base_character_id: fandomId === NO_FANDOM ? null : baseCharacterId || null,
      notes: notes.trim(),
      profile,
      overrides: fandomId === NO_FANDOM ? {} : overrides,
    });
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-4">
      <FormField id={`${ids}-name`} label="Nombre" required error={nameError}>
        <Input
          id={`${ids}-name`}
          value={name}
          invalid={Boolean(nameError)}
          onChange={(event) => setName(event.target.value)}
          placeholder="Nombre en esta Historia"
          autoFocus
        />
      </FormField>

      <FormField
        id={`${ids}-fandom`}
        label="Basado en un fandom"
        hint="Elige «Personaje original» si no proviene de ningún fandom asociado."
      >
        <Select
          id={`${ids}-fandom`}
          value={fandomId}
          onChange={(event) => {
            setFandomId(event.target.value);
            setBaseCharacterId("");
          }}
        >
          <option value={NO_FANDOM}>Personaje original (sin ficha base)</option>
          {linkedFandoms.map((link) => (
            <option key={link.fandom_id} value={link.fandom_id}>
              {link.fandom?.name ?? link.fandom_id}
            </option>
          ))}
        </Select>
      </FormField>

      {fandomId !== NO_FANDOM ? (
        <FormField
          id={`${ids}-base`}
          label="Personaje base"
          hint={
            selectedFandom
              ? "La ficha base nunca se modifica: solo guardas aquí las diferencias de esta Historia."
              : undefined
          }
        >
          <Select
            id={`${ids}-base`}
            value={baseCharacterId}
            onChange={(event) => setBaseCharacterId(event.target.value)}
          >
            <option value="">Selecciona un personaje base…</option>
            {baseCharacters.map((character) => (
              <option key={character.id} value={character.id}>
                {character.name}
              </option>
            ))}
          </Select>
        </FormField>
      ) : null}

      <FormField id={`${ids}-notes`} label="Notas">
        <Textarea id={`${ids}-notes`} value={notes} onChange={(event) => setNotes(event.target.value)} />
      </FormField>

      <div className="space-y-1">
        <span className="block text-sm font-medium text-zinc-800 dark:text-zinc-200">
          {fandomId === NO_FANDOM ? "Ficha del personaje" : "Campos propios de esta Historia"}
        </span>
        <KeyValueEditor
          value={profile}
          onChange={setProfile}
          addLabel="Añadir campo"
          keyPlaceholder="p. ej. personalidad"
          valuePlaceholder="valor"
        />
      </div>

      {fandomId !== NO_FANDOM ? (
        <div className="space-y-1">
          <span className="block text-sm font-medium text-zinc-800 dark:text-zinc-200">
            Overrides para este AU
          </span>
          <p className="text-xs text-zinc-500 dark:text-zinc-400">
            Solo los campos que quieras cambiar respecto a la ficha base. El resto se hereda tal
            cual.
          </p>
          <KeyValueEditor
            value={overrides}
            onChange={setOverrides}
            addLabel="Añadir override"
            keyPlaceholder="campo a cambiar"
            valuePlaceholder="nuevo valor en este AU"
          />
        </div>
      ) : null}

      <div className="flex justify-end gap-2 pt-2">
        {onCancel ? (
          <Button type="button" variant="secondary" onClick={onCancel} disabled={submitting}>
            Cancelar
          </Button>
        ) : null}
        <Button type="submit" loading={submitting}>
          Crear personaje
        </Button>
      </div>
    </form>
  );
}
