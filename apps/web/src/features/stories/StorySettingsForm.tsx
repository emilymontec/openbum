import { useEffect, useId, useState } from "react";

import { Button } from "@/components/Button";
import { ErrorState } from "@/components/ErrorState";
import { FormField } from "@/components/FormField";
import { IconButton } from "@/components/IconButton";
import { Input } from "@/components/Input";
import { LoadingState } from "@/components/LoadingState";
import { SaveStateIndicator } from "@/components/SaveStateIndicator";
import { useNotifications } from "@/hooks/useNotifications";
import { useSaveState } from "@/hooks/useSaveState";
import { describeApiError, generateRequestId } from "@/services/apiClient";
import type { StorySettings } from "@/types/story";
import { parseSettingValue, stringifySettingValue } from "@/utils/format";

import { useStorySettings, useUpdateStorySettings } from "./hooks";

type SectionKey = "general_instructions" | "writing_preferences" | "ai_config";

interface SectionConfig {
  key: SectionKey;
  title: string;
  description: string;
}

const SECTIONS: SectionConfig[] = [
  {
    key: "general_instructions",
    title: "Instrucciones generales",
    description: "Reglas y contexto del universo alternativo que la IA deberá respetar.",
  },
  {
    key: "writing_preferences",
    title: "Preferencias de escritura",
    description: "Tono, estilo, longitud y formato deseados para las respuestas.",
  },
  {
    key: "ai_config",
    title: "Configuración de IA",
    description: "Parámetros propios del proveedor o del modelo (sin secretos).",
  },
];

interface SettingsRow {
  id: string;
  key: string;
  valueText: string;
}

type SectionsState = Record<SectionKey, SettingsRow[]>;

function settingValueToText(value: unknown): string {
  if (
    value === null ||
    typeof value === "string" ||
    typeof value === "number" ||
    typeof value === "boolean"
  ) {
    return stringifySettingValue(value);
  }
  return JSON.stringify(value) ?? "null";
}

function rowsFromDict(dict: Record<string, unknown>): SettingsRow[] {
  return Object.entries(dict).map(([key, value]) => ({
    id: generateRequestId(),
    key,
    valueText: settingValueToText(value),
  }));
}

function dictFromRows(rows: SettingsRow[]): Record<string, unknown> {
  const result: Record<string, unknown> = {};
  for (const row of rows) {
    const key = row.key.trim();
    if (key !== "") {
      result[key] = parseSettingValue(row.valueText);
    }
  }
  return result;
}

function toSections(settings: StorySettings): SectionsState {
  return {
    general_instructions: rowsFromDict(settings.general_instructions),
    writing_preferences: rowsFromDict(settings.writing_preferences),
    ai_config: rowsFromDict(settings.ai_config),
  };
}

function emptySections(): SectionsState {
  return { general_instructions: [], writing_preferences: [], ai_config: [] };
}

export interface StorySettingsFormProps {
  storyId: string;
}

