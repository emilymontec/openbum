/**
 * Tipos compartidos del contrato REST (docs/api/contratos-api.md y ADR-0009).
 */

/** Sobre uniforme de error devuelto por la API. */
export interface ErrorEnvelope {
  error: {
    code: string;
    message: string;
    details?: Record<string, unknown>;
    request_id?: string;
  };
}

/** Respuesta paginada estándar. */
export interface Paginated<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

/** Bloque de trazabilidad de persistencia (ADR-0008, sección 8 del contrato). */
export interface PersistenceInfo {
  confirmed: boolean;
  node_id?: string | null;
}

/** `GET /health` */
export interface HealthResponse {
  status: string;
  version: string;
  time: string;
}

export interface ReadyCheck {
  ok: boolean;
  latency_ms: number | null;
}

/** `GET /health/ready` */
export interface ReadyResponse {
  status: string;
  checks: Record<string, ReadyCheck>;
}

/** Pares clave/valor de `/settings`. */
export type AppSettings = Record<string, string | number | boolean | null>;
export type AppSettingsPatch = AppSettings;
