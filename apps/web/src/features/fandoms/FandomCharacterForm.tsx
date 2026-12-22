import { useId, useState } from "react";
import type { FormEvent } from "react";

import { Button } from "@/components/Button";
import { FormField } from "@/components/FormField";
import { Input } from "@/components/Input";
import { KeyValueEditor } from "@/components/KeyValueEditor";
import { Select } from "@/components/Select";
import { Textarea } from "@/components/Textarea";
import type { CharacterOrigin } from "@/types/fandom";

export interface FandomCharacterFormValues {
  name: string;
  aliases: string[];
  notes: string;
  origin: CharacterOrigin;
  profile: Record<string, unknown>;
}

export interface FandomCharacterFormProps {
  initialValues?: Partial<FandomCharacterFormValues>;
  submitLabel?: string;
  submitting?: boolean;
  onSubmit: (values: FandomCharacterFormValues) => void;
  onCancel?: () => void;
}

const ORIGIN_OPTIONS: Array<{ value: CharacterOrigin; label: string }> = [
  { value: "user_input", label: "Introducido por el usuario" },
  { value: "import", label: "Importado" },
  { value: "extracted", label: "Extraído de una fuente" },
  { value: "ai_suggested", label: "Sugerido por IA" },
  { value: "ai_inferred", label: "Inferido por IA" },
  { value: "user_confirmed", label: "Confirmado por el usuario" },
];

export function FandomCharacterForm({
  initialValues,
  submitLabel = "Crear personaje",
  submitting = false,
  onSubmit,
  onCancel,
}: FandomCharacterFormProps) {
  const ids = useId();
  const [name, setName] = useState(initialValues?.name ?? "");
  const [aliasesText, setAliasesText] = useState((initialValues?.aliases ?? []).join(", "));
  const [notes, setNotes] = useState(initialValues?.notes ?? "");
  const [origin, setOrigin] = useState<CharacterOrigin>(initialValues?.origin ?? "user_input");
  const [profile, setProfile] = useState<Record<string, unknown>>(initialValues?.profile ?? {});
  const [nameError, setNameError] = useState<string | undefined>(undefined);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = name.trim();
    if (trimmed === "") {
      setNameError("El nombre es obligatorio.");
      return;
    }
    setNameError(undefined);
    const aliases = aliasesText
      .split(",")
      .map((item) => item.trim())
      .filter((item) => item !== "");
    onSubmit({ name: trimmed, aliases, notes: notes.trim(), origin, profile });
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-4">
      <FormField id={`${ids}-name`} label="Nombre" required error={nameError}>
        <Input
          id={`${ids}-name`}
          value={name}
          invalid={Boolean(nameError)}
          onChange={(event) => setName(event.target.value)}
          placeholder="Nombre del personaje"
          autoFocus
        />
      </FormField>
      <FormField
        id={`${ids}-aliases`}
        label="Alias"
        hint="Separados por comas. Se usan también para detectar posibles duplicados."
      >
        <Input
          id={`${ids}-aliases`}
          value={aliasesText}
          onChange={(event) => setAliasesText(event.target.value)}
          placeholder="Apodo, nombre completo, otro alias"
        />
      </FormField>
      <FormField id={`${ids}-origin`} label="Procedencia de la información">
        <Select
          id={`${ids}-origin`}
          value={origin}
          onChange={(event) => setOrigin(event.target.value as CharacterOrigin)}
        >
          {ORIGIN_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </Select>
      </FormField>
      <FormField id={`${ids}-notes`} label="Notas">
        <Textarea
          id={`${ids}-notes`}
          value={notes}
          onChange={(event) => setNotes(event.target.value)}
          placeholder="Notas internas sobre este personaje"
        />
      </FormField>
      <div className="space-y-1">
        <span className="block text-sm font-medium text-zinc-800 dark:text-zinc-200">
          Ficha (identidad, apariencia, personalidad, voz…)
        </span>
        <p className="text-xs text-zinc-500 dark:text-zinc-400">
          Campos libres: añade los que necesites (identidad, apariencia, personalidad, historia,
          voz y vocabulario, o cualquier otro).
        </p>
        <KeyValueEditor
          value={profile}
          onChange={setProfile}
          addLabel="Añadir campo a la ficha"
          emptyHint="Sin campos añadidos a la ficha todavía."
          keyPlaceholder="p. ej. personalidad"
          valuePlaceholder="p. ej. reservada pero leal"
        />
      </div>
      <div className="flex justify-end gap-2 pt-2">
        {onCancel ? (
          <Button type="button" variant="secondary" onClick={onCancel} disabled={submitting}>
            Cancelar
          </Button>
        ) : null}
        <Button type="submit" loading={submitting}>
          {submitLabel}
        </Button>
      </div>
    </form>
  );
}
