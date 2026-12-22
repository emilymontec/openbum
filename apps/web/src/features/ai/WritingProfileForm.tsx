import { useState } from "react";

import { Button } from "@/components/Button";
import { Checkbox } from "@/components/Checkbox";
import { FormField } from "@/components/FormField";
import { Input } from "@/components/Input";
import { Textarea } from "@/components/Textarea";
import type { AiWritingProfile, WritingProfileStyleFields } from "@/types/ai";

export interface WritingProfileFormValues extends WritingProfileStyleFields {
  name: string;
  description: string;
  is_default: boolean;
}

export interface WritingProfileFormProps {
  initialProfile?: AiWritingProfile;
  submitting?: boolean;
  onSubmit: (values: WritingProfileFormValues) => void;
  onCancel: () => void;
}

const STYLE_FIELDS: Array<{ key: keyof WritingProfileStyleFields; label: string; hint?: string }> = [
  { key: "tone", label: "Tono" },
  { key: "point_of_view", label: "Punto de vista" },
  { key: "verb_tense", label: "Tiempo verbal" },
  { key: "pacing", label: "Ritmo" },
  { key: "detail_level", label: "Nivel de detalle" },
  { key: "dialogue_style", label: "Estilo de diálogo" },
  { key: "emotional_intensity", label: "Intensidad emocional" },
  { key: "length_preference", label: "Extensión preferida" },
];

function initialValues(profile?: AiWritingProfile): WritingProfileFormValues {
  const base: WritingProfileFormValues = {
    name: profile?.name ?? "",
    description: profile?.description ?? "",
    is_default: profile?.is_default ?? false,
  };
  for (const field of STYLE_FIELDS) {
    base[field.key] = profile?.[field.key] ?? "";
  }
  return base;
}

/**
 * Formulario de alta/edición de un perfil de escritura global (Fase 8, ADR-0020).
 *
 * Estos perfiles son la capa más general de preferencias de estilo: una Historia puede
 * anularlas desde su configuración, y una conversación puede anularlas de forma temporal
 * al orquestar una respuesta. Ningún campo de estilo es obligatorio: dejarlo vacío significa
 * que esa capa no define ese aspecto del estilo.
 */
export function WritingProfileForm({
  initialProfile,
  submitting = false,
  onSubmit,
  onCancel,
}: WritingProfileFormProps) {
  const [values, setValues] = useState<WritingProfileFormValues>(initialValues(initialProfile));

  function setField<K extends keyof WritingProfileFormValues>(key: K, value: WritingProfileFormValues[K]) {
    setValues((prev) => ({ ...prev, [key]: value }));
  }

  return (
    <form
      className="space-y-4"
      onSubmit={(event) => {
        event.preventDefault();
        onSubmit(values);
      }}
    >
      <FormField id="writing-profile-name" label="Nombre" required>
        <Input
          id="writing-profile-name"
          value={values.name}
          required
          onChange={(event) => setField("name", event.target.value)}
        />
      </FormField>

      <FormField
        id="writing-profile-description"
        label="Descripción"
        hint="Opcional. Ayuda a distinguir este perfil de otros similares."
      >
        <Textarea
          id="writing-profile-description"
          rows={2}
          value={values.description}
          onChange={(event) => setField("description", event.target.value)}
        />
      </FormField>

      <Checkbox
        id="writing-profile-default"
        label="Usar como perfil por defecto cuando no se indique otro"
        checked={values.is_default}
        onChange={(event) => setField("is_default", event.target.checked)}
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        {STYLE_FIELDS.map((field) => (
          <FormField key={field.key} id={`writing-profile-${field.key}`} label={field.label} hint={field.hint}>
            <Input
              id={`writing-profile-${field.key}`}
              value={values[field.key] ?? ""}
              onChange={(event) => setField(field.key, event.target.value)}
            />
          </FormField>
        ))}
      </div>

      <div className="flex justify-end gap-2 pt-2">
        <Button type="button" variant="secondary" onClick={onCancel}>
          Cancelar
        </Button>
        <Button type="submit" loading={submitting}>
          Guardar perfil
        </Button>
      </div>
    </form>
  );
}
