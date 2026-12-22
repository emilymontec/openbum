import { cn } from "@/utils/cn";

export interface TabItem<TKey extends string = string> {
  key: TKey;
  label: string;
}

export interface TabsProps<TKey extends string = string> {
  items: Array<TabItem<TKey>>;
  value: TKey;
  onChange: (key: TKey) => void;
  className?: string;
  /** Etiqueta accesible del grupo de pestañas. */
  "aria-label"?: string;
}

/**
 * Barra de pestañas horizontal: componente oficial único para toda la app.
 * Antes existían dos implementaciones casi idénticas (Historias y Fandoms)
 * con tokens de color distintos; este componente las sustituye a ambas.
 */
export function Tabs<TKey extends string = string>({
  items,
  value,
  onChange,
  className,
  "aria-label": ariaLabel,
}: TabsProps<TKey>) {
  return (
    <div
      role="tablist"
      aria-label={ariaLabel}
      className={cn("mb-6 flex flex-wrap gap-1 border-b border-zinc-200 dark:border-zinc-800", className)}
    >
      {items.map((item) => (
        <button
          key={item.key}
          type="button"
          role="tab"
          aria-selected={value === item.key}
          onClick={() => onChange(item.key)}
          className={cn(
            "-mb-px border-b-2 px-4 py-2 text-sm font-medium transition-colors",
            value === item.key
              ? "border-zinc-900 text-zinc-900 dark:border-zinc-100 dark:text-zinc-100"
              : "border-transparent text-zinc-500 hover:text-zinc-800 dark:text-zinc-400 dark:hover:text-zinc-200",
          )}
        >
          {item.label}
        </button>
      ))}
    </div>
  );
}
