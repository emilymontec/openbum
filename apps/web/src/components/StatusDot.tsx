import { cn } from "@/utils/cn";

export type StatusTone = "success" | "warning" | "danger" | "neutral" | "info";

export interface StatusDotProps {
  tone: StatusTone;
  /** Etiqueta visible junto al punto. */
  label?: string;
  /** Texto alternativo si no hay etiqueta visible. */
  srLabel?: string;
  className?: string;
}

const TONE_CLASS: Record<StatusTone, string> = {
  success: "bg-emerald-500",
  warning: "bg-amber-500",
  danger: "bg-red-500",
  neutral: "bg-zinc-400",
  info: "bg-zinc-500",
};

export function StatusDot({ tone, label, srLabel, className }: StatusDotProps) {
  return (
    <span className={cn("inline-flex items-center gap-2 text-sm", className)}>
      <span aria-hidden="true" className={cn("h-2.5 w-2.5 rounded-full", TONE_CLASS[tone])} />
      {label ? <span>{label}</span> : <span className="sr-only">{srLabel ?? "Estado"}</span>}
    </span>
  );
}
