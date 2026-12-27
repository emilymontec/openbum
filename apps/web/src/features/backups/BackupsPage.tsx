import { useEffect, useId, useState } from "react";
import { useQuery } from "@tanstack/react-query";

import { Badge } from "@/components/Badge";
import { Button } from "@/components/Button";
import { Checkbox } from "@/components/Checkbox";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { FormField } from "@/components/FormField";
import { Input } from "@/components/Input";
import { LoadingState } from "@/components/LoadingState";
import { Notice } from "@/components/Notice";
import { PageHeader } from "@/components/PageHeader";
import { Select } from "@/components/Select";
import { Table } from "@/components/Table";
import type { Column } from "@/components/Table";
import { useConfirm } from "@/hooks/useConfirm";
import { useNotifications } from "@/hooks/useNotifications";
import { describeApiError, generateRequestId } from "@/services/apiClient";
import { listStories } from "@/services/storiesApi";
import type { Backup, BackupScope, BackupVerification } from "@/types/backups";
import { BACKUP_SCOPE_LABELS, BACKUP_STATUS_LABELS } from "@/types/backups";
import { formatBytes, formatDateTime } from "@/utils/format";

import {
  useBackupSettings,
  useBackups,
  useCreateBackup,
  useDeleteBackup,
  useRestoreBackup,
  useRunScheduledBackup,
  useUpdateBackupSettings,
  useVerifyBackup,
} from "./hooks";

const SCOPE_OPTIONS = Object.keys(BACKUP_SCOPE_LABELS) as BackupScope[];

function statusVariant(status: Backup["status"]) {
  switch (status) {
    case "completed":
      return "success" as const;
    case "failed":
      return "danger" as const;
    case "running":
      return "info" as const;
    default:
      return "neutral" as const;
  }
}

function validNonNegativeInt(raw: string): number | null {
  if (raw.trim() === "") {
    return null;
  }
  const parsed = Number(raw);
  return Number.isInteger(parsed) && parsed >= 0 ? parsed : NaN;
}

