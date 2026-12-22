import { create } from "zustand";

export type ConnectionStatus = "unknown" | "online" | "offline";

interface ConnectionState {
  status: ConnectionStatus;
  lastCheckedAt: string | null;
  lastError: string | null;
  setStatus: (status: ConnectionStatus, error?: string | null) => void;
}

/**
 * Estado de conexión con la API. Solo en memoria: ante un fallo de conexión la
 * interfaz avisa y conserva el estado en memoria sin afirmar persistencia.
 */
export const useConnectionStore = create<ConnectionState>((set) => ({
  status: "unknown",
  lastCheckedAt: null,
  lastError: null,
  setStatus: (status, error = null) =>
    set({
      status,
      lastError: error,
      lastCheckedAt: new Date().toISOString(),
    }),
}));
