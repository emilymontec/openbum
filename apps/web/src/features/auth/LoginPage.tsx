import { useId, useState } from "react";
import type { FormEvent } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";

import { Button } from "@/components/Button";
import { FormField } from "@/components/FormField";
import { Input } from "@/components/Input";
import { Notice } from "@/components/Notice";
import { describeApiError } from "@/services/apiClient";
import { useAuthStore } from "@/stores/authStore";
import { useLogin } from "./hooks";

interface LoginErrors {
  email?: string;
  password?: string;
}

interface LoginLocationState {
  from?: { pathname?: string };
  reset?: boolean;
}

/** Pantalla de acceso con correo y contraseña. */
export function LoginPage() {
  const ids = useId();
  const navigate = useNavigate();
  const location = useLocation();
  const status = useAuthStore((state) => state.status);
  const loginMutation = useLogin();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<LoginErrors>({});

  const state = (location.state as LoginLocationState | null) ?? {};
  const from = state.from?.pathname ?? "/stories";

  if (status === "authenticated") {
    return <Navigate to={from} replace />;
  }

  function validate(): LoginErrors {
    const next: LoginErrors = {};
    if (email.trim() === "") {
      next.email = "Introduce tu correo.";
    }
    if (password === "") {
      next.password = "Introduce tu contraseña.";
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
    loginMutation.mutate(
      { email: email.trim(), password },
      { onSuccess: () => navigate(from, { replace: true }) },
    );
  }

  const errorInfo = loginMutation.isError ? describeApiError(loginMutation.error) : null;

  return (
    <div className="space-y-5">
      <header className="space-y-1">
        <h1 className="text-xl font-semibold text-zinc-900 dark:text-zinc-50">Iniciar sesión</h1>
        <p className="text-sm text-zinc-500 dark:text-zinc-400">
          Accede con tu correo y tu contraseña.
        </p>
      </header>

      {state.reset ? (
        <Notice>Tu contraseña se restableció. Inicia sesión con la nueva.</Notice>
      ) : null}

      {errorInfo ? (
        <Notice variant="danger" role="alert">
          {errorInfo.code ? `[${errorInfo.code}] ` : ""}
          {errorInfo.message}
        </Notice>
      ) : null}

      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        <FormField id={`${ids}-email`} label="Correo electrónico" required error={errors.email}>
          <Input
            id={`${ids}-email`}
            type="email"
            autoComplete="email"
            value={email}
            invalid={Boolean(errors.email)}
            onChange={(event) => setEmail(event.target.value)}
            autoFocus
          />
        </FormField>

        <FormField id={`${ids}-password`} label="Contraseña" required error={errors.password}>
          <Input
            id={`${ids}-password`}
            type="password"
            autoComplete="current-password"
            value={password}
            invalid={Boolean(errors.password)}
            onChange={(event) => setPassword(event.target.value)}
          />
        </FormField>

        <Button type="submit" className="w-full" loading={loginMutation.isPending}>
          Entrar
        </Button>
      </form>

      <div className="flex flex-col gap-2 text-sm">
        <Link
          to="/forgot-password"
          className="text-zinc-700 underline-offset-2 hover:underline dark:text-zinc-300"
        >
          ¿Olvidaste tu contraseña?
        </Link>
        <span className="text-zinc-500 dark:text-zinc-400">
          ¿No tienes cuenta?{" "}
          <Link
            to="/register"
            className="font-medium text-zinc-900 underline-offset-2 hover:underline dark:text-zinc-100"
          >
            Crear cuenta
          </Link>
        </span>
      </div>
    </div>
  );
}
