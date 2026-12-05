// Number formatting for measured values. Every function returns null for a value that was not
// measured; the component decides how to say so (dict.common.notMeasured). Decimal point is
// always "." in both languages so figures read the same as in the paper and the PDF note.

import type { ErrPair, Interval } from "./types";

function finite(v: number | null | undefined): v is number {
  return typeof v === "number" && Number.isFinite(v);
}

/** toFixed without a negative zero: -0.0004 at 3 digits is "0.000", never "-0.000". */
function fixed(v: number, digits: number): string {
  const s = v.toFixed(digits);
  return Number(s) === 0 ? s.replace(/^-/, "") : s;
}

export function formatValue(v: number | null | undefined, digits: number): string | null {
  return finite(v) ? fixed(v, digits) : null;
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
  return finite(rate) ? `${fixed(rate * 100, digits)}%` : null;
}

/** 0.0189 -> "+1.9%", -0.0062 -> "-0.6%", a value that rounds to zero -> "0.0%" (no sign). */
export function formatSignedPct(rate: number | null | undefined, digits = 1): string | null {
  const s = formatPct(rate, digits);
  if (s === null) return null;
  return s.startsWith("-") || Number(s.slice(0, -1)) === 0 ? s : `+${s}`;
}

/** [0.857, 0.983] -> "85.7–98.3%" (en dash as a range sign) */
export function formatCI(ci: Interval | null | undefined, digits = 1): string | null {
  if (!ci || !finite(ci[0]) || !finite(ci[1])) return null;
  return `${fixed(ci[0] * 100, digits)}–${fixed(ci[1] * 100, digits)}%`;
}
