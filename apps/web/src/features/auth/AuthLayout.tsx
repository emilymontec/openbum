import { useEffect } from "react";
import { Outlet } from "react-router-dom";

import logo from "@/assets/openbum-logo.png";
import { useUiStore } from "@/stores/uiStore";

/** Estructura centrada para las pantallas de cuenta (registro, acceso y recuperación). */
export function AuthLayout() {
  const theme = useUiStore((state) => state.theme);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", theme === "dark");
  }, [theme]);

  return (
    <div className="flex min-h-full flex-col items-center justify-center bg-zinc-50 px-4 py-10 dark:bg-black">
      <div className="w-full max-w-md">
        <div className="mb-6 flex flex-col items-center gap-2 text-center">
          <img src={logo} alt="OpenBum" className="h-8 w-auto dark:invert" draggable={false} />
          <p className="text-sm text-zinc-500 dark:text-zinc-400">
            Aplicación privada de escritura narrativa asistida por IA.
          </p>
        </div>
        <div className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm dark:border-zinc-800 dark:bg-zinc-950 sm:p-8">
          <Outlet />
        </div>
        <p className="mt-4 text-center text-xs text-zinc-400 dark:text-zinc-600">
          OpenBum · Sin funciones sociales ni publicación.
        </p>
      </div>
    </div>
  );
}
