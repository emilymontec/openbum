import type { ReactNode } from "react";

export interface FormFieldProps {
  /** Identificador del control; se usa para `htmlFor` y `aria-describedby`. */
  id: string;
  label: string;
  error?: string;
  hint?: string;
  required?: boolean;
  children: ReactNode;
}

/** Etiqueta + control + ayuda/error, con asociación accesible. */
export function FormField({ id, label, error, hint, required = false, children }: FormFieldProps) {
  const describedBy: string[] = [];
  if (hint) {
    describedBy.push(`${id}-hint`);
  }
  if (error) {
    describedBy.push(`${id}-error`);
  }

  return (
    <div className="space-y-1">
      <label htmlFor={id} className="block text-sm font-medium text-zinc-800 dark:text-zinc-200">
        {label}
        {required ? (
          <span aria-hidden="true" className="ml-0.5 text-red-600">
            *
          </span>
        ) : null}
      </label>
      <div aria-describedby={describedBy.length > 0 ? describedBy.join(" ") : undefined}>
        {children}
      </div>
      {hint && !error ? (
        <p id={`${id}-hint`} className="text-xs text-zinc-500 dark:text-zinc-400">
          {hint}
        </p>
      ) : null}
      {error ? (
        <p id={`${id}-error`} role="alert" className="text-xs font-medium text-red-600 dark:text-red-400">
          {error}
        </p>
      ) : null}
    </div>
  );
}
