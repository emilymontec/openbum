import { useState } from "react";

import { Button } from "./Button";

export interface CopyButtonProps {
  value: string;
  label?: string;
  copiedLabel?: string;
}

/** Botón que copia un valor (por ejemplo, un identificador) al portapapeles. */
export function CopyButton({ value, label = "Copiar", copiedLabel = "Copiado" }: CopyButtonProps) {
  const [copied, setCopied] = useState(false);

  async function handleCopy() {
    try {
      await navigator.clipboard?.writeText(value);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  }

  return (
    <Button variant="ghost" size="sm" onClick={handleCopy} aria-live="polite">
      {copied ? copiedLabel : label}
    </Button>
  );
}
