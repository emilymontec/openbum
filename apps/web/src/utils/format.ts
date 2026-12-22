/** Utilidades de formato para la interfaz (todo en español). */

const BYTE_UNITS = ["B", "KB", "MB", "GB", "TB", "PB"] as const;

/** Formatea bytes en una unidad legible. `null`/`undefined` -> "—". */
export function formatBytes(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return "—";
  }
  if (value <= 0) {
    return "0 B";
  }
  const exponent = Math.min(Math.floor(Math.log(value) / Math.log(1024)), BYTE_UNITS.length - 1);
  const scaled = value / 1024 ** exponent;
  const decimals = scaled >= 100 || exponent === 0 ? 0 : 1;
  return `${scaled.toFixed(decimals)} ${BYTE_UNITS[exponent]}`;
}

/** Formatea un porcentaje 0..100. */
export function formatPercent(value: number | null | undefined, decimals = 0): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return "—";
  }
  return `${value.toFixed(decimals)} %`;
}

/** Formatea una fecha ISO-8601 en hora local legible. */
export function formatDateTime(value: string | null | undefined): string {
  if (!value) {
    return "—";
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }
  return new Intl.DateTimeFormat("es-ES", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

/** Convierte cadenas de formulario a su tipo natural (bool, número, nulo). */
export function parseSettingValue(raw: string): string | number | boolean | null {
  const trimmed = raw.trim();
  if (trimmed === "") {
    return "";
  }
  if (trimmed === "true") {
    return true;
  }
  if (trimmed === "false") {
    return false;
  }
  if (trimmed === "null") {
    return null;
  }
  const asNumber = Number(trimmed);
  if (trimmed !== "" && Number.isFinite(asNumber) && String(asNumber) === trimmed) {
    return asNumber;
  }
  return raw;
}

/** Serializa un valor de ajuste para mostrarlo en un campo de texto. */
export function stringifySettingValue(value: string | number | boolean | null): string {
  if (value === null) {
    return "null";
  }
  return String(value);
}
