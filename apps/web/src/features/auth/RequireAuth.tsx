import { useEffect } from "react";
import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";

import { LoadingState } from "@/components/LoadingState";
import { ApiError } from "@/services/apiClient";
import { useAuthStore } from "@/stores/authStore";
import { useCurrentAccount } from "./hooks";

export interface RequireAuthProps {
  children: ReactNode;
}

/**
 * Protege las rutas de la aplicación: exige una sesión y la verifica contra
 * `GET /auth/me`. Si la sesión fue revocada o caducó, cierra la sesión local y
 * redirige al acceso.
 */
export function RequireAuth({ children }: RequireAuthProps) {
  const location = useLocation();
  const status = useAuthStore((state) => state.status);
  const clear = useAuthStore((state) => state.clear);
  const setAccount = useAuthStore((state) => state.setAccount);
  const accountQuery = useCurrentAccount();

  useEffect(() => {
    if (accountQuery.data) {
      setAccount(accountQuery.data);
    }
  }, [accountQuery.data, setAccount]);

  useEffect(() => {
    if (accountQuery.error instanceof ApiError && accountQuery.error.code === "UNAUTHENTICATED") {
      clear();
    }
  }, [accountQuery.error, clear]);

  if (status === "unknown") {
    return <LoadingState label="Comprobando la sesión…" />;
  }
  if (status === "anonymous") {
    return <Navigate to="/login" replace state={{ from: location }} />;
  }
  return <>{children}</>;
}
