export type ClassValue = string | false | null | undefined;

/** Une clases condicionales en una sola cadena. */
export function cn(...values: ClassValue[]): string {
  return values.filter((value): value is string => Boolean(value)).join(" ");
}
