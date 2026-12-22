import { useId, useState } from "react";
import type { FormEvent } from "react";

import { Button } from "@/components/Button";
import { FormField } from "@/components/FormField";
import { Select } from "@/components/Select";
import { Textarea } from "@/components/Textarea";
import type { MemoryEntryType } from "@/types/memory";

export interface MemoryEntryFormValues {
  content: string;
  entry_type: MemoryEntryType;
}

export interface MemoryEntryFormProps {
  submitting?: boolean;
  onSubmit: (values: MemoryEntryFormValues) => void;
  onCancel?: () => void;
}

const ENTRY_TYPES: Array<{ value: MemoryEntryType; label: string }> = [
  { value: "rule", label: "Regla del AU" },
  { value: "character", label: "Personaje" },
  { value: "relationship", label: "Relación" },
  { value: "event", label: "Acontecimiento" },
  { value: "fact", label: "Hecho confirmado" },
  { value: "instruction", label: "Instrucción general" },
  { value: "note", label: "Nota" },
  { value: "other", label: "Otro" },
];

export function MemoryEntryForm({ submitting = false, onSubmit, onCancel }: MemoryEntryFormProps) {
  const ids = useId();
  const [content, setContent] = useState("");
  const [entryType, setEntryType] = useState<MemoryEntryType>("note");
  const [error, setError] = useState<string | undefined>(undefined);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = content.trim();
    if (trimmed === "") {
      setError("El contenido es obligatorio.");
      return;
    }
    setError(undefined);
    onSubmit({ content: trimmed, entry_type: entryType });
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-4">
      <FormField id={`${ids}-type`} label="Tipo">
        <Select
          id={`${ids}-type`}
          value={entryType}
          onChange={(event) => setEntryType(event.target.value as MemoryEntryType)}
        >
          {ENTRY_TYPES.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </Select>
      </FormField>
      <FormField id={`${ids}-content`} label="Contenido" required error={error}>
        <Textarea
          id={`${ids}-content`}
          value={content}
          invalid={Boolean(error)}
          onChange={(event) => setContent(event.target.value)}
          placeholder="Describe el hecho, regla o nota que quieres recordar en esta Historia…"
          rows={4}
          autoFocus
        />
      </FormField>
      <p className="text-xs text-zinc-500 dark:text-zinc-400">
        OpenBum clasificará esta entrada automáticamente; si la clasificación propone un cambio
        importante, quedará pendiente de tu aprobación.
      </p>
      <div className="flex justify-end gap-2 pt-2">
        {onCancel ? (
          <Button type="button" variant="secondary" onClick={onCancel} disabled={submitting}>
            Cancelar
          </Button>
        ) : null}
        <Button type="submit" loading={submitting}>
          Guardar en memoria
        </Button>
      </div>
    </form>
  );
}
