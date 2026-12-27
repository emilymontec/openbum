import type { ErrorEnvelope } from "@/types/api";

export const DEFAULT_API_BASE_URL = "http://127.0.0.1:8000/api/v1";
const DEFAULT_TIMEOUT_MS = 15_000;

export type HttpMethod = "GET" | "POST" | "PATCH" | "PUT" | "DELETE";

export type QueryValue = string | number | boolean | null | undefined | string[];

export interface RequestOptions {
  method?: HttpMethod;
  body?: unknown;
  query?: Record<string, QueryValue>;
  /** Cabecera `Idempotency-Key` obligatoria en POST que crean recursos. */
  idempotencyKey?: string;
  signal?: AbortSignal;
  timeoutMs?: number;
  headers?: Record<string, string>;
}

export interface ApiErrorInit {
  code: string;
  message: string;
  details?: Record<string, unknown>;
  requestId: string;
  httpStatus: number;
  cause?: unknown;
}

/**
 * Error normalizado de la API. Distingue error de red (`code: "NETWORK_ERROR"`)
 * de error de servidor (código y estado HTTP del sobre de error, ADR-0009).
 */
export class ApiError extends Error {
  readonly code: string;
  readonly details?: Record<string, unknown>;
  readonly requestId: string;
  readonly httpStatus: number;

  constructor(init: ApiErrorInit) {
    super(init.message);
    this.name = "ApiError";
    this.code = init.code;
    this.details = init.details;
    this.requestId = init.requestId;
    this.httpStatus = init.httpStatus;
    if (init.cause !== undefined) {
      (this as { cause?: unknown }).cause = init.cause;
    }
  }

  get isNetworkError(): boolean {
    return this.code === "NETWORK_ERROR";
  }
}

/** Mensajes orientativos por código de error del contrato. */
export const ERROR_CODE_HINTS: Record<string, string> = {
  VALIDATION_ERROR: "Los datos enviados no son válidos. Revisa los campos marcados.",
  INVALID_STATE_TRANSITION: "La transición de estado solicitada no está permitida.",
  UNAUTHENTICATED: "El token de acceso no es válido o no está configurado.",
  FORBIDDEN: "La operación no está permitida.",
  NOT_FOUND: "El recurso solicitado no existe.",
  VERSION_CONFLICT:
    "La Historia fue modificada desde otra sesión. Recarga los datos antes de volver a guardar.",
  DUPLICATE_RESOURCE: "Ya existe un recurso con esos datos (por ejemplo, un nombre duplicado).",
  CONFIRMATION_REQUIRED: "Esta operación destructiva requiere confirmación explícita.",
  NODE_VALIDATION_FAILED:
    "El nodo no superó las comprobaciones de conexión, permisos o compatibilidad.",
  NODE_CONNECTION_ERROR: "No se pudo conectar con el nodo de almacenamiento.",
  NODE_UNAVAILABLE: "El nodo indicado no está disponible para la operación solicitada.",
  NO_NODE_AVAILABLE:
    "No hay ningún nodo activo con capacidad disponible. Registra o activa un nodo antes de crear la Historia.",
  CONTROL_DB_UNAVAILABLE: "La base de datos de control no responde.",
  NODE_CAPACITY_EXCEEDED: "El nodo alcanzó su capacidad máxima.",
  INTERNAL_ERROR: "Error interno del servidor.",
  NETWORK_ERROR: "No se pudo conectar con la API.",
};

/** Devuelve el mensaje y el código de un error desconocido de forma segura. */
export function describeApiError(error: unknown): { message: string; code: string | null } {
  if (error instanceof ApiError) {
    return { message: error.message, code: error.code };
  }
  if (error instanceof Error) {
    return { message: error.message, code: null };
  }
  return { message: "Se produjo un error inesperado.", code: null };
}

