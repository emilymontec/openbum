import { apiClient } from "./apiClient";
import type { AppSettings, AppSettingsPatch } from "@/types/api";

/** `GET /settings` — pares clave/valor de configuración de aplicación. */
export function getSettings(): Promise<AppSettings> {
  return apiClient.get<AppSettings>("/settings");
}

/** `PATCH /settings` */
export function updateSettings(patch: AppSettingsPatch): Promise<AppSettings> {
  return apiClient.patch<AppSettings>("/settings", patch);
}
