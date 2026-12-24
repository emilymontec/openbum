import { apiClient } from "./apiClient";
import type { Paginated } from "@/types/api";
import type {
  Backup,
  BackupRestoreResult,
  BackupSettings,
  BackupSettingsUpdate,
  BackupVerification,
  CreateBackupInput,
} from "@/types/backups";

/**
 * Cliente de la API de copias de seguridad y exportación (Fase 10.3/10.4).
 * Las operaciones destructivas (restaurar, eliminar) exigen confirmación
 * explícita mediante `?confirm=true`, conforme al contrato de la API.
 */

export interface ListBackupsParams {
  scope?: string;
  status?: string;
  limit?: number;
  offset?: number;
}

/** `GET /backups` */
export function listBackups(params?: ListBackupsParams): Promise<Paginated<Backup>> {
  return apiClient.get<Paginated<Backup>>("/backups", {
    query: {
      scope: params?.scope,
      status: params?.status,
      limit: params?.limit,
      offset: params?.offset,
    },
  });
}

/** `POST /backups` — requiere `Idempotency-Key`. */
export function createBackup(input: CreateBackupInput, idempotencyKey?: string): Promise<Backup> {
  return apiClient.post<Backup>("/backups", input, { idempotencyKey });
}

/** `GET /backups/{backup_id}` */
export function getBackup(backupId: string): Promise<Backup> {
  return apiClient.get<Backup>(`/backups/${backupId}`);
}

/** `POST /backups/{backup_id}/verify` */
export function verifyBackup(backupId: string): Promise<BackupVerification> {
  return apiClient.post<BackupVerification>(`/backups/${backupId}/verify`);
}

/** `POST /backups/{backup_id}/restore?confirm=true` */
export function restoreBackup(backupId: string): Promise<BackupRestoreResult> {
  return apiClient.post<BackupRestoreResult>(`/backups/${backupId}/restore`, undefined, {
    query: { confirm: true },
  });
}

/** `DELETE /backups/{backup_id}?confirm=true` */
export function deleteBackup(backupId: string): Promise<void> {
  return apiClient.delete<void>(`/backups/${backupId}`, { query: { confirm: true } });
}

/** `GET /backups/settings` */
export function getBackupSettings(): Promise<BackupSettings> {
  return apiClient.get<BackupSettings>("/backups/settings");
}

/** `PUT /backups/settings` */
export function updateBackupSettings(input: BackupSettingsUpdate): Promise<BackupSettings> {
  return apiClient.put<BackupSettings>("/backups/settings", input);
}

/** `POST /backups/run-scheduled` — dispara la copia automática si toca. */
export function runScheduledBackup(): Promise<Backup | null> {
  return apiClient.post<Backup | null>("/backups/run-scheduled");
}

/** `GET /stories/{story_id}/export` — descarga un ZIP legible de la Historia. */
export async function exportStoryToDisk(storyId: string, includeBlobs = false): Promise<void> {
  const { blob, filename } = await apiClient.getBlob(`/stories/${storyId}/export`, {
    query: { include_blobs: includeBlobs },
  });
  triggerBrowserDownload(blob, filename ?? `historia-${storyId}.zip`);
}

function triggerBrowserDownload(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}
