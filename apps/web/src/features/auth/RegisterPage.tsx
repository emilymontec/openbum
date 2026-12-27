import { useId, useState } from "react";
import type { FormEvent } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";

import { Button } from "@/components/Button";
import { FormField } from "@/components/FormField";
import { Input } from "@/components/Input";
import { Notice } from "@/components/Notice";
import { describeApiError } from "@/services/apiClient";
import { useAuthStore } from "@/stores/authStore";
import { useRegister } from "./hooks";

/** Longitud mínima de contraseña (política por defecto, ADR-0022). */
const MIN_PASSWORD_LENGTH = 8;

interface RegisterErrors {
  email?: string;
  password?: string;
  confirmPassword?: string;
}

/** Pantalla de registro: crea la cuenta y abre la primera sesión. */
export function RegisterPage() {
  const ids = useId();
  const navigate = useNavigate();
  const status = useAuthStore((state) => state.status);
  const registerMutation = useRegister();

  const [displayName, setDisplayName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [errors, setErrors] = useState<RegisterErrors>({});

  if (status === "authenticated") {
    return <Navigate to="/stories" replace />;
  }

  function validate(): RegisterErrors {
    const next: RegisterErrors = {};
    const trimmedEmail = email.trim();
    if (trimmedEmail === "" || !trimmedEmail.includes("@")) {
      next.email = "Introduce un correo electrónico válido.";
    }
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
    const trimmedName = displayName.trim();
    registerMutation.mutate(
      {
        email: email.trim(),
        password,
        ...(trimmedName !== "" ? { display_name: trimmedName } : {}),
      },
      { onSuccess: () => navigate("/stories", { replace: true }) },
    );
  }

  const errorInfo = registerMutation.isError ? describeApiError(registerMutation.error) : null;

  return (
    <div className="space-y-5">
      <header className="space-y-1">
        <h1 className="text-xl font-semibold text-zinc-900 dark:text-zinc-50">Crear cuenta</h1>
        <p className="text-sm text-zinc-500 dark:text-zinc-400">
          Registra una cuenta para empezar a escribir. El correo debe ser único.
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
          id={`${ids}-name`}
          label="Nombre visible"
          hint="Opcional. Es el nombre que verás en tu cuenta."
        >
          <Input
            id={`${ids}-name`}
            value={displayName}
            onChange={(event) => setDisplayName(event.target.value)}
            autoComplete="nickname"
          />
        </FormField>

        <FormField id={`${ids}-email`} label="Correo electrónico" required error={errors.email}>
          <Input
            id={`${ids}-email`}
            type="email"
            autoComplete="email"
            value={email}
            invalid={Boolean(errors.email)}
            onChange={(event) => setEmail(event.target.value)}
          />
        </FormField>

        <FormField
          id={`${ids}-password`}
          label="Contraseña"
          required
          error={errors.password}
          hint={`Al menos ${MIN_PASSWORD_LENGTH} caracteres. Se guarda siempre cifrada.`}
        >
          <Input
            id={`${ids}-password`}
            type="password"
            autoComplete="new-password"
            value={password}
            invalid={Boolean(errors.password)}
            onChange={(event) => setPassword(event.target.value)}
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

        <Button type="submit" className="w-full" loading={registerMutation.isPending}>
          Crear cuenta
        </Button>
      </form>

      <p className="text-sm text-zinc-500 dark:text-zinc-400">
        ¿Ya tienes cuenta?{" "}
        <Link
          to="/login"
          className="font-medium text-zinc-900 underline-offset-2 hover:underline dark:text-zinc-100"
        >
          Iniciar sesión
        </Link>
      </p>
    </div>
  );
}
