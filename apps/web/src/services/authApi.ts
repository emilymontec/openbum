import { apiClient } from "./apiClient";
import type {
  Account,
  LoginInput,
  PasswordResetConfirmInput,
  PasswordResetRequestInput,
  RegisterInput,
  Session,
} from "@/types/auth";

/** `POST /auth/register` — crea una cuenta y abre su primera sesión. */
export function register(input: RegisterInput): Promise<Session> {
  return apiClient.post<Session>("/auth/register", input);
}

/** `POST /auth/login` — valida las credenciales y devuelve la sesión. */
export function login(input: LoginInput): Promise<Session> {
  return apiClient.post<Session>("/auth/login", input);
}

/** `POST /auth/logout` — revoca la sesión presentada (idempotente). */
export function logout(): Promise<void> {
  return apiClient.post<void>("/auth/logout");
}

/** `GET /auth/me` — cuenta de la sesión activa. */
export function fetchCurrentAccount(): Promise<Account> {
  return apiClient.get<Account>("/auth/me");
}

/** `POST /auth/password-reset/request` — solicita el enlace de recuperación. */
export function requestPasswordReset(input: PasswordResetRequestInput): Promise<void> {
  return apiClient.post<void>("/auth/password-reset/request", input);
}

/** `POST /auth/password-reset/confirm` — restablece la contraseña con el token. */
export function confirmPasswordReset(input: PasswordResetConfirmInput): Promise<void> {
  return apiClient.post<void>("/auth/password-reset/confirm", input);
}
