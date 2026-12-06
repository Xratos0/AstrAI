// Display strings for vetting-check values and limits. Units follow the package
// (arcsec, sigma, R_earth, days, ratio, percent, fraction) and are shown as ″, σ, R⊕, d, plain, %, %.
// Every function returns null when there is nothing measured to show.

import type { Centroid, Check, Mission } from "./types";

const MINUS = "−";
const NBSP = " ";

function finite(v: number | null | undefined): v is number {
  return typeof v === "number" && Number.isFinite(v);
}

/** toFixed with a typographic minus sign. */
export function fixed(v: number, digits: number): string {
  const s = v.toFixed(digits);
  return s.startsWith("-") ? MINUS + s.slice(1) : s;
}

/** Limits are round numbers: print them without padding zeros (1.5, 25, 0.4). */
function plain(v: number): string {
  return String(Number(v.toPrecision(6))).replace("-", MINUS);
}

/**
 * Arcseconds: one decimal from 1″ up, two between 0.01″ and 1″, one significant figure below,
 * so a 0.0006″ shift never reads as an exact 0.0″.
 */
export function formatArcsec(v: number | null | undefined): string | null {
  if (!finite(v)) return null;
  const a = Math.abs(v);
  const s = a >= 1 ? fixed(v, 1) : a >= 0.01 ? fixed(v, 2) : v === 0 ? "0" : v.toPrecision(1).replace("-", MINUS);
  return `${s}″`;
}

export function formatSigma(v: number | null | undefined): string | null {
  if (!finite(v)) return null;
  return `${fixed(v, Math.abs(v) < 10 ? 2 : 1)}σ`;
}

/** Periods keep the five decimals the pipeline records. */
export function formatPeriod(v: number | null | undefined): string | null {
  return finite(v) ? `${fixed(v, 5)} d` : null;
}

export function formatREarth(v: number | null | undefined): string | null {
  return finite(v) ? `${fixed(v, 2)} R⊕` : null;
}

/** ml_prob / planet_prob are already on a 0 to 100 scale. */
export function formatProb(v: number | null | undefined): string | null {
  return finite(v) ? `${fixed(v, 1)}%` : null;
}

/** Time system of t0 as lightkurve returns it for each mission. */
export function timeSystem(mission: Mission): string {
  if (mission === "Kepler") return "BKJD";
  if (mission === "TESS") return "BTJD";
  return "d";
}

export function formatCheckValue(check: Check): string | null {
  const v = check.value;
  if (!finite(v)) return null;
  switch (check.code) {
    case "known_match": // value is the catalogued period, not a fraction
    case "kepler_year":
      return formatPeriod(v);
    case "centroid":
      return formatArcsec(v);
    case "odd_even":
    case "secondary":
      return formatSigma(v);
    case "snr": // a plain ratio, shown the same way as in the header and the parameters table
      return fixed(v, 1);
    case "radius":
      return formatREarth(v);
    case "a_rs":
      return fixed(v, 2);
    case "ml_prob":
      return formatProb(v);
    case "half_period":
      return null;
  }
}

export interface LimitWords {
  /** "outside {band}" */
  outside: string;
  /** "< {sigma} or depth < {pct}% of primary" */
  secondary: string;
  /** "{offset} or {sigma}" */
  centroid: string;
}

/**
 * The centroid check fails only when the offset is beyond its limit AND significant
 * (transit_analyzer: light-curve shift >= limit and >= 3 sigma; difference image offset > limit
 * and z > DIFF_IMAGE_Z_LIMIT = 5). The package carries only the arcsec limit, so the significance
 * part of the pass condition is fixed text mirroring the pipeline.
 */
const CENTROID_PASS: Record<"difference_image" | "light_curve", { offset: string; sigma: string }> = {
  difference_image: { offset: "≤", sigma: "≤ 5σ" },
  light_curve: { offset: "<", sigma: "< 3σ" },
};

function fill(template: string, values: Record<string, string>): string {
  return template.replace(/\{(\w+)\}/g, (_, k: string) => values[k] ?? `{${k}}`);
}

/** The condition under which the check passes, with its unit ("< 3σ", "≤ 1.5″", "outside 330–400 d"). */
export function formatCheckLimit(
  check: Check,
  words: LimitWords,
  centroidMethod: Centroid["method"] = null,
): string | null {
  const s = limitText(check, words, centroidMethod);
  // Keep a comparison sign with its operands when the cell wraps.
  return s && s.replace(/ ?([<≤≥]) /g, (m: string, sign: string) => (m.startsWith(" ") ? NBSP : "") + sign + NBSP);
}

function limitText(check: Check, words: LimitWords, centroidMethod: Centroid["method"]): string | null {
  const t = check.threshold;
  if (t === null || t === undefined) return null;
  if (Array.isArray(t)) {
    if (check.code === "secondary") return fill(words.secondary, { sigma: `${plain(t[0])}σ`, pct: plain(t[1] * 100) });
    if (check.code === "kepler_year") return fill(words.outside, { band: `${plain(t[0])}–${plain(t[1])} d` });
    return `${plain(t[0])}–${plain(t[1])}`;
  }
  switch (check.code) {
    case "known_match":
      return `±${plain(t * 100)}%`; // relative tolerance on the catalogued period
    case "odd_even":
      return `< ${plain(t)}σ`;
    case "centroid": {
      const pass = CENTROID_PASS[centroidMethod === "difference_image" ? "difference_image" : "light_curve"];
      return fill(words.centroid, { offset: `${pass.offset} ${plain(t)}″`, sigma: pass.sigma });
    }
    case "radius":
      return `≤ ${plain(t)} R⊕`;
    case "a_rs":
      return `≥ ${plain(t)}`;
    case "snr":
      return `≥ ${plain(t)}`;
    case "ml_prob":
      return `≥ ${plain(t)}%`;
    default:
      return plain(t);
  }
}

export type SecondaryNote = { kind: "shallow"; pct: string } | { kind: "noDip" };

/**
 * What a passed secondary-eclipse value means when the bare number could mislead. The check fails only when
 * the eclipse is both significant (>= threshold[0] sigma) and deep (>= threshold[1] of the primary), so a pass
 * at or above the sigma limit means the eclipse was significant but shallow. A negative value is a brightening
 * at phase 0.5, not a dip.
 */
export function secondaryNote(check: Check): SecondaryNote | null {
  if (check.code !== "secondary" || check.result !== "pass" || !finite(check.value)) return null;
  if (check.value < 0) return { kind: "noDip" };
  const t = check.threshold;
  if (Array.isArray(t) && check.value >= t[0]) return { kind: "shallow", pct: plain(t[1] * 100) };
  return null;
}

/** A bare limit for sentences ("10σ", "50%"). */
export function formatBareLimit(check: Check): string | null {
  const t = check.threshold;
  if (typeof t !== "number") return null;
  if (check.code === "ml_prob") return `${plain(t)}%`;
  if (check.code === "odd_even") return `${plain(t)}σ`;
  if (check.code === "centroid") return `${plain(t)}″`;
  return plain(t);
}
