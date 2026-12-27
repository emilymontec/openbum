/**
 * Tipos del contrato de cuentas (Fase 12, ADR-0022): `/api/v1/auth`.
 * El token de sesión solo viaja en la respuesta; las contraseñas nunca se
 * devuelven.
 */

/** Representación pública de una cuenta (sin credenciales). */
export interface Account {
  id: string | null;
  email: string | null;
  display_name: string;
  is_admin: boolean;
  is_active: boolean;
  created_at: string | null;
  last_login_at: string | null;
}

/** Respuesta de registro e inicio de sesión: token y cuenta. */
export interface Session {
  token: string;
  token_type: "Bearer";
  expires_in_hours: number;
  account: Account;
}

/** Cuerpo de `POST /auth/register`. */
export interface RegisterInput {
  email: string;
  password: string;
  display_name?: string;
}

/** Cuerpo de `POST /auth/login`. */
export interface LoginInput {
  email: string;
  password: string;
}

/** Cuerpo de `POST /auth/password-reset/request`. */
export interface PasswordResetRequestInput {
  email: string;
}

/** Cuerpo de `POST /auth/password-reset/confirm`. */
export interface PasswordResetConfirmInput {
  token: string;
  new_password: string;
}
