import { cn } from "@/utils/cn";

export interface CodeBlockProps {
  code: string;
  label?: string;
  className?: string;
}

/** Bloque de código de solo lectura para identificadores y cargas JSON. */
export function CodeBlock({ code, label, className }: CodeBlockProps) {
  return (
    <div className={cn("space-y-1", className)}>
      {label ? (
        <p className="text-xs font-medium uppercase tracking-wide text-zinc-500 dark:text-zinc-400">
          {label}
        </p>
      ) : null}
      <pre className="overflow-x-auto rounded-md bg-zinc-900 px-3 py-2 text-xs text-zinc-100">
        <code>{code}</code>
      </pre>
    </div>
  );
}
