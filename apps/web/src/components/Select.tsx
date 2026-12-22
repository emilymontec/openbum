import { forwardRef } from "react";
import type { SelectHTMLAttributes } from "react";

import { cn } from "@/utils/cn";

export interface SelectProps extends SelectHTMLAttributes<HTMLSelectElement> {
  invalid?: boolean;
}

export const Select = forwardRef<HTMLSelectElement, SelectProps>(function Select(
  { className, invalid = false, children, ...rest },
  ref,
) {
  return (
    <select
      ref={ref}
      aria-invalid={invalid || undefined}
      className={cn(
        "block w-full rounded-md border-0 bg-white px-3 py-2 text-sm text-zinc-900 shadow-sm ring-1 ring-inset ring-zinc-300 focus:ring-2 focus:ring-inset focus:ring-zinc-600 disabled:bg-zinc-100 dark:bg-zinc-900 dark:text-zinc-100 dark:ring-zinc-700",
        invalid && "ring-red-500 focus:ring-red-500",
        className,
      )}
      {...rest}
    >
      {children}
    </select>
  );
});