/** Copias de seguridad: política automática, copia manual, verificación y restauración. */
export function BackupsPage() {
  const ids = useId();
  const { success, error: notifyError } = useNotifications();
  const confirm = useConfirm();

  const settingsQuery = useBackupSettings();
  const backupsQuery = useBackups({ limit: 50 });
  const storiesQuery = useQuery({
    queryKey: ["stories", "list", { limit: 200 }],
    queryFn: () => listStories({ limit: 200 }),
  });

  const updateSettings = useUpdateBackupSettings();
  const createBackup = useCreateBackup();
  const runScheduled = useRunScheduledBackup();
  const verifyBackup = useVerifyBackup();
  const restoreBackup = useRestoreBackup();
  const deleteBackup = useDeleteBackup();

  // --- Política de copias automáticas ---
  const [autoEnabled, setAutoEnabled] = useState(false);
  const [intervalHours, setIntervalHours] = useState("24");
  const [retention, setRetention] = useState("7");
  const [autoScope, setAutoScope] = useState<BackupScope>("full");
  const [intervalError, setIntervalError] = useState<string | undefined>(undefined);
  const [retentionError, setRetentionError] = useState<string | undefined>(undefined);

  // --- Copia manual ---
  const [scope, setScope] = useState<BackupScope>("story");
  const [storyId, setStoryId] = useState("");
  const [includeReadable, setIncludeReadable] = useState(true);
  const [storyError, setStoryError] = useState<string | undefined>(undefined);

  const [verifications, setVerifications] = useState<Record<string, BackupVerification>>({});

  useEffect(() => {
    if (settingsQuery.data) {
      setAutoEnabled(settingsQuery.data.auto_enabled);
      setIntervalHours(String(settingsQuery.data.interval_hours));
      setRetention(String(settingsQuery.data.retention));
      setAutoScope(settingsQuery.data.scope);
    }
  }, [settingsQuery.data]);

  function handleSaveSettings() {
    const hours = validNonNegativeInt(intervalHours);
    const keep = validNonNegativeInt(retention);
    let valid = true;
    if (hours === null || Number.isNaN(hours) || hours < 1) {
      setIntervalError("Introduce un intervalo de al menos 1 hora.");
      valid = false;
    } else {
      setIntervalError(undefined);
    }
    if (keep === null || Number.isNaN(keep)) {
      setRetentionError("Introduce un número entero de copias a conservar (0 para no purgar).");
      valid = false;
    } else {
      setRetentionError(undefined);
    }
    if (!valid || hours === null || keep === null) {
      return;
    }
    updateSettings.mutate(
      {
        auto_enabled: autoEnabled,
        interval_hours: hours,
        retention: keep,
        scope: autoScope,
      },
      {
        onSuccess: () => success("Política de copias actualizada."),
        onError: (err) => {
          const { message, code } = describeApiError(err);
          notifyError(code ? `[${code}] ${message}` : message);
        },
      },
    );
  }

  function handleRunScheduled() {
    runScheduled.mutate(undefined, {
      onSuccess: (backup) => {
        if (backup) {
          success(`Copia automática creada (${BACKUP_SCOPE_LABELS[backup.scope]}).`);
        } else {
          success("Todavía no toca ejecutar la copia automática.");
        }
      },
      onError: (err) => {
        const { message, code } = describeApiError(err);
        notifyError(code ? `[${code}] ${message}` : message);
      },
    });
  }

  function handleCreate() {
    if (scope === "story" && storyId.trim() === "") {
      setStoryError("Selecciona la Historia que quieres copiar.");
      return;
    }
    setStoryError(undefined);
    const keep = validNonNegativeInt(retention);
    createBackup.mutate(
      {
        input: {
          scope,
          story_ids: scope === "story" ? [storyId] : [],
          retention: keep !== null && !Number.isNaN(keep) ? keep : null,
          include_readable: includeReadable,
        },
        idempotencyKey: generateRequestId(),
      },
      {
        onSuccess: (backup) =>
          success(
            `Copia creada (${BACKUP_SCOPE_LABELS[backup.scope]}, ${formatBytes(backup.size_bytes)}).`,
          ),
        onError: (err) => {
          const { message, code } = describeApiError(err);
          notifyError(code ? `[${code}] ${message}` : message);
        },
      },
    );
  }

  function handleVerify(backup: Backup) {
    verifyBackup.mutate(backup.id, {
      onSuccess: (result) => {
        setVerifications((current) => ({ ...current, [backup.id]: result }));
        if (result.ok) {
          success("La copia supera la verificación de integridad.");
        } else {
          notifyError(result.reason ?? "La copia no supera la verificación de integridad.");
        }
      },
      onError: (err) => {
        const { message, code } = describeApiError(err);
        notifyError(code ? `[${code}] ${message}` : message);
      },
    });
  }

  async function handleRestore(backup: Backup) {
    const confirmed = await confirm({
      title: "Restaurar copia de seguridad",
      message:
        "La restauración importa las Historias de la copia en esta instalación. No sobrescribe Historias que ya existan: las omite. ¿Continuar?",
      confirmLabel: "Restaurar",
      danger: true,
    });
    if (!confirmed) {
      return;
    }
    restoreBackup.mutate(backup.id, {
      onSuccess: (result) =>
        success(
          `Restauración completada: ${result.restored_story_ids.length} Historia(s) restaurada(s), ${result.skipped_story_ids.length} omitida(s).`,
        ),
      onError: (err) => {
        const { message, code } = describeApiError(err);
        notifyError(code ? `[${code}] ${message}` : message);
      },
    });
  }

  async function handleDelete(backup: Backup) {
    const confirmed = await confirm({
      title: "Eliminar copia de seguridad",
      message:
        "Se eliminarán permanentemente los metadatos y el artefacto de esta copia. Esta acción no se puede deshacer. ¿Continuar?",
      confirmLabel: "Eliminar",
      danger: true,
    });
    if (!confirmed) {
      return;
    }
    deleteBackup.mutate(backup.id, {
      onSuccess: () => success("Copia eliminada."),
      onError: (err) => {
        const { message, code } = describeApiError(err);
        notifyError(code ? `[${code}] ${message}` : message);
      },
    });
  }

  const backups = backupsQuery.data?.items ?? [];
  const stories = storiesQuery.data?.items ?? [];

  const columns: Array<Column<Backup>> = [
    {
      key: "created_at",
      header: "Creada",
      render: (row) => formatDateTime(row.created_at),
    },
    {
      key: "scope",
      header: "Alcance",
      render: (row) => (
        <div className="space-y-1">
          <span>{BACKUP_SCOPE_LABELS[row.scope]}</span>
          {row.scope === "story" ? (
            <span className="block text-xs text-zinc-500 dark:text-zinc-400">
              {row.story_ids.length} Historia(s)
            </span>
          ) : null}
        </div>
      ),
    },
    {
      key: "status",
      header: "Estado",
      render: (row) => (
        <div className="space-y-1">
          <Badge variant={statusVariant(row.status)}>{BACKUP_STATUS_LABELS[row.status]}</Badge>
          {row.status === "failed" && row.error_message ? (
            <span className="block text-xs text-red-600 dark:text-red-400">{row.error_message}</span>
          ) : null}
        </div>
      ),
    },
    {
      key: "size",
      header: "Tamaño",
      render: (row) => `${formatBytes(row.size_bytes)} · ${row.file_count} archivo(s)`,
    },
    {
      key: "encrypted",
      header: "Cifrado",
      render: (row) =>
        row.encrypted ? (
          <Badge variant="success">Sí</Badge>
        ) : (
          <Badge variant="warning">No</Badge>
        ),
    },
    {
      key: "actions",
      header: "Acciones",
      className: "text-right",
      render: (row) => (
        <div className="flex flex-wrap justify-end gap-2">
          <Button
            size="sm"
            variant="secondary"
            onClick={() => handleVerify(row)}
            loading={verifyBackup.isPending && verifyBackup.variables === row.id}
            disabled={row.status !== "completed"}
          >
            Verificar
          </Button>
          <Button
            size="sm"
            variant="secondary"
            onClick={() => void handleRestore(row)}
            loading={restoreBackup.isPending && restoreBackup.variables === row.id}
            disabled={row.status !== "completed"}
          >
            Restaurar
          </Button>
          <Button
            size="sm"
            variant="danger"
            onClick={() => void handleDelete(row)}
            loading={deleteBackup.isPending && deleteBackup.variables === row.id}
          >
            Eliminar
          </Button>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Copias de seguridad"
        description="Crea copias cifradas de una Historia o de toda la instalación, verifica su integridad, restaura en una instalación limpia y ajusta la política de copias automáticas."
        actions={
          <Button variant="secondary" onClick={handleRunScheduled} loading={runScheduled.isPending}>
            Ejecutar copia automática
          </Button>
        }
      />

      <Notice>
        Las copias se cifran con la clave maestra del servidor y se almacenan fuera de la base de
        datos narrativa. Ninguna copia incluye credenciales de proveedores de IA.
      </Notice>

      <section className="space-y-4 rounded-lg border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="text-lg font-semibold text-zinc-900 dark:text-zinc-50">
            Política de copias automáticas
          </h2>
          <Badge variant={autoEnabled ? "success" : "neutral"}>
            {autoEnabled ? "Activada" : "Desactivada"}
          </Badge>
          {settingsQuery.data?.last_run_at ? (
            <Badge variant="info">
              Última ejecución: {formatDateTime(settingsQuery.data.last_run_at)}
            </Badge>
          ) : null}
        </div>

        {settingsQuery.isPending ? <LoadingState label="Cargando política…" /> : null}
        {settingsQuery.isError ? (
          <ErrorState
            message={describeApiError(settingsQuery.error).message}
            code={describeApiError(settingsQuery.error).code}
            onRetry={() => void settingsQuery.refetch()}
          />
        ) : null}

        {settingsQuery.isSuccess ? (
          <>
            <Checkbox
              id={`${ids}-auto`}
              label="Crear copias automáticas periódicamente"
              checked={autoEnabled}
              onChange={(event) => setAutoEnabled(event.target.checked)}
            />
            <div className="grid gap-4 sm:grid-cols-3">
              <FormField
                id={`${ids}-interval`}
                label="Intervalo (horas)"
                required
                error={intervalError}
              >
                <Input
                  id={`${ids}-interval`}
                  type="number"
                  min={1}
                  step={1}
                  value={intervalHours}
                  invalid={Boolean(intervalError)}
                  onChange={(event) => setIntervalHours(event.target.value)}
                />
              </FormField>
              <FormField
                id={`${ids}-retention`}
                label="Copias a conservar"
                required
                error={retentionError}
                hint="0 desactiva la purga automática."
              >
                <Input
                  id={`${ids}-retention`}
                  type="number"
                  min={0}
                  step={1}
                  value={retention}
                  invalid={Boolean(retentionError)}
                  onChange={(event) => setRetention(event.target.value)}
                />
              </FormField>
              <FormField id={`${ids}-auto-scope`} label="Alcance de la copia automática">
                <Select
                  id={`${ids}-auto-scope`}
                  value={autoScope}
                  onChange={(event) => setAutoScope(event.target.value as BackupScope)}
                >
                  {SCOPE_OPTIONS.map((option) => (
                    <option key={option} value={option}>
                      {BACKUP_SCOPE_LABELS[option]}
                    </option>
                  ))}
                </Select>
              </FormField>
            </div>
            <div className="flex justify-end">
              <Button onClick={handleSaveSettings} loading={updateSettings.isPending}>
                Guardar política
              </Button>
            </div>
          </>
        ) : null}
      </section>

      <section className="space-y-4 rounded-lg border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900">
        <h2 className="text-lg font-semibold text-zinc-900 dark:text-zinc-50">
          Crear copia manual
        </h2>
        <div className="grid gap-4 sm:grid-cols-2">
          <FormField id={`${ids}-scope`} label="Alcance" required>
            <Select
              id={`${ids}-scope`}
              value={scope}
              onChange={(event) => setScope(event.target.value as BackupScope)}
            >
              {SCOPE_OPTIONS.map((option) => (
                <option key={option} value={option}>
                  {BACKUP_SCOPE_LABELS[option]}
                </option>
              ))}
            </Select>
          </FormField>

          {scope === "story" ? (
            <FormField
              id={`${ids}-story`}
              label="Historia"
              required
              error={storyError}
              hint={
                storiesQuery.isSuccess && stories.length === 0
                  ? "No hay Historias registradas."
                  : undefined
              }
            >
              <Select
                id={`${ids}-story`}
                value={storyId}
                invalid={Boolean(storyError)}
                onChange={(event) => setStoryId(event.target.value)}
              >
                <option value="">Selecciona una Historia…</option>
                {stories.map((story) => (
                  <option key={story.id} value={story.id}>
                    {story.title}
                  </option>
                ))}
              </Select>
            </FormField>
          ) : null}
        </div>

        <Checkbox
          id={`${ids}-readable`}
          label="Incluir también memoria y fichas en formato legible (Markdown)"
          checked={includeReadable}
          onChange={(event) => setIncludeReadable(event.target.checked)}
        />

        <div className="flex justify-end">
          <Button onClick={handleCreate} loading={createBackup.isPending}>
            Crear copia
          </Button>
        </div>
      </section>

      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold text-zinc-900 dark:text-zinc-50">
            Copias recientes
          </h2>
          <Button variant="ghost" size="sm" onClick={() => void backupsQuery.refetch()}>
            Actualizar
          </Button>
        </div>

        {backupsQuery.isPending ? <LoadingState label="Cargando copias…" /> : null}
        {backupsQuery.isError ? (
          <ErrorState
            message={describeApiError(backupsQuery.error).message}
            code={describeApiError(backupsQuery.error).code}
            onRetry={() => void backupsQuery.refetch()}
          />
        ) : null}

        {backupsQuery.isSuccess ? (
          <Table
            caption="Copias de seguridad"
            columns={columns}
            rows={backups}
            getRowKey={(row) => row.id}
            emptyState={
              <EmptyState
                title="No hay copias todavía"
                description="Crea una copia manual o activa las copias automáticas para empezar."
              />
            }
          />
        ) : null}

        {Object.entries(verifications).map(([backupId, result]) =>
          result.manifest ? (
            <div
              key={backupId}
              className="rounded-lg border border-zinc-200 bg-zinc-50 p-4 text-sm dark:border-zinc-800 dark:bg-zinc-900"
            >
              <p className="font-medium text-zinc-900 dark:text-zinc-100">
                Manifiesto de la copia {backupId.slice(0, 8)}…
              </p>
              <dl className="mt-2 grid grid-cols-1 gap-2 sm:grid-cols-2">
                <div>
                  <dt className="text-xs uppercase tracking-wide text-zinc-500 dark:text-zinc-400">
                    Formato
                  </dt>
                  <dd>v{result.manifest.backup_format_version} · OpenBum {result.manifest.app_version}</dd>
                </div>
                <div>
                  <dt className="text-xs uppercase tracking-wide text-zinc-500 dark:text-zinc-400">
                    Esquema
                  </dt>
                  <dd>{result.manifest.schema_revision ?? "—"}</dd>
                </div>
                <div>
                  <dt className="text-xs uppercase tracking-wide text-zinc-500 dark:text-zinc-400">
                    Contenido
                  </dt>
                  <dd>
                    {result.manifest.file_count} archivo(s) · {formatBytes(result.manifest.total_bytes)}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs uppercase tracking-wide text-zinc-500 dark:text-zinc-400">
                    Suma de verificación
                  </dt>
                  <dd className="break-all font-mono text-xs">{result.manifest.payload_sha256}</dd>
                </div>
              </dl>
            </div>
          ) : null,
        )}
      </section>
    </div>
  );
}