/** Genera un UUID v4 en el cliente para la cabecera `X-Request-Id`. */
export function generateRequestId(): string {
  const cryptoRef = globalThis.crypto as Crypto | undefined;
  if (cryptoRef && typeof cryptoRef.randomUUID === "function") {
    return cryptoRef.randomUUID();
  }
  return `req-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

let authToken: string | null = import.meta.env.VITE_API_TOKEN ?? null;

/** Configura el token de propietario local enviado en `Authorization`. */
export function setAuthToken(token: string | null): void {
  authToken = token;
}

export function getAuthToken(): string | null {
  return authToken;
}

let unauthorizedHandler: (() => void) | null = null;

/**
 * Registra el manejador global de sesión caducada. Se invoca cuando una
 * petición (distinta de las de `/auth`) responde `401`, para cerrar la sesión
 * local y devolver al usuario al acceso.
 */
export function setUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler;
}

function buildQuery(query?: Record<string, QueryValue>): string {
  if (!query) {
    return "";
  }
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value === undefined || value === null || value === "") {
      continue;
    }
    if (Array.isArray(value)) {
      for (const item of value) {
        params.append(key, item);
      }
      continue;
    }
    params.append(key, String(value));
  }
  const serialized = params.toString();
  return serialized ? `?${serialized}` : "";
}

function isErrorEnvelope(value: unknown): value is ErrorEnvelope {
  if (typeof value !== "object" || value === null) {
    return false;
  }
  const candidate = (value as { error?: unknown }).error;
  return (
    typeof candidate === "object" &&
    candidate !== null &&
    typeof (candidate as { code?: unknown }).code === "string"
  );
}

export interface ApiClientOptions {
  baseUrl?: string;
  timeoutMs?: number;
  getToken?: () => string | null;
  defaultHeaders?: Record<string, string>;
}

export class ApiClient {
  private readonly baseUrl: string;
  private readonly timeoutMs: number;
  private readonly getToken: () => string | null;
  private readonly defaultHeaders: Record<string, string>;

  constructor(options: ApiClientOptions = {}) {
    this.baseUrl = (options.baseUrl ?? DEFAULT_API_BASE_URL).replace(/\/+$/, "");
    this.timeoutMs = options.timeoutMs ?? readDefaultTimeout();
    this.getToken = options.getToken ?? (() => authToken);
    this.defaultHeaders = options.defaultHeaders ?? {};
  }

  get<T>(path: string, options?: Omit<RequestOptions, "method" | "body">): Promise<T> {
    return this.request<T>(path, { ...options, method: "GET" });
  }

  post<T>(path: string, body?: unknown, options?: Omit<RequestOptions, "method">): Promise<T> {
    return this.request<T>(path, { ...options, method: "POST", body });
  }

  patch<T>(path: string, body?: unknown, options?: Omit<RequestOptions, "method">): Promise<T> {
    return this.request<T>(path, { ...options, method: "PATCH", body });
  }

  put<T>(path: string, body?: unknown, options?: Omit<RequestOptions, "method">): Promise<T> {
    return this.request<T>(path, { ...options, method: "PUT", body });
  }

  delete<T>(path: string, options?: Omit<RequestOptions, "method" | "body">): Promise<T> {
    return this.request<T>(path, { ...options, method: "DELETE" });
  }

  /**
   * Envía un `FormData` (subida de archivos adjuntos, Fase 9) y espera una
   * respuesta JSON. Deliberadamente no reutiliza `request`: con `FormData`
   * nunca debe fijarse `Content-Type` a mano (el navegador añade el
   * `boundary` del multipart) ni serializarse el cuerpo con `JSON.stringify`.
   */
  async postForm<T>(
    path: string,
    form: FormData,
    options?: Omit<RequestOptions, "method" | "body"> & { method?: "POST" | "PUT" }
  ): Promise<T> {
    const { query, signal, timeoutMs, headers, method = "POST" } = options ?? {};
    const url = `${this.baseUrl}${path}${buildQuery(query)}`;
    const requestId = generateRequestId();
    const finalHeaders: Record<string, string> = {
      Accept: "application/json",
      "X-Request-Id": requestId,
      ...this.defaultHeaders,
      ...headers,
    };
    const token = this.getToken();
    if (token) {
      finalHeaders.Authorization = `Bearer ${token}`;
    }

    const controller = new AbortController();
    const effectiveTimeout = timeoutMs ?? this.timeoutMs;
    let timedOut = false;
    const timer = setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, effectiveTimeout);
    const onExternalAbort = () => controller.abort();
    if (signal) {
      if (signal.aborted) {
        controller.abort();
      } else {
        signal.addEventListener("abort", onExternalAbort);
      }
    }

    let response: Response;
    try {
      response = await fetch(url, {
        method,
        headers: finalHeaders,
        body: form,
        signal: controller.signal,
      });
    } catch (error) {
      throw new ApiError({
        code: "NETWORK_ERROR",
        message: timedOut
          ? `La API no respondió en ${effectiveTimeout} ms.`
          : "No se pudo conectar con la API. Comprueba que el backend esté en marcha.",
        requestId,
        httpStatus: 0,
        cause: error,
      });
    } finally {
      clearTimeout(timer);
      if (signal) {
        signal.removeEventListener("abort", onExternalAbort);
      }
    }

    const responseRequestId = response.headers.get("x-request-id") ?? requestId;
    const raw = await response.text();
    let parsed: unknown;
    if (raw) {
      try {
        parsed = JSON.parse(raw);
      } catch {
        parsed = undefined;
      }
    }

    if (!response.ok) {
      const envelope = isErrorEnvelope(parsed) ? parsed : undefined;
      throw new ApiError({
        code: envelope?.error.code ?? `HTTP_${response.status}`,
        message:
          envelope?.error.message ?? `La API respondió con el código HTTP ${response.status}.`,
        details: envelope?.error.details,
        requestId: envelope?.error.request_id ?? responseRequestId,
        httpStatus: response.status,
      });
    }

    if (response.status === 204 || raw === "" || parsed === undefined) {
      throw new ApiError({
        code: "INVALID_RESPONSE",
        message: "La API devolvió una respuesta que no es JSON válido.",
        requestId: responseRequestId,
        httpStatus: response.status,
      });
    }

    return parsed as T;
  }

  /**
   * Descarga un archivo binario (exportaciones DOCX/PDF/EPUB, etc.). A
   * diferencia de `request`, nunca intenta parsear la respuesta como JSON
   * cuando la petición tiene éxito; solo lo hace si la API responde con un
   * error, para reutilizar el mismo formato de `ApiError`.
   */
  async getBlob(
    path: string,
    options?: Omit<RequestOptions, "method" | "body">
  ): Promise<{ blob: Blob; filename: string | null }> {
    const { query, signal, timeoutMs, headers } = options ?? {};
    const url = `${this.baseUrl}${path}${buildQuery(query)}`;
    const requestId = generateRequestId();
    const finalHeaders: Record<string, string> = {
      "X-Request-Id": requestId,
      ...this.defaultHeaders,
      ...headers,
    };
    const token = this.getToken();
    if (token) {
      finalHeaders.Authorization = `Bearer ${token}`;
    }

    const controller = new AbortController();
    const effectiveTimeout = timeoutMs ?? this.timeoutMs;
    let timedOut = false;
    const timer = setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, effectiveTimeout);
    const onExternalAbort = () => controller.abort();
    if (signal) {
      if (signal.aborted) {
        controller.abort();
      } else {
        signal.addEventListener("abort", onExternalAbort);
      }
    }

    let response: Response;
    try {
      response = await fetch(url, { headers: finalHeaders, signal: controller.signal });
    } catch (error) {
      throw new ApiError({
        code: "NETWORK_ERROR",
        message: timedOut
          ? `La API no respondió en ${effectiveTimeout} ms.`
          : "No se pudo conectar con la API. Comprueba que el backend esté en marcha.",
        requestId,
        httpStatus: 0,
        cause: error,
      });
    } finally {
      clearTimeout(timer);
      if (signal) {
        signal.removeEventListener("abort", onExternalAbort);
      }
    }

    const responseRequestId = response.headers.get("x-request-id") ?? requestId;
    if (!response.ok) {
      const raw = await response.text();
      let parsed: unknown;
      try {
        parsed = raw ? JSON.parse(raw) : undefined;
      } catch {
        parsed = undefined;
      }
      const envelope = isErrorEnvelope(parsed) ? parsed : undefined;
      throw new ApiError({
        code: envelope?.error.code ?? `HTTP_${response.status}`,
        message:
          envelope?.error.message ?? `La API respondió con el código HTTP ${response.status}.`,
        details: envelope?.error.details,
        requestId: envelope?.error.request_id ?? responseRequestId,
        httpStatus: response.status,
      });
    }

    const disposition = response.headers.get("content-disposition") ?? "";
    const match = /filename="?([^"]+)"?/.exec(disposition);
    return { blob: await response.blob(), filename: match ? match[1] : null };
  }

  async request<T>(path: string, options: RequestOptions = {}): Promise<T> {
    const { method = "GET", body, query, idempotencyKey, signal, timeoutMs, headers } = options;

    const url = `${this.baseUrl}${path}${buildQuery(query)}`;
    const requestId = generateRequestId();

    const finalHeaders: Record<string, string> = {
      Accept: "application/json",
      "X-Request-Id": requestId,
      ...this.defaultHeaders,
      ...headers,
    };

    const token = this.getToken();
    if (token) {
      finalHeaders.Authorization = `Bearer ${token}`;
    }
    if (idempotencyKey) {
      finalHeaders["Idempotency-Key"] = idempotencyKey;
    }

    let payloadBody: string | undefined;
    if (body !== undefined) {
      finalHeaders["Content-Type"] = "application/json";
      payloadBody = JSON.stringify(body);
    }

    const controller = new AbortController();
    const effectiveTimeout = timeoutMs ?? this.timeoutMs;
    let timedOut = false;

    const timer = setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, effectiveTimeout);

    const onExternalAbort = () => controller.abort();
    if (signal) {
      if (signal.aborted) {
        controller.abort();
      } else {
        signal.addEventListener("abort", onExternalAbort);
      }
    }

    let response: Response;
    try {
      response = await fetch(url, {
        method,
        headers: finalHeaders,
        body: payloadBody,
        signal: controller.signal,
      });
    } catch (error) {
      throw new ApiError({
        code: "NETWORK_ERROR",
        message: timedOut
          ? `La API no respondió en ${effectiveTimeout} ms.`
          : "No se pudo conectar con la API. Comprueba que el backend esté en marcha.",
        requestId,
        httpStatus: 0,
        cause: error,
      });
    } finally {
      clearTimeout(timer);
      if (signal) {
        signal.removeEventListener("abort", onExternalAbort);
      }
    }

    const responseRequestId = response.headers.get("x-request-id") ?? requestId;
    const raw = await response.text();

    let parsed: unknown;
    if (raw) {
      try {
        parsed = JSON.parse(raw);
      } catch {
        parsed = undefined;
      }
    }

    if (!response.ok) {
      const envelope = isErrorEnvelope(parsed) ? parsed : undefined;
      const code = envelope?.error.code ?? `HTTP_${response.status}`;
      const message =
        envelope?.error.message ?? `La API respondió con el código HTTP ${response.status}.`;
      if (response.status === 401 && !path.startsWith("/auth/")) {
        unauthorizedHandler?.();
      }
      throw new ApiError({
        code,
        message,
        details: envelope?.error.details,
        requestId: envelope?.error.request_id ?? responseRequestId,
        httpStatus: response.status,
      });
    }

    if (response.status === 204 || raw === "") {
      return undefined as T;
    }

    if (parsed === undefined) {
      throw new ApiError({
        code: "INVALID_RESPONSE",
        message: "La API devolvió una respuesta que no es JSON válido.",
        requestId: responseRequestId,
        httpStatus: response.status,
      });
    }

    return parsed as T;
  }
}

function readDefaultTimeout(): number {
  const configured = Number(import.meta.env.VITE_API_TIMEOUT_MS);
  return Number.isFinite(configured) && configured > 0 ? configured : DEFAULT_TIMEOUT_MS;
}

/** Cliente por defecto usado por todos los servicios. */
export const apiClient = new ApiClient({
  baseUrl: import.meta.env.VITE_API_BASE_URL ?? DEFAULT_API_BASE_URL,
});
