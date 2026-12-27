import { useEffect } from "react";
import {
  Archive,
  BookOpen,
  Cpu,
  Database,
  Menu,
  Moon,
  Route as RouteIcon,
  Settings,
  Sparkles,
  Sun,
  Users,
  X,
} from "lucide-react";
import { NavLink, Outlet } from "react-router-dom";

import logo from "@/assets/openbum-logo.png";
import { Badge } from "@/components/Badge";
import { IconButton } from "@/components/IconButton";
import { useConnectionMonitor, useConnectionStatus } from "@/hooks/useConnectionStatus";
import { AccountMenu } from "@/features/auth/AccountMenu";
import { cn } from "@/utils/cn";
import { useUiStore } from "@/stores/uiStore";

interface NavItem {
  to: string;
  label: string;
  icon: typeof BookOpen;
}

const NAV_ITEMS: NavItem[] = [
  { to: "/stories", label: "Historias", icon: BookOpen },
  { to: "/fandoms", label: "Fandoms", icon: Users },
  { to: "/detection", label: "Detección", icon: Sparkles },
  { to: "/ai", label: "Modelos de IA", icon: Cpu },
  { to: "/nodes", label: "Nodos de almacenamiento", icon: Database },
  { to: "/routing", label: "Enrutamiento", icon: RouteIcon },
  { to: "/backups", label: "Copias de seguridad", icon: Archive },
  { to: "/settings", label: "Ajustes", icon: Settings },
];

/** Estructura principal: navegación lateral adaptable y accesible. */
export function AppLayout() {
  const theme = useUiStore((state) => state.theme);
  const sidebarOpen = useUiStore((state) => state.sidebarOpen);
  const toggleSidebar = useUiStore((state) => state.toggleSidebar);
  const setSidebarOpen = useUiStore((state) => state.setSidebarOpen);
  const toggleTheme = useUiStore((state) => state.toggleTheme);

  useConnectionMonitor();
  const { status, lastError } = useConnectionStatus();

  useEffect(() => {
    document.documentElement.classList.toggle("dark", theme === "dark");
  }, [theme]);

  const connectionBadge =
    status === "online" ? (
      <Badge variant="success">API conectada</Badge>
    ) : status === "offline" ? (
      <Badge variant="danger">API no disponible</Badge>
    ) : (
      <Badge variant="neutral">Comprobando conexión…</Badge>
    );

  return (
    <div className="flex min-h-full bg-zinc-50 dark:bg-black">
      <aside
        id="app-sidebar"
        aria-label="Barra lateral de navegación"
        className={cn(
          "fixed inset-y-0 left-0 z-40 flex w-72 transform flex-col border-r border-zinc-200 bg-white p-5 transition-transform duration-200 dark:border-zinc-800 dark:bg-zinc-950 md:static md:translate-x-0",
          sidebarOpen ? "translate-x-0" : "-translate-x-full",
        )}
      >
        <div className="mb-8 flex items-center justify-between">
          <img
            src={logo}
            alt="OpenBum"
            className="h-7 w-auto dark:invert"
            draggable={false}
          />
          <IconButton
            label="Cerrar menú de navegación"
            className="md:hidden"
            onClick={() => setSidebarOpen(false)}
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </IconButton>
        </div>

        <nav aria-label="Navegación principal" className="flex-1">
          <ul className="space-y-1">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              return (
                <li key={item.to}>
                  <NavLink
                    to={item.to}
                    onClick={() => setSidebarOpen(false)}
                    className={({ isActive }) =>
                      cn(
                        "flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors",
                        isActive
                          ? "bg-zinc-900 text-white dark:bg-white dark:text-zinc-900"
                          : "text-zinc-600 hover:bg-zinc-100 dark:text-zinc-400 dark:hover:bg-zinc-900 dark:hover:text-zinc-100",
                      )
                    }
                  >
                    <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                    {item.label}
                  </NavLink>
                </li>
              );
            })}
          </ul>
        </nav>

        <div className="mt-8 space-y-4 border-t border-zinc-200 pt-4 dark:border-zinc-800">
          <AccountMenu />
          <p className="text-xs leading-relaxed text-zinc-500 dark:text-zinc-500">
            Los datos narrativos no se almacenan en el navegador: viven únicamente en los nodos
            PostgreSQL configurados.
          </p>
        </div>
      </aside>

      {sidebarOpen ? (
        <button
          type="button"
          aria-label="Cerrar menú de navegación"
          className="fixed inset-0 z-30 bg-black/40 md:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      ) : null}

      <div className="flex min-h-full flex-1 flex-col">
        <header className="sticky top-0 z-20 flex items-center gap-3 border-b border-zinc-200 bg-white/90 px-4 py-3 backdrop-blur dark:border-zinc-800 dark:bg-black/80 md:px-8">
          <IconButton
            label="Abrir menú de navegación"
            className="md:hidden"
            aria-expanded={sidebarOpen}
            aria-controls="app-sidebar"
            onClick={toggleSidebar}
          >
            <Menu className="h-4 w-4" aria-hidden="true" />
          </IconButton>
          <div className="flex-1">{connectionBadge}</div>
          <IconButton
            label={theme === "dark" ? "Activar tema claro" : "Activar tema oscuro"}
            onClick={toggleTheme}
          >
            {theme === "dark" ? (
              <Sun className="h-4 w-4" aria-hidden="true" />
            ) : (
              <Moon className="h-4 w-4" aria-hidden="true" />
            )}
          </IconButton>
        </header>

        {status === "offline" ? (
          <div
            role="alert"
            className="border-b border-red-200 bg-red-50 px-4 py-2 text-sm text-red-800 dark:border-red-900 dark:bg-red-950/60 dark:text-red-200 md:px-8"
          >
            {lastError ??
              "La API no responde. Los cambios se conservan solo en memoria y no se guardarán hasta recuperar la conexión."}
          </div>
        ) : null}

        <main className="flex-1 p-4 md:p-8">
          <div className="mx-auto max-w-6xl rounded-2xl border border-zinc-200 bg-white p-5 shadow-sm dark:border-zinc-800 dark:bg-zinc-950 md:p-8">
            <Outlet />
          </div>
        </main>

        <footer className="px-4 py-4 text-center text-xs text-zinc-400 dark:text-zinc-600 md:px-8">
          OpenBum · Aplicación privada, sin funciones sociales ni publicación.
        </footer>
      </div>
    </div>
  );
}
