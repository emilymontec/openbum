import { useId, useState } from "react";
import type { FormEvent } from "react";
import { Link } from "react-router-dom";

import { Button } from "@/components/Button";
import { FormField } from "@/components/FormField";
import { Input } from "@/components/Input";
import { Notice } from "@/components/Notice";
import { describeApiError } from "@/services/apiClient";
import { useRequestPasswordReset } from "./hooks";

/**
 * Pantalla de solicitud de recuperación. La respuesta es siempre la misma
 * exista o no la cuenta: el servidor nunca revela si un correo está registrado.
 */
export function ForgotPasswordPage() {
  const ids = useId();
  const requestMutation = useRequestPasswordReset();
  const [email, setEmail] = useState("");
  const [error, setError] = useState<string | null>(null);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = email.trim();
    if (trimmed === "" || !trimmed.includes("@")) {
      setError("Introduce un correo electrónico válido.");
      return;
    }
    setError(null);
    requestMutation.mutate({ email: trimmed });
  }

  const errorInfo = requestMutation.isError ? describeApiError(requestMutation.error) : null;

  if (requestMutation.isSuccess) {
    return (
      <div className="space-y-5">
        <header className="space-y-1">
          <h1 className="text-xl font-semibold text-zinc-900 dark:text-zinc-50">
            Revisa tu correo
          </h1>
          <p className="text-sm text-zinc-500 dark:text-zinc-400">
            Si existe una cuenta con ese correo, te hemos enviado un enlace para restablecer la
            contraseña.
          </p>
        </header>

        <Notice>
          El enlace caduca en unos minutos y solo puede usarse una vez. Revisa también la carpeta
          de correo no deseado.
        </Notice>

        <Link
          to="/login"
          className="block text-sm font-medium text-zinc-900 underline-offset-2 hover:underline dark:text-zinc-100"
        >
          Volver al acceso
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <header className="space-y-1">
        <h1 className="text-xl font-semibold text-zinc-900 dark:text-zinc-50">
          Recuperar contraseña
        </h1>
        <p className="text-sm text-zinc-500 dark:text-zinc-400">
          Introduce el correo de tu cuenta y te enviaremos un enlace para restablecerla.
        </p>
      </header>

      {errorInfo ? (
        <Notice variant="danger" role="alert">
          {errorInfo.code ? `[${errorInfo.code}] ` : ""}
          {errorInfo.message}
        </Notice>
      ) : null}

      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        <FormField id={`${ids}-email`} label="Correo electrónico" required error={error ?? undefined}>
          <Input
            id={`${ids}-email`}
            type="email"
            autoComplete="email"
            value={email}
            invalid={Boolean(error)}
            onChange={(event) => setEmail(event.target.value)}
            autoFocus
          />
        </FormField>

        <Button type="submit" className="w-full" loading={requestMutation.isPending}>
          Enviar enlace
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
