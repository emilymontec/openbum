import { useId, useState } from "react";
import type { FormEvent } from "react";

import { Button } from "@/components/Button";
import { FormField } from "@/components/FormField";
import { Input } from "@/components/Input";
import { Select } from "@/components/Select";
import { Textarea } from "@/components/Textarea";
import type { StorageNode } from "@/types/node";

export interface StoryFormValues {
  title: string;
  description: string;
  language: string;
  node_id: string;
}

export interface StoryFormProps {
  initialValues?: Partial<StoryFormValues>;
  nodes?: StorageNode[];
  submitLabel?: string;
  submitting?: boolean;
  onSubmit: (values: StoryFormValues) => void;
  onCancel?: () => void;
}

interface FormErrors {
  title?: string;
  description?: string;
}

const LANGUAGE_OPTIONS = [
  { value: "es", label: "Español" },
  { value: "en", label: "Inglés" },
  { value: "fr", label: "Francés" },
  { value: "de", label: "Alemán" },
  { value: "pt", label: "Portugués" },
];

const TITLE_MAX = 200;
const DESCRIPTION_MAX = 5000;

/** Formulario de creación de una Historia (validación mínima en cliente). */
export function StoryForm({
  initialValues,
  nodes = [],
  submitLabel = "Crear Historia",
  submitting = false,
  onSubmit,
  onCancel,
}: StoryFormProps) {
  const ids = useId();
  const [title, setTitle] = useState(initialValues?.title ?? "");
  const [description, setDescription] = useState(initialValues?.description ?? "");
  const [language, setLanguage] = useState(initialValues?.language ?? "es");
  const [nodeId, setNodeId] = useState(initialValues?.node_id ?? "");
  const [errors, setErrors] = useState<FormErrors>({});

  function validate(): FormErrors {
    const nextErrors: FormErrors = {};
    const trimmedTitle = title.trim();
    if (trimmedTitle === "") {
      nextErrors.title = "El título es obligatorio.";
    } else if (trimmedTitle.length > TITLE_MAX) {
      nextErrors.title = `El título no puede superar los ${TITLE_MAX} caracteres.`;
    }
    if (description.length > DESCRIPTION_MAX) {
      nextErrors.description = `La descripción no puede superar los ${DESCRIPTION_MAX} caracteres.`;
    }
    return nextErrors;
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const nextErrors = validate();
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) {
      return;
    }
    onSubmit({
      title: title.trim(),
      description: description.trim(),
      language,
      node_id: nodeId,
    });
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-4">
      <FormField id={`${ids}-title`} label="Título" required error={errors.title}>
        <Input
          id={`${ids}-title`}
          value={title}
          invalid={Boolean(errors.title)}
          onChange={(event) => setTitle(event.target.value)}
          placeholder="Título de la Historia"
          autoFocus
        />
      </FormField>

      <FormField
        id={`${ids}-description`}
        label="Descripción"
        error={errors.description}
        hint="Resumen breve del universo alternativo (opcional)."
      >
        <Textarea
          id={`${ids}-description`}
          value={description}
          invalid={Boolean(errors.description)}
          onChange={(event) => setDescription(event.target.value)}
          placeholder="Describe la premisa de la Historia"
        />
      </FormField>

      <FormField id={`${ids}-language`} label="Idioma">
        <Select
          id={`${ids}-language`}
          value={language}
          onChange={(event) => setLanguage(event.target.value)}
        >
          {LANGUAGE_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </Select>
      </FormField>

      <FormField
        id={`${ids}-node`}
        label="Nodo de almacenamiento"
        hint="Si no se elige un nodo, se aplica la política de enrutamiento configurada."
      >
        <Select id={`${ids}-node`} value={nodeId} onChange={(event) => setNodeId(event.target.value)}>
          <option value="">Asignar automáticamente</option>
          {nodes.map((node) => (
            <option key={node.id} value={node.id}>
              {node.name} ({node.state})
            </option>
          ))}
        </Select>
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