/** Ajustes por Historia: configuración estructurada del AU (RF-02.1). */
export function StorySettingsForm({ storyId }: StorySettingsFormProps) {
  const ids = useId();
  const { success, error: notifyError } = useNotifications();
  const saveState = useSaveState();

  const settingsQuery = useStorySettings(storyId);
  const updateMutation = useUpdateStorySettings(storyId);

  const [sections, setSections] = useState<SectionsState>(emptySections);
  const [keyErrors, setKeyErrors] = useState<Record<string, string>>({});

  useEffect(() => {
    if (settingsQuery.data) {
      setSections(toSections(settingsQuery.data));
    }
  }, [settingsQuery.data]);

  function addRow(section: SectionKey) {
    setSections((current) => ({
      ...current,
      [section]: [
        ...current[section],
        { id: generateRequestId(), key: "", valueText: "" },
      ],
    }));
  }

  function updateRow(section: SectionKey, id: string, changes: Partial<SettingsRow>) {
    setSections((current) => ({
      ...current,
      [section]: current[section].map((row) =>
        row.id === id ? { ...row, ...changes } : row,
      ),
    }));
  }

  function removeRow(section: SectionKey, id: string) {
    setSections((current) => ({
      ...current,
      [section]: current[section].filter((row) => row.id !== id),
    }));
  }

  function validate(): boolean {
    const errors: Record<string, string> = {};
    for (const section of SECTIONS) {
      const seen = new Set<string>();
      for (const row of sections[section.key]) {
        const key = row.key.trim();
        if (key === "") {
          errors[row.id] = "La clave es obligatoria.";
          continue;
        }
        if (seen.has(key)) {
          errors[row.id] = "La clave está duplicada.";
          continue;
        }
        seen.add(key);
      }
    }
    setKeyErrors(errors);
    return Object.keys(errors).length === 0;
  }

  async function handleSave() {
    if (!validate()) {
      notifyError("Revisa las claves marcadas antes de guardar.");
      return;
    }
    saveState.markSaving();
    try {
      const response = await updateMutation.mutateAsync({
        general_instructions: dictFromRows(sections.general_instructions),
        writing_preferences: dictFromRows(sections.writing_preferences),
        ai_config: dictFromRows(sections.ai_config),
      });
      saveState.markConfirmed(response.persistence);
      if (response.persistence?.confirmed) {
        success("Ajustes de la Historia guardados y confirmados por el servidor.");
      } else {
        notifyError(
          "El servidor no confirmó la persistencia de los ajustes. No se puede afirmar que estén guardados.",
        );
      }
    } catch (err) {
      saveState.markError(err);
      const { message, code } = describeApiError(err);
      notifyError(code ? `[${code}] ${message}` : message);
    }
  }

  if (settingsQuery.isPending) {
    return <LoadingState label="Cargando ajustes de la Historia…" />;
  }

  if (settingsQuery.isError) {
    return (
      <ErrorState
        message={describeApiError(settingsQuery.error).message}
        code={describeApiError(settingsQuery.error).code}
        onRetry={() => void settingsQuery.refetch()}
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <p className="max-w-3xl text-sm text-zinc-500 dark:text-zinc-400">
          La configuración se guarda por Historia en su nodo de almacenamiento. Los valores
          se interpretan como texto salvo que coincidan con un número, «true» o «false».
        </p>
        <div className="flex items-center gap-2">
          <SaveStateIndicator status={saveState.status} detail={saveState.detail} />
          <Button loading={updateMutation.isPending} onClick={() => void handleSave()}>
            Guardar ajustes
          </Button>
        </div>
      </div>

      {SECTIONS.map((section) => (
        <fieldset
          key={section.key}
          className="space-y-3 rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900"
        >
          <legend className="px-1 text-sm font-semibold text-zinc-800 dark:text-zinc-100">
            {section.title}
          </legend>
          <p className="text-xs text-zinc-500 dark:text-zinc-400">{section.description}</p>

          {sections[section.key].length === 0 ? (
            <p className="text-sm text-zinc-500 dark:text-zinc-400">
              Sin valores configurados en esta sección.
            </p>
          ) : (
            <ul className="space-y-3">
              {sections[section.key].map((row) => (
                <li
                  key={row.id}
                  className="grid gap-3 sm:grid-cols-[1fr_1fr_auto] sm:items-end"
                >
                  <FormField
                    id={`${ids}-${section.key}-key-${row.id}`}
                    label="Clave"
                    required
                    error={keyErrors[row.id]}
                  >
                    <Input
                      id={`${ids}-${section.key}-key-${row.id}`}
                      value={row.key}
                      invalid={Boolean(keyErrors[row.id])}
                      onChange={(event) =>
                        updateRow(section.key, row.id, { key: event.target.value })
                      }
                      placeholder="clave.de.configuracion"
                    />
                  </FormField>
                  <FormField id={`${ids}-${section.key}-value-${row.id}`} label="Valor">
                    <Input
                      id={`${ids}-${section.key}-value-${row.id}`}
                      value={row.valueText}
                      onChange={(event) =>
                        updateRow(section.key, row.id, { valueText: event.target.value })
                      }
                      placeholder="valor"
                    />
                  </FormField>
                  <div className="flex justify-end sm:pb-1">
                    <IconButton
                      label={`Eliminar el ajuste ${row.key || "nuevo"}`}
                      onClick={() => removeRow(section.key, row.id)}
                    >
                      <span aria-hidden="true">✕</span>
                    </IconButton>
                  </div>
                </li>
              ))}
            </ul>
          )}

          <Button variant="secondary" size="sm" onClick={() => addRow(section.key)}>
            Añadir valor a «{section.title}»
          </Button>
        </fieldset>
      ))}
    </div>
  );
}
