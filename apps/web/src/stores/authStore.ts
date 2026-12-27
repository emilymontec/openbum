import { create } from "zustand";

import { setAuthToken, setUnauthorizedHandler } from "@/services/apiClient";
import type { Account, Session } from "@/types/auth";

export type AuthStatus = "unknown" | "authenticated" | "anonymous";

/**
 * Token de propietario local (ADR-0010). Si está definido, la instancia opera
 * en modo privado autogestionado sin cuentas: se considera sesión válida sin
 * pasar por el acceso.
 */
const OWNER_TOKEN = import.meta.env.VITE_API_TOKEN ?? null;

/**
 * Clave de la credencial de sesión en el navegador. No es un dato narrativo:
 * es un mecanismo temporal de interfaz (ADR-0014). Nunca se guardan Historias,
 * mensajes, memoria ni manuscritos aquí.
 */
const STORAGE_KEY = "openbum:session";

interface StoredSession {
  token: string;
  account: Account | null;
  expiresAt: string | null;
}

function readStoredSession(): StoredSession | null {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) {
      return null;
    }
    const parsed = JSON.parse(raw) as Partial<StoredSession>;
    if (typeof parsed.token !== "string" || parsed.token === "") {
      return null;
    }
    if (parsed.expiresAt && new Date(parsed.expiresAt).getTime() <= Date.now()) {
      window.localStorage.removeItem(STORAGE_KEY);
      return null;
    }
    return {
      token: parsed.token,
      account: parsed.account ?? null,
      expiresAt: parsed.expiresAt ?? null,
    };
  } catch {
    return null;
  }
}

function writeStoredSession(value: StoredSession | null): void {
  try {
    if (value === null) {
      window.localStorage.removeItem(STORAGE_KEY);
      return;
    }
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(value));
  } catch {
    /* El navegador puede bloquear el almacenamiento; se opera solo en memoria. */
  }
}

function expiresFrom(session: Session): string {
  return new Date(Date.now() + session.expires_in_hours * 3_600_000).toISOString();
}

/** Resuelve el estado inicial a partir de la sesión guardada o del token de propietario. */
function initialAuthState(): Pick<AuthState, "status" | "token" | "account"> {
  const stored = readStoredSession();
  if (stored) {
    setAuthToken(stored.token);
    return { status: "authenticated", token: stored.token, account: stored.account };
  }
  setAuthToken(OWNER_TOKEN);
  return {
    status: OWNER_TOKEN ? "authenticated" : "anonymous",
    token: OWNER_TOKEN,
    account: null,
  };
}

interface AuthState {
  status: AuthStatus;
  token: string | null;
  account: Account | null;
  /** `true` cuando la instancia usa el token de propietario local (sin cuentas). */
  ownerMode: boolean;
  setSession: (session: Session) => void;
  setAccount: (account: Account) => void;
  clear: () => void;
}

/**
 * Estado de la sesión de cuenta. El token se mantiene en memoria y se refleja
 * en el cliente HTTP (`setAuthToken`); en el navegador solo persiste la
 * credencial de sesión, nunca datos narrativos (ADR-0014).
 */
export const useAuthStore = create<AuthState>((set) => ({
  ...initialAuthState(),
  ownerMode: OWNER_TOKEN !== null,
  setSession: (session) => {
    setAuthToken(session.token);
    writeStoredSession({
      token: session.token,
      account: session.account,
      expiresAt: expiresFrom(session),
    });
    set({ status: "authenticated", token: session.token, account: session.account });
  },
  setAccount: (account) => {
    const stored = readStoredSession();
    if (stored) {
      writeStoredSession({ ...stored, account });
    }
    set({ account });
  },
  clear: () => {
    setAuthToken(OWNER_TOKEN);
    writeStoredSession(null);
    set({
      status: OWNER_TOKEN ? "authenticated" : "anonymous",
      token: OWNER_TOKEN,
      account: null,
    });
  },
}));

/** Token de propietario configurado, si lo hay (modo privado heredado). */
export function hasOwnerToken(): boolean {
  return OWNER_TOKEN !== null;
}

/*
 * Cierra la sesión local cuando cualquier petición distinta de `/auth`
 * responde 401 (sesión revocada o caducada en el servidor). En modo
 * propietario no se toca el estado: el token local siempre es válido.
 */
setUnauthorizedHandler(() => {
  if (!OWNER_TOKEN) {
    useAuthStore.getState().clear();
  }
});
