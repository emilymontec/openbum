import { useEffect, useId, useState } from "react";

import { Button } from "./Button";
import { FormField } from "./FormField";
import { IconButton } from "./IconButton";
import { Input } from "./Input";
import { generateRequestId } from "@/services/apiClient";
import { parseSettingValue, stringifySettingValue } from "@/utils/format";

interface Row {
  id: string;
  key: string;
  valueText: string;
}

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

function rowsFromDict(dict: Record<string, unknown>): Row[] {
  return Object.entries(dict).map(([key, value]) => ({
    id: generateRequestId(),
    key,
    valueText: settingValueToText(value),
  }));
}

function dictFromRows(rows: Row[]): Record<string, unknown> {
  const result: Record<string, unknown> = {};
  for (const row of rows) {
    const key = row.key.trim();
    if (key !== "") {
      result[key] = parseSettingValue(row.valueText);
    }
  }
  return result;
}

export interface KeyValueEditorProps {
  value: Record<string, unknown>;
  onChange: (next: Record<string, unknown>) => void;
  addLabel?: string;
  emptyHint?: string;
  keyPlaceholder?: string;
  valuePlaceholder?: string;
}

/**
 * Editor de pares clave/valor libres para campos JSONB sin esquema fijo
 * (``profile``, ``overrides``). Reutiliza el mismo patrón que
 * ``StorySettingsForm`` para los ajustes de la Historia.
 */
export function KeyValueEditor({
  value,
  onChange,
  addLabel = "Añadir campo",
  emptyHint = "Sin campos añadidos todavía.",
  keyPlaceholder = "campo",
  valuePlaceholder = "valor",
}: KeyValueEditorProps) {
  const ids = useId();
  const [rows, setRows] = useState<Row[]>(() => rowsFromDict(value));
  const [didInit, setDidInit] = useState(false);

  // Solo se vuelve a sincronizar con `value` la primera vez que llega data
  // real (por ejemplo, al cargar un personaje existente); evita pisar lo que
  // el usuario está escribiendo en cada notificación de `onChange`.
  useEffect(() => {
    if (!didInit && Object.keys(value).length > 0) {
      setRows(rowsFromDict(value));
      setDidInit(true);
    }
  }, [value, didInit]);

  function emit(nextRows: Row[]) {
    setRows(nextRows);
    onChange(dictFromRows(nextRows));
  }

  function addRow() {
    emit([...rows, { id: generateRequestId(), key: "", valueText: "" }]);
  }

  function updateRow(id: string, changes: Partial<Row>) {
    emit(rows.map((row) => (row.id === id ? { ...row, ...changes } : row)));
  }

  function removeRow(id: string) {
    emit(rows.filter((row) => row.id !== id));
  }

  return (
    <div className="space-y-3">
      {rows.length === 0 ? (
        <p className="text-sm text-zinc-500 dark:text-zinc-400">{emptyHint}</p>
      ) : (
        <ul className="space-y-3">
          {rows.map((row) => (
            <li key={row.id} className="grid gap-3 sm:grid-cols-[1fr_1fr_auto] sm:items-end">
              <FormField id={`${ids}-key-${row.id}`} label="Campo">
                <Input
                  id={`${ids}-key-${row.id}`}
                  value={row.key}
                  onChange={(event) => updateRow(row.id, { key: event.target.value })}
                  placeholder={keyPlaceholder}
                />
              </FormField>
              <FormField id={`${ids}-value-${row.id}`} label="Valor">
                <Input
                  id={`${ids}-value-${row.id}`}
                  value={row.valueText}
                  onChange={(event) => updateRow(row.id, { valueText: event.target.value })}
                  placeholder={valuePlaceholder}
                />
              </FormField>
              <div className="flex justify-end sm:pb-1">
                <IconButton
                  label={`Eliminar el campo ${row.key || "nuevo"}`}
                  onClick={() => removeRow(row.id)}
                >
                  <span aria-hidden="true">✕</span>
                </IconButton>
              </div>
            </li>
          ))}
        </ul>
      )}
      <Button type="button" variant="secondary" size="sm" onClick={addRow}>
        {addLabel}
      </Button>
    </div>
  );
}
