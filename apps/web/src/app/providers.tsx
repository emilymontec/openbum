import { useState } from "react";
import type { ReactNode } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

import { ConfirmDialog } from "@/components/ConfirmDialog";
import { Toasts } from "@/components/Toasts";

export interface AppProvidersProps {
  children: ReactNode;
}

/**
 * Providers globales: caché temporal de TanStack Query (nunca fuente de verdad,
 * ADR-0014), notificaciones en memoria y diálogo de confirmación.
 */
export function AppProviders({ children }: AppProvidersProps) {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            retry: 1,
            refetchOnWindowFocus: false,
            staleTime: 15_000,
          },
          mutations: {
            retry: 0,
          },
        },
      }),
  );

  return (
    <QueryClientProvider client={queryClient}>
      {children}
      <Toasts />
      <ConfirmDialog />
    </QueryClientProvider>
  );
}
