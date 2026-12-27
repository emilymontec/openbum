import { useId, useState } from "react";
import type { FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";

import { Button } from "@/components/Button";
import { FormField } from "@/components/FormField";
import { Input } from "@/components/Input";
import { Notice } from "@/components/Notice";
import { describeApiError } from "@/services/apiClient";
import { useConfirmPasswordReset } from "./hooks";

/** Longitud mínima de contraseña (política por defecto, ADR-0022). */
const MIN_PASSWORD_LENGTH = 8;

interface ResetErrors {
  password?: string;
  confirmPassword?: string;
}

/**
 * Pantalla de restablecimiento: lee el token de la URL (`?token=…`), fija la
 * nueva contraseña y devuelve al acceso. El token es de un solo uso.
 */
export function ResetPasswordPage() {
  const ids = useId();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const token = searchParams.get("token") ?? "";
  const confirmMutation = useConfirmPasswordReset();

  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [errors, setErrors] = useState<ResetErrors>({});

  if (token === "") {
    return (
      <div className="space-y-5">
        <header className="space-y-1">
          <h1 className="text-xl font-semibold text-zinc-900 dark:text-zinc-50">
            Enlace no válido
          </h1>
        </header>
        <Notice variant="danger" role="alert">
          El enlace de recuperación está incompleto o ha caducado. Solicita uno nuevo para
          continuar.
        </Notice>
        <Link
          to="/forgot-password"
          className="block text-sm font-medium text-zinc-900 underline-offset-2 hover:underline dark:text-zinc-100"
        >
          Solicitar un enlace nuevo
        </Link>
      </div>
    );
  }

  function validate(): ResetErrors {
    const next: ResetErrors = {};
    if (password.length < MIN_PASSWORD_LENGTH) {
      next.password = `La contraseña debe tener al menos ${MIN_PASSWORD_LENGTH} caracteres.`;
    }
    if (confirmPassword !== password) {
      next.confirmPassword = "Las contraseñas no coinciden.";
    }
    return next;
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const next = validate();
    setErrors(next);
    if (Object.keys(next).length > 0) {
      return;
    }
    confirmMutation.mutate(
      { token, new_password: password },
      { onSuccess: () => navigate("/login", { replace: true, state: { reset: true } }) },
    );
  }

  const errorInfo = confirmMutation.isError ? describeApiError(confirmMutation.error) : null;

  return (
    <div className="space-y-5">
      <header className="space-y-1">
        <h1 className="text-xl font-semibold text-zinc-900 dark:text-zinc-50">
          Nueva contraseña
        </h1>
        <p className="text-sm text-zinc-500 dark:text-zinc-400">
          Elige una contraseña nueva para tu cuenta.
        </p>
      </header>

      {errorInfo ? (
        <Notice variant="danger" role="alert">
          {errorInfo.code ? `[${errorInfo.code}] ` : ""}
          {errorInfo.message}
        </Notice>
      ) : null}

      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        <FormField
          id={`${ids}-password`}
          label="Nueva contraseña"
          required
          error={errors.password}
          hint={`Al menos ${MIN_PASSWORD_LENGTH} caracteres.`}
        >
          <Input
            id={`${ids}-password`}
            type="password"
            autoComplete="new-password"
            value={password}
            invalid={Boolean(errors.password)}
            onChange={(event) => setPassword(event.target.value)}
            autoFocus
          />
        </FormField>

        <FormField
          id={`${ids}-confirm`}
          label="Repite la contraseña"
          required
          error={errors.confirmPassword}
        >
          <Input
            id={`${ids}-confirm`}
            type="password"
            autoComplete="new-password"
            value={confirmPassword}
            invalid={Boolean(errors.confirmPassword)}
            onChange={(event) => setConfirmPassword(event.target.value)}
          />
        </FormField>

        <Button type="submit" className="w-full" loading={confirmMutation.isPending}>
          Restablecer contraseña
        </Button>
      </form>

      <Link
        to="/login"
        className="block text-sm font-medium text-zinc-900 underline-offset-2 hover:underline dark:text-zinc-100"
      >
        Volver al acceso
      </Link>
    </div>
  );
}
