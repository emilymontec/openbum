import { useEffect } from "react";
import { useQuery } from "@tanstack/react-query";

import { getHealth } from "@/services/healthApi";
import { ApiError } from "@/services/apiClient";
import { useConnectionStore } from "@/stores/connectionStore";
import type { ConnectionStatus } from "@/stores/connectionStore";

export interface UseConnectionStatusResult {
  status: ConnectionStatus;
  isOnline: boolean;
  isOffline: boolean;
  lastCheckedAt: string | null;
  lastError: string | null;
  setStatus: (status: ConnectionStatus, error?: string | null) => void;
}

/** Lee el estado de conexión con la API. */
export function useConnectionStatus(): UseConnectionStatusResult {
  const status = useConnectionStore((state) => state.status);
  const lastCheckedAt = useConnectionStore((state) => state.lastCheckedAt);
  const lastError = useConnectionStore((state) => state.lastError);
  const setStatus = useConnectionStore((state) => state.setStatus);

  return {
    status,
    isOnline: status === "online",
    isOffline: status === "offline",
    lastCheckedAt,
    lastError,
    setStatus,
  };
}

/**
 * Monitoriza la disponibilidad de la API mediante `GET /health` y actualiza el
 * store de conexión. Solo un error de red marca el estado como `offline`.
 */
export function useConnectionMonitor(): void {
  const setStatus = useConnectionStore((state) => state.setStatus);

  const query = useQuery({
    queryKey: ["health"],
    queryFn: getHealth,
    retry: 0,
    refetchInterval: 20_000,
    refetchOnWindowFocus: true,
  });

  useEffect(() => {
    if (query.isSuccess) {
      setStatus("online", null);
      return;
    }
    if (query.isError) {
      const isNetworkError = query.error instanceof ApiError && query.error.isNetworkError;
      setStatus(
        isNetworkError ? "offline" : "online",
        isNetworkError
          ? "La API no responde. Los cambios se conservan solo en memoria y no se guardarán hasta recuperar la conexión."
          : null,
      );
    }
  }, [query.isSuccess, query.isError, query.error, setStatus]);
}
