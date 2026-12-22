import { useId, useState } from "react";
import type { FormEvent } from "react";

import { Button } from "@/components/Button";
import { FormField } from "@/components/FormField";
import { Select } from "@/components/Select";
import { Textarea } from "@/components/Textarea";
import type { ManualMemoryStatus, MemoryEntry, MemoryEntryType, UpdateMemoryEntryInput } from "@/types/memory";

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

const MANUAL_STATUSES: Array<{ value: ManualMemoryStatus; label: string }> = [
  { value: "canon_confirmed", label: "Canon confirmado" },
  { value: "stable", label: "Estable" },
  { value: "temporary", label: "Temporal" },
  { value: "contextual", label: "Contextual" },
  { value: "hypothesis", label: "Hipótesis" },
  { value: "discarded", label: "Descartado" },
];

export interface MemoryEntryEditFormProps {
  entry: MemoryEntry;
  submitting?: boolean;
  onSubmit: (values: UpdateMemoryEntryInput) => void;
  onCancel?: () => void;
}

/** Edición manual completa de una entrada ya existente (RF-04.6). */
export function MemoryEntryEditForm({
  entry,
  submitting = false,
  onSubmit,
  onCancel,
}: MemoryEntryEditFormProps) {
  const ids = useId();
  const [content, setContent] = useState(entry.content);
  const [entryType, setEntryType] = useState<MemoryEntryType>(entry.entry_type);
  const [status, setStatus] = useState<ManualMemoryStatus>(
    entry.status === "pending_approval" ? "stable" : (entry.status as ManualMemoryStatus),
  );
  const [error, setError] = useState<string | undefined>(undefined);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = content.trim();
    if (trimmed === "") {
      setError("El contenido es obligatorio.");
      return;
    }
    setError(undefined);
    onSubmit({ content: trimmed, entry_type: entryType, status });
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
      <FormField id={`${ids}-status`} label="Estado">
        <Select
          id={`${ids}-status`}
          value={status}
          onChange={(event) => setStatus(event.target.value as ManualMemoryStatus)}
        >
          {MANUAL_STATUSES.map((option) => (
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
          rows={4}
          autoFocus
        />
      </FormField>
      <p className="text-xs text-zinc-500 dark:text-zinc-400">
        El cambio queda registrado en el historial de esta entrada.
      </p>
      <div className="flex justify-end gap-2 pt-2">
        {onCancel ? (
          <Button type="button" variant="secondary" onClick={onCancel} disabled={submitting}>
            Cancelar
          </Button>
        ) : null}
        <Button type="submit" loading={submitting}>
          Guardar cambios
        </Button>
      </div>
    </form>
  );
}
