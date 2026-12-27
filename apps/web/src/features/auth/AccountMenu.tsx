import { LogOut } from "lucide-react";

import { Button } from "@/components/Button";
import { cn } from "@/utils/cn";
import { useAuthStore } from "@/stores/authStore";
import { useLogout } from "./hooks";

export interface AccountMenuProps {
  className?: string;
}

/**
 * Bloque de identidad de la sesión: muestra la cuenta activa y permite cerrar
 * sesión. En modo propietario (token local, ADR-0010) indica que no hay
 * cuentas y oculta el cierre de sesión.
 */
export function AccountMenu({ className }: AccountMenuProps) {
  const account = useAuthStore((state) => state.account);
  const ownerMode = useAuthStore((state) => state.ownerMode);
  const logoutMutation = useLogout();

  if (ownerMode) {
    return (
      <div
        className={cn(
          "rounded-xl border border-zinc-200 bg-zinc-50 px-3 py-2 dark:border-zinc-800 dark:bg-zinc-900",
          className,
        )}
      >
        <p className="text-sm font-medium text-zinc-800 dark:text-zinc-100">Modo propietario</p>
        <p className="text-xs text-zinc-500 dark:text-zinc-400">
          Esta instancia usa el token de acceso local; no hay cuentas.
        </p>
      </div>
    );
  }

  const name = account?.display_name?.trim() || account?.email || "Tu cuenta";

  return (
    <div className={cn("flex items-center gap-2", className)}>
      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-medium text-zinc-800 dark:text-zinc-100" title={name}>
          {name}
        </p>
        {account?.email && account.email !== name ? (
          <p className="truncate text-xs text-zinc-500 dark:text-zinc-400" title={account.email}>
            {account.email}
          </p>
        ) : null}
      </div>
      <Button
        variant="ghost"
        size="sm"
        loading={logoutMutation.isPending}
        leadingIcon={<LogOut className="h-4 w-4" aria-hidden="true" />}
        onClick={() => logoutMutation.mutate()}
      >
        Salir
      </Button>
    </div>
  );
}
