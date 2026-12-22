import { useId, useState } from "react";
import type { FormEvent } from "react";

import { Button } from "@/components/Button";
import { FormField } from "@/components/FormField";
import { Input } from "@/components/Input";
import { Textarea } from "@/components/Textarea";

export interface ConversationFormValues {
  title: string;
  purpose: string;
}

export interface ConversationFormProps {
  initialValues?: Partial<ConversationFormValues>;
  submitLabel?: string;
  submitting?: boolean;
  onSubmit: (values: ConversationFormValues) => void;
  onCancel?: () => void;
}

const TITLE_MAX = 500;

/** Formulario de creación/edición de una conversación. */
export function ConversationForm({
  initialValues,
  submitLabel = "Crear conversación",
  submitting = false,
  onSubmit,
  onCancel,
}: ConversationFormProps) {
  const ids = useId();
  const [title, setTitle] = useState(initialValues?.title ?? "");
  const [purpose, setPurpose] = useState(initialValues?.purpose ?? "");
  const [titleError, setTitleError] = useState<string | undefined>(undefined);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = title.trim();
    if (trimmed === "") {
      setTitleError("El título es obligatorio.");
      return;
    }
    if (trimmed.length > TITLE_MAX) {
      setTitleError(`El título no puede superar los ${TITLE_MAX} caracteres.`);
      return;
    }
    setTitleError(undefined);
    onSubmit({ title: trimmed, purpose: purpose.trim() });
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-4">
      <FormField id={`${ids}-title`} label="Título" required error={titleError}>
        <Input
          id={`${ids}-title`}
          value={title}
          invalid={Boolean(titleError)}
          onChange={(event) => setTitle(event.target.value)}
          placeholder="Título de la conversación"
          autoFocus
        />
      </FormField>

      <FormField
        id={`${ids}-purpose`}
        label="Propósito o nota"
        hint="Ayuda a recordar para qué sirve esta conversación dentro del AU (opcional)."
      >
        <Textarea
          id={`${ids}-purpose`}
          value={purpose}
          onChange={(event) => setPurpose(event.target.value)}
          placeholder="Por ejemplo: explorar la relación entre dos personajes"
        />
      </FormField>

      <div className="flex justify-end gap-2 pt-2">
        {onCancel ? (
          <Button variant="secondary" onClick={onCancel} disabled={submitting}>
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
