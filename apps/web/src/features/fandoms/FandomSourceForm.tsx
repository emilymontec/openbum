import { useId, useState } from "react";
import type { FormEvent } from "react";

import { Button } from "@/components/Button";
import { FormField } from "@/components/FormField";
import { Input } from "@/components/Input";
import { Select } from "@/components/Select";
import { Textarea } from "@/components/Textarea";

export interface FandomSourceFormValues {
  source_type: string;
  location: string;
  notes: string;
}

export interface FandomSourceFormProps {
  submitting?: boolean;
  onSubmit: (values: FandomSourceFormValues) => void;
  onCancel?: () => void;
}

const SOURCE_TYPES = [
  { value: "canon_work", label: "Obra canónica" },
  { value: "wiki", label: "Wiki" },
  { value: "document", label: "Documento propio" },
  { value: "url", label: "Enlace web" },
  { value: "other", label: "Otra" },
];

export function FandomSourceForm({ submitting = false, onSubmit, onCancel }: FandomSourceFormProps) {
  const ids = useId();
  const [sourceType, setSourceType] = useState("canon_work");
  const [location, setLocation] = useState("");
  const [notes, setNotes] = useState("");

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    onSubmit({ source_type: sourceType, location: location.trim(), notes: notes.trim() });
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-4">
      <FormField id={`${ids}-type`} label="Tipo de fuente">
        <Select id={`${ids}-type`} value={sourceType} onChange={(event) => setSourceType(event.target.value)}>
          {SOURCE_TYPES.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </Select>
      </FormField>
      <FormField id={`${ids}-location`} label="Ubicación" hint="Título, capítulo, URL u otra referencia.">
        <Input
          id={`${ids}-location`}
          value={location}
          onChange={(event) => setLocation(event.target.value)}
          placeholder="p. ej. Libro 3, capítulo 12"
          autoFocus
        />
      </FormField>
      <FormField id={`${ids}-notes`} label="Notas">
        <Textarea
          id={`${ids}-notes`}
          value={notes}
          onChange={(event) => setNotes(event.target.value)}
        />
      </FormField>
      <div className="flex justify-end gap-2 pt-2">
        {onCancel ? (
          <Button type="button" variant="secondary" onClick={onCancel} disabled={submitting}>
            Cancelar
          </Button>
        ) : null}
        <Button type="submit" loading={submitting}>
          Añadir fuente
        </Button>
      </div>
    </form>
  );
}
