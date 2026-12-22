import { useId, useState } from "react";
import type { FormEvent } from "react";

import { Button } from "@/components/Button";
import { FormField } from "@/components/FormField";
import { Input } from "@/components/Input";
import { Textarea } from "@/components/Textarea";

export interface FandomFormValues {
  name: string;
  description: string;
  notes: string;
}

export interface FandomFormProps {
  initialValues?: Partial<FandomFormValues>;
  submitLabel?: string;
  submitting?: boolean;
  onSubmit: (values: FandomFormValues) => void;
  onCancel?: () => void;
}

const NAME_MAX = 200;

export function FandomForm({
  initialValues,
  submitLabel = "Crear fandom",
  submitting = false,
  onSubmit,
  onCancel,
}: FandomFormProps) {
  const ids = useId();
  const [name, setName] = useState(initialValues?.name ?? "");
  const [description, setDescription] = useState(initialValues?.description ?? "");
  const [notes, setNotes] = useState(initialValues?.notes ?? "");
  const [nameError, setNameError] = useState<string | undefined>(undefined);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = name.trim();
    if (trimmed === "") {
      setNameError("El nombre es obligatorio.");
      return;
    }
    if (trimmed.length > NAME_MAX) {
      setNameError(`El nombre no puede superar los ${NAME_MAX} caracteres.`);
      return;
    }
    setNameError(undefined);
    onSubmit({ name: trimmed, description: description.trim(), notes: notes.trim() });
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-4">
      <FormField id={`${ids}-name`} label="Nombre" required error={nameError}>
        <Input
          id={`${ids}-name`}
          value={name}
          invalid={Boolean(nameError)}
          onChange={(event) => setName(event.target.value)}
          placeholder="Nombre del fandom"
          autoFocus
        />
      </FormField>
      <FormField id={`${ids}-description`} label="Descripción" hint="Resumen breve (opcional).">
        <Textarea
          id={`${ids}-description`}
          value={description}
          onChange={(event) => setDescription(event.target.value)}
          placeholder="De qué trata este fandom"
        />
      </FormField>
      <FormField id={`${ids}-notes`} label="Notas">
        <Textarea
          id={`${ids}-notes`}
          value={notes}
          onChange={(event) => setNotes(event.target.value)}
          placeholder="Notas internas, sin presentarlas como canon"
        />
      </FormField>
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
