import { useCallback, useState } from "react";

import type { PersistenceInfo } from "@/types/api";
import { ApiError, describeApiError } from "@/services/apiClient";
import type { SaveStatus } from "@/components/SaveStateIndicator";

export interface UseSaveStateResult {
  status: SaveStatus;
  detail?: string;
  setStatus: (status: SaveStatus, detail?: string) => void;
  markSaving: () => void;
  /** Solo confirma "guardado" si `persistence.confirmed === true`. */
  markConfirmed: (persistence?: PersistenceInfo) => void;
  markPending: (detail?: string) => void;
  markError: (error: unknown) => void;
  markOffline: (detail?: string) => void;
  reset: () => void;
}

/**
 * Máquina de estados de guardado. Nunca marca "guardado confirmado" si el
 * backend no lo confirma explícitamente (ADR-0008, sección 8 del contrato).
 */
export function useSaveState(initial: SaveStatus = "idle"): UseSaveStateResult {
  const [status, setStatusState] = useState<SaveStatus>(initial);
  const [detail, setDetail] = useState<string | undefined>(undefined);

  const setStatus = useCallback((next: SaveStatus, nextDetail?: string) => {
    setStatusState(next);
    setDetail(nextDetail);
  }, []);

  const markSaving = useCallback(() => setStatus("saving", undefined), [setStatus]);

  const markConfirmed = useCallback(
    (persistence?: PersistenceInfo) => {
      if (persistence?.confirmed === true) {
        setStatus("saved", undefined);
        return;
      }
      setStatus("pending", "El servidor no confirmó la persistencia de los cambios.");
    },
    [setStatus],
  );

  const markPending = useCallback(
    (nextDetail?: string) => setStatus("pending", nextDetail),
    [setStatus],
  );

  const markError = useCallback(
    (error: unknown) => {
      if (error instanceof ApiError && error.isNetworkError) {
        setStatus("offline", error.message);
        return;
      }
      const { message } = describeApiError(error);
      setStatus("error", message);
    },
    [setStatus],
  );

  const markOffline = useCallback(
    (nextDetail?: string) =>
      setStatus("offline", nextDetail ?? "Sin conexión con la API. Los cambios no se guardarán."),
    [setStatus],
  );

  const reset = useCallback(() => setStatus("idle", undefined), [setStatus]);

  return { status, detail, setStatus, markSaving, markConfirmed, markPending, markError, markOffline, reset };
}
