import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import * as backupsApi from "@/services/backupsApi";
import type { CreateBackupInput } from "@/types/backups";

export const backupKeys = {
  list: (params?: backupsApi.ListBackupsParams) => ["backups", "list", params ?? {}] as const,
  detail: (backupId: string) => ["backups", "detail", backupId] as const,
  settings: ["backups", "settings"] as const,
};

/** `GET /backups` — lista paginada de copias, más recientes primero. */
export function useBackups(params?: backupsApi.ListBackupsParams) {
  return useQuery({
    queryKey: backupKeys.list(params),
    queryFn: () => backupsApi.listBackups(params),
  });
}

/** `GET /backups/settings` — política de copias automáticas. */
export function useBackupSettings() {
  return useQuery({
    queryKey: backupKeys.settings,
    queryFn: backupsApi.getBackupSettings,
  });
}

/** `PUT /backups/settings` */
export function useUpdateBackupSettings() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: backupsApi.updateBackupSettings,
    onSuccess: (settings) => {
      queryClient.setQueryData(backupKeys.settings, settings);
    },
  });
}

/** `POST /backups` */
export function useCreateBackup() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ input, idempotencyKey }: { input: CreateBackupInput; idempotencyKey: string }) =>
      backupsApi.createBackup(input, idempotencyKey),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["backups", "list"] });
    },
  });
}

/** `POST /backups/run-scheduled` */
export function useRunScheduledBackup() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: backupsApi.runScheduledBackup,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["backups", "list"] });
      void queryClient.invalidateQueries({ queryKey: backupKeys.settings });
    },
  });
}

/** `POST /backups/{backup_id}/verify` */
export function useVerifyBackup() {
  return useMutation({ mutationFn: backupsApi.verifyBackup });
}

/** `POST /backups/{backup_id}/restore?confirm=true` */
export function useRestoreBackup() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: backupsApi.restoreBackup,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["backups", "list"] });
    },
  });
}

/** `DELETE /backups/{backup_id}?confirm=true` */
export function useDeleteBackup() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: backupsApi.deleteBackup,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["backups", "list"] });
    },
  });
}
