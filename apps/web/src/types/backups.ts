/**
 * Tipos de la API de copias de seguridad y exportación (Fase 10.3/10.4).
 * Reflejan los esquemas de `backend/app/api/schemas/backups.py`.
 */

export type BackupScope = "full" | "story";
export type BackupStatus = "pending" | "running" | "completed" | "failed";

/** Metadatos públicos de una copia. Nunca incluye el contenido ni la clave. */
export interface Backup {
  id: string;
  scope: BackupScope;
  status: BackupStatus;
  story_ids: string[];
  encrypted: boolean;
  checksum_alg: string;
  payload_sha256: string | null;
  size_bytes: number;
  file_count: number;
  format_version: number;
  app_version: string | null;
  schema_revision: string | null;
  error_message: string | null;
  retention_keep: number | null;
  created_at: string;
  completed_at: string | null;
}

/** Cuerpo de `POST /backups`. */
export interface CreateBackupInput {
  scope: BackupScope;
  story_ids?: string[];
  retention?: number | null;
  include_readable?: boolean;
}

/** Manifiesto de una copia devuelto por la verificación. */
export interface BackupManifest {
  backup_format_version: number;
  app_version: string;
  scope: string;
  story_ids: string[];
  schema_revision: string | null;
  created_at: string;
  file_count: number;
  total_bytes: number;
  payload_sha256: string;
  checksum_alg: string;
  encrypted: boolean;
}

/** Resultado de verificar la integridad de una copia. */
export interface BackupVerification {
  ok: boolean;
  reason: string | null;
  manifest: BackupManifest | null;
}

/** Resultado de restaurar una copia. */
export interface BackupRestoreResult {
  restored_story_ids: string[];
  skipped_story_ids: string[];
  file_count: number;
}

/** Política de copias automáticas (`GET /backups/settings`). */
export interface BackupSettings {
  auto_enabled: boolean;
  interval_hours: number;
  retention: number;
  scope: BackupScope;
  last_run_at: string | null;
}

/** Cuerpo de `PUT /backups/settings` (actualización parcial). */
export interface BackupSettingsUpdate {
  auto_enabled?: boolean;
  interval_hours?: number;
  retention?: number;
  scope?: BackupScope;
}

export const BACKUP_SCOPE_LABELS: Record<BackupScope, string> = {
  full: "Copia completa",
  story: "Historia concreta",
};

export const BACKUP_STATUS_LABELS: Record<BackupStatus, string> = {
  pending: "Pendiente",
  running: "En curso",
  completed: "Completada",
  failed: "Fallida",
};
