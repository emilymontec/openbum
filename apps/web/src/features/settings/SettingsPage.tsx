import { useEffect, useId, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { Button } from "@/components/Button";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { FormField } from "@/components/FormField";
import { IconButton } from "@/components/IconButton";
import { Input } from "@/components/Input";
import { LoadingState } from "@/components/LoadingState";
import { PageHeader } from "@/components/PageHeader";
import { SaveStateIndicator } from "@/components/SaveStateIndicator";
import { AccountMenu } from "@/features/auth/AccountMenu";
import { useNotifications } from "@/hooks/useNotifications";
import { useSaveState } from "@/hooks/useSaveState";
import { describeApiError, generateRequestId } from "@/services/apiClient";
import { getSettings, updateSettings } from "@/services/settingsApi";
import { useAuthStore } from "@/stores/authStore";
import type { AppSettings, AppSettingsPatch } from "@/types/api";
import { formatDateTime, parseSettingValue, stringifySettingValue } from "@/utils/format";

interface SettingRow {
  id: string;
  key: string;
  valueText: string;
  original: string | number | boolean | null;
  isNew: boolean;
}

function toRows(settings: AppSettings): SettingRow[] {
  return Object.entries(settings).map(([key, value]) => ({
    id: generateRequestId(),
    key,
    valueText: stringifySettingValue(value),
    original: value,
    isNew: false,
  }));
}

/** Ajustes de aplicación (pares clave/valor de `/settings`). */
export function SettingsPage() {
  const ids = useId();
  const queryClient = useQueryClient();
  const { success, info, error: notifyError } = useNotifications();
  const saveState = useSaveState();
  const [rows, setRows] = useState<SettingRow[]>([]);
  const [keyErrors, setKeyErrors] = useState<Record<string, string>>({});
  const [lastUpdated, setLastUpdated] = useState<string | null>(null);

  const settingsQuery = useQuery({
    queryKey: ["settings"],
    queryFn: getSettings,
  });

  const account = useAuthStore((state) => state.account);

  useEffect(() => {
    if (settingsQuery.data) {
      setRows(toRows(settingsQuery.data));
      setLastUpdated(new Date().toISOString());
    }
  }, [settingsQuery.data]);

  const saveMutation = useMutation({
    mutationFn: (patch: AppSettingsPatch) => updateSettings(patch),
    onSuccess: () => {
      success("Ajustes actualizados.");
      setLastUpdated(new Date().toISOString());
      void queryClient.invalidateQueries({ queryKey: ["settings"] });
      saveState.reset();
    },
    onError: (err) => {
      saveState.markError(err);
      const { message, code } = describeApiError(err);
      notifyError(code ? `[${code}] ${message}` : message);
    },
  });

  function updateRow(id: string, changes: Partial<SettingRow>) {
    setRows((current) =>
      current.map((row) => (row.id === id ? { ...row, ...changes } : row)),
    );
  }

  function addRow() {
    setRows((current) => [
      ...current,
      {
        id: generateRequestId(),
        key: "",
        valueText: "",
        original: "",
        isNew: true,
      },
    ]);
  }

  function removeRow(id: string) {
    setRows((current) => current.filter((row) => row.id !== id));
  }

  function validate(): boolean {
    const errors: Record<string, string> = {};
    const seen = new Set<string>();
    for (const row of rows) {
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
    setKeyErrors(errors);
    return Object.keys(errors).length === 0;
  }

  function handleSave() {
    if (!validate()) {
      info("Revisa las claves marcadas antes de guardar.");
      return;
    }
    const patch: AppSettingsPatch = {};
    for (const row of rows) {
      const key = row.key.trim();
      const parsed = parseSettingValue(row.valueText);
      if (row.isNew || stringifySettingValue(parsed) !== stringifySettingValue(row.original)) {
        patch[key] = parsed;
      }
    }
    if (Object.keys(patch).length === 0) {
      info("No hay cambios que guardar.");
      return;
    }
    saveState.markSaving();
    saveMutation.mutate(patch);
  }

  return (
    <div>
      <PageHeader
        title="Ajustes"
        description="Pares clave/valor de configuración de aplicación. Se almacenan en la base de datos de control, no en datos narrativos, y nunca en el navegador."
        actions={
          <>
            <SaveStateIndicator status={saveState.status} detail={saveState.detail} />
            <Button onClick={handleSave} loading={saveMutation.isPending}>
              Guardar cambios
            </Button>
          </>
        }
      />

      <section className="mb-6 rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900">
        <h2 className="mb-3 text-sm font-semibold text-zinc-800 dark:text-zinc-100">Cuenta</h2>
        <dl className="grid gap-3 text-sm sm:grid-cols-2">
          <div>
            <dt className="text-zinc-500 dark:text-zinc-400">Correo electrónico</dt>
            <dd className="text-zinc-900 dark:text-zinc-100">{account?.email ?? "—"}</dd>
          </div>
          <div>
            <dt className="text-zinc-500 dark:text-zinc-400">Nombre visible</dt>
            <dd className="text-zinc-900 dark:text-zinc-100">{account?.display_name || "—"}</dd>
          </div>
          <div>
            <dt className="text-zinc-500 dark:text-zinc-400">Cuenta creada</dt>
            <dd className="text-zinc-900 dark:text-zinc-100">
              {formatDateTime(account?.created_at)}
            </dd>
          </div>
          <div>
            <dt className="text-zinc-500 dark:text-zinc-400">Último acceso</dt>
            <dd className="text-zinc-900 dark:text-zinc-100">
              {formatDateTime(account?.last_login_at)}
            </dd>
          </div>
        </dl>
        <div className="mt-4 border-t border-zinc-200 pt-4 dark:border-zinc-800">
          <AccountMenu />
        </div>
      </section>

      {settingsQuery.isPending ? <LoadingState label="Cargando ajustes…" /> : null}

      {settingsQuery.isError ? (
        <ErrorState
          message={describeApiError(settingsQuery.error).message}
          code={describeApiError(settingsQuery.error).code}
          onRetry={() => void settingsQuery.refetch()}
        />
      ) : null}

      {settingsQuery.isSuccess ? (
        <div className="space-y-4">
          <p className="text-sm text-zinc-500 dark:text-zinc-400">
            Los valores se interpretan como texto salvo que coincidan con un número, «true» o
            «false», que se envían con su tipo natural.
            {lastUpdated ? ` Última sincronización: ${formatDateTime(lastUpdated)}.` : null}
          </p>

          {rows.length === 0 ? (
            <EmptyState
              title="No hay ajustes configurados"
              description="Añade el primer par clave/valor para establecer la configuración de la aplicación."
              action={<Button onClick={addRow}>Añadir ajuste</Button>}
            />
          ) : (
            <>
              <ul className="space-y-3">
                {rows.map((row) => (
                  <li
                    key={row.id}
                    className="grid gap-3 rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900 sm:grid-cols-[1fr_1fr_auto] sm:items-end"
                  >
                    <FormField
                      id={`${ids}-key-${row.id}`}
                      label="Clave"
                      required
                      error={keyErrors[row.id]}
                    >
                      <Input
                        id={`${ids}-key-${row.id}`}
                        value={row.key}
                        readOnly={!row.isNew}
                        invalid={Boolean(keyErrors[row.id])}
                        onChange={(event) => updateRow(row.id, { key: event.target.value })}
                        placeholder="clave.de.configuracion"
                      />
                    </FormField>

                    <FormField
                      id={`${ids}-value-${row.id}`}
                      label="Valor"
                      hint={row.isNew ? "Se añadirá con esta clave." : undefined}
                    >
                      <Input
                        id={`${ids}-value-${row.id}`}
                        value={row.valueText}
                        onChange={(event) => updateRow(row.id, { valueText: event.target.value })}
                        placeholder="valor"
                      />
                    </FormField>

                    <div className="flex justify-end sm:pb-1">
                      <IconButton
                        label={`Eliminar el ajuste ${row.key || "nuevo"}`}
                        onClick={() => removeRow(row.id)}
                      >
                        <span aria-hidden="true">✕</span>
                      </IconButton>
                    </div>
                  </li>
                ))}
              </ul>

              <div className="flex flex-wrap items-center justify-between gap-2">
                <Button variant="secondary" onClick={addRow}>
                  Añadir ajuste
                </Button>
              </div>
            </>
          )}
        </div>
      ) : null}
    </div>
  );
}
