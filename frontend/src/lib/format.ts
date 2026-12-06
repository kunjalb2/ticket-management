/**
 * Pure numeric and date formatting helpers (data-model §5, spec FR-012/FR-013).
 * Guaranteed to never return NaN, undefined, null, or raw floats.
 */

export function formatHours(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return "—";
  }
  if (Math.abs(value) < 0.005) {
    return "0";
  }
  // Round to at most 2 decimal places, trimming trailing zeros
  const rounded = parseFloat(value.toFixed(2));
  return String(rounded);
}

export function formatCount(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return "—";
  }
  return String(Math.round(value));
}

export function formatPercent(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return "—";
  }
  const pct = parseFloat((value * 100).toFixed(1));
  return `${pct}%`;
}

export function formatDate(value: string | Date | null | undefined): string {
  if (!value) {
    return "—";
  }
  const date = typeof value === "string" ? new Date(value) : value;
  if (isNaN(date.getTime())) {
    return "—";
  }
  return date.toLocaleString();
}
