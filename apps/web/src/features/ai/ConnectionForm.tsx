import { useId, useState } from "react";
import type { FormEvent } from "react";

import { Button } from "@/components/Button";
import { Checkbox } from "@/components/Checkbox";
import { FormField } from "@/components/FormField";
import { Input } from "@/components/Input";
import { Select } from "@/components/Select";
import type { ModelConnection } from "@/types/ai";
import { PROVIDER_LABELS, PROVIDER_OPTIONS } from "@/types/ai";

export interface ConnectionFormValues {
  name: string;
  provider: string;
  base_url: string;
  api_key: string;
  is_local: boolean;
  enabled: boolean;
  /** Si es `true`, se solicita eliminar la credencial almacenada al editar. */
  clear_api_key: boolean;
}

export interface ConnectionFormProps {
  initialConnection?: ModelConnection;
  submitLabel?: string;
  submitting?: boolean;
  onSubmit: (values: ConnectionFormValues) => void;
  onCancel?: () => void;
}

/**
 * Formulario de alta/edición de una conexión de IA.
 *
 * La credencial nunca se rellena con su valor: al editar solo se indica si hay
 * una guardada y se puede reemplazar o eliminar (RF-08.4).
 */
export function ConnectionForm({
  initialConnection,
  submitLabel,
  submitting = false,
  onSubmit,
  onCancel,
}: ConnectionFormProps) {
  const ids = useId();
  const editing = Boolean(initialConnection);

  const [name, setName] = useState(initialConnection?.name ?? "");
  const [provider, setProvider] = useState<string>(initialConnection?.provider ?? "ollama");
  const [baseUrl, setBaseUrl] = useState(initialConnection?.base_url ?? "");
  const [apiKey, setApiKey] = useState("");
  const [isLocal, setIsLocal] = useState(initialConnection?.is_local ?? true);
  const [enabled, setEnabled] = useState(initialConnection?.enabled ?? true);
  const [clearApiKey, setClearApiKey] = useState(false);
  const [error, setError] = useState<string | undefined>(undefined);

  function handleProviderChange(value: string) {
    setProvider(value);
    // Ollama es siempre local; el proveedor remoto compatible deja de serlo.
    setIsLocal(value === "ollama");
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (name.trim() === "") {
      setError("El nombre es obligatorio.");
      return;
    }
    if (baseUrl.trim() === "") {
      setError("La URL base es obligatoria.");
      return;
    }
    setError(undefined);
    onSubmit({
      name: name.trim(),
      provider,
      base_url: baseUrl.trim(),
      api_key: apiKey.trim(),
      is_local: isLocal,
      enabled,
      clear_api_key: clearApiKey,
    });
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-4">
      <FormField id={`${ids}-name`} label="Nombre" required error={error}>
        <Input
          id={`${ids}-name`}
          value={name}
          invalid={Boolean(error)}
          placeholder="Por ejemplo: Ollama local"
          onChange={(event) => setName(event.target.value)}
          autoFocus
        />
      </FormField>

      <FormField
        id={`${ids}-provider`}
        label="Proveedor"
        hint="Ollama se ejecuta en tu equipo; el proveedor compatible con OpenAI puede ser local o remoto."
      >
        <Select
          id={`${ids}-provider`}
          value={provider}
          onChange={(event) => handleProviderChange(event.target.value)}
        >
          {PROVIDER_OPTIONS.map((option) => (
            <option key={option} value={option}>
              {PROVIDER_LABELS[option]}
            </option>
          ))}
        </Select>
      </FormField>

      <FormField
        id={`${ids}-base-url`}
        label="URL base"
        required
        hint="Dirección del servicio, por ejemplo http://127.0.0.1:11434"
      >
        <Input
          id={`${ids}-base-url`}
          value={baseUrl}
          invalid={Boolean(error)}
          placeholder="http://127.0.0.1:11434"
          onChange={(event) => setBaseUrl(event.target.value)}
        />
      </FormField>

      <FormField
        id={`${ids}-api-key`}
        label="Credencial (API key)"
        hint={
          editing
            ? initialConnection?.has_api_key
              ? "Ya hay una credencial guardada. Escribe una nueva para reemplazarla."
              : "No hay credencial guardada."
            : "Opcional para proveedores locales. Se guarda cifrada y no se vuelve a mostrar."
        }
      >
        <Input
          id={`${ids}-api-key`}
          type="password"
          autoComplete="off"
          value={apiKey}
          placeholder={editing && initialConnection?.has_api_key ? "••••••••" : "Opcional"}
          onChange={(event) => {
            setApiKey(event.target.value);
            if (event.target.value !== "") {
              setClearApiKey(false);
            }
          }}
        />
      </FormField>

      {editing && initialConnection?.has_api_key ? (
        <Checkbox
          id={`${ids}-clear-key`}
          label="Eliminar la credencial guardada"
          checked={clearApiKey}
          disabled={apiKey.trim() !== ""}
          onChange={(event) => setClearApiKey(event.target.checked)}
        />
      ) : null}

      <div className="space-y-2">
        <Checkbox
          id={`${ids}-local`}
          label="Es una conexión local (los datos no salen del equipo)"
          checked={isLocal}
          onChange={(event) => setIsLocal(event.target.checked)}
        />
        <Checkbox
          id={`${ids}-enabled`}
          label="Conexión activa"
          checked={enabled}
          onChange={(event) => setEnabled(event.target.checked)}
        />
      </div>

      <div className="flex justify-end gap-2 pt-2">
        {onCancel ? (
          <Button variant="secondary" onClick={onCancel} disabled={submitting}>
            Cancelar
          </Button>
        ) : null}
        <Button type="submit" loading={submitting}>
          {submitLabel ?? (editing ? "Guardar cambios" : "Registrar conexión")}
        </Button>
      </div>
    </form>
  );
}
