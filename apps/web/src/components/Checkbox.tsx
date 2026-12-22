import { forwardRef } from "react";
import type { InputHTMLAttributes, ReactNode } from "react";

import { cn } from "@/utils/cn";

export interface CheckboxProps extends Omit<InputHTMLAttributes<HTMLInputElement>, "type"> {
  label: ReactNode;
}

export const Checkbox = forwardRef<HTMLInputElement, CheckboxProps>(function Checkbox(
  { label, className, id, ...rest },
  ref,
) {
  return (
    <label
      className={cn("inline-flex items-center gap-2 text-sm text-zinc-800 dark:text-zinc-200", className)}
      htmlFor={id}
    >
      <input
        ref={ref}
        id={id}
        type="checkbox"
        className="h-4 w-4 rounded border-zinc-300 text-zinc-600 focus:ring-2 focus:ring-zinc-500 dark:border-zinc-600"
        {...rest}
      />
      <span>{label}</span>
    </label>
  );
});
