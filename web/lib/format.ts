// Number formatting for measured values. Every function returns null for a value that was not
// measured; the component decides how to say so (dict.common.notMeasured). Decimal point is
// always "." in both languages so figures read the same as in the paper and the PDF note.

import type { ErrPair, Interval } from "./types";

function finite(v: number | null | undefined): v is number {
  return typeof v === "number" && Number.isFinite(v);
}

export function formatValue(v: number | null | undefined, digits: number): string | null {
  return finite(v) ? v.toFixed(digits) : null;
}

/** "<0.001" for digits = 3: the smallest magnitude the chosen precision can show. */
function belowPrecision(digits: number): string {
  return `<${(10 ** -digits).toFixed(digits)}`;
}

function formatErrSide(e: number | null, digits: number): string | null {
  if (!finite(e)) return null;
  const s = Math.abs(e).toFixed(digits);
  // An uncertainty that rounds to zero must not read as exact certainty.
  return Number(s) === 0 ? belowPrecision(digits) : s;
}

export interface FormattedWithError {
  value: string;
  minus: string | null;
  plus: string | null;
}

export function formatWithError(
  v: number | null | undefined,
  err: ErrPair | null | undefined,
  digits: number,
): FormattedWithError | null {
  const value = formatValue(v, digits);
  if (value === null) return null;
  if (!err) return { value, minus: null, plus: null };
  return { value, minus: formatErrSide(err[0], digits), plus: formatErrSide(err[1], digits) };
}

/** 0.929 -> "92.9%" */
export function formatPct(rate: number | null | undefined, digits = 1): string | null {
  return finite(rate) ? `${(rate * 100).toFixed(digits)}%` : null;
}

/** [0.857, 0.983] -> "85.7–98.3%" (en dash as a range sign) */
export function formatCI(ci: Interval | null | undefined, digits = 1): string | null {
  if (!ci || !finite(ci[0]) || !finite(ci[1])) return null;
  return `${(ci[0] * 100).toFixed(digits)}–${(ci[1] * 100).toFixed(digits)}%`;
}
