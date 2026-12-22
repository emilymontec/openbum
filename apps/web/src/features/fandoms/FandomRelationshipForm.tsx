import { useId, useState } from "react";
import type { FormEvent } from "react";

import { Button } from "@/components/Button";
import { FormField } from "@/components/FormField";
import { Input } from "@/components/Input";
import { Select } from "@/components/Select";
import { Textarea } from "@/components/Textarea";
import type { ConfirmationState, FandomCharacter } from "@/types/fandom";

export interface FandomRelationshipFormValues {
  from_character_id: string;
  to_character_id: string;
  kind: string;
  confirmation_state: ConfirmationState;
  notes: string;
}

export interface FandomRelationshipFormProps {
  characters: FandomCharacter[];
  submitting?: boolean;
  onSubmit: (values: FandomRelationshipFormValues) => void;
  onCancel?: () => void;
}

const CONFIRMATION_OPTIONS: Array<{ value: ConfirmationState; label: string }> = [
  { value: "canon", label: "Canon confirmado" },
  { value: "interpretation", label: "Interpretación" },
  { value: "fanon", label: "Fanon (no oficial)" },
];

export function FandomRelationshipForm({
  characters,
  submitting = false,
  onSubmit,
  onCancel,
}: FandomRelationshipFormProps) {
  const ids = useId();
  const [fromId, setFromId] = useState(characters[0]?.id ?? "");
  const [toId, setToId] = useState(characters[1]?.id ?? characters[0]?.id ?? "");
  const [kind, setKind] = useState("other");
  const [confirmationState, setConfirmationState] = useState<ConfirmationState>("canon");
  const [notes, setNotes] = useState("");
  const [error, setError] = useState<string | undefined>(undefined);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!fromId || !toId) {
      setError("Debes seleccionar ambos personajes.");
      return;
    }
    if (fromId === toId) {
      setError("Un personaje no puede relacionarse consigo mismo.");
      return;
    }
    setError(undefined);
    onSubmit({
      from_character_id: fromId,
      to_character_id: toId,
      kind: kind.trim() || "other",
      confirmation_state: confirmationState,
      notes: notes.trim(),
    });
  }

  if (characters.length < 2) {
    return (
      <p className="text-sm text-zinc-500 dark:text-zinc-400">
        Necesitas al menos dos personajes en este fandom para registrar una relación.
      </p>
    );
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-4">
      <FormField id={`${ids}-from`} label="Personaje" required error={error}>
        <Select id={`${ids}-from`} value={fromId} onChange={(event) => setFromId(event.target.value)}>
          {characters.map((character) => (
            <option key={character.id} value={character.id}>
              {character.name}
            </option>
          ))}
        </Select>
      </FormField>
      <FormField id={`${ids}-to`} label="Se relaciona con" required>
        <Select id={`${ids}-to`} value={toId} onChange={(event) => setToId(event.target.value)}>
          {characters.map((character) => (
            <option key={character.id} value={character.id}>
              {character.name}
            </option>
          ))}
        </Select>
      </FormField>
      <FormField id={`${ids}-kind`} label="Tipo de relación">
        <Input
          id={`${ids}-kind`}
          value={kind}
          onChange={(event) => setKind(event.target.value)}
          placeholder="p. ej. hermanos, rivales, pareja"
        />
      </FormField>
      <FormField id={`${ids}-confirmation`} label="Estado de confirmación">
        <Select
          id={`${ids}-confirmation`}
          value={confirmationState}
          onChange={(event) => setConfirmationState(event.target.value as ConfirmationState)}
        >
          {CONFIRMATION_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </Select>
      </FormField>
      <FormField id={`${ids}-notes`} label="Notas">
        <Textarea id={`${ids}-notes`} value={notes} onChange={(event) => setNotes(event.target.value)} />
      </FormField>
      <div className="flex justify-end gap-2 pt-2">
        {onCancel ? (
          <Button type="button" variant="secondary" onClick={onCancel} disabled={submitting}>
            Cancelar
          </Button>
        ) : null}
        <Button type="submit" loading={submitting}>
          Añadir relación
        </Button>
      </div>
    </form>
  );
}
