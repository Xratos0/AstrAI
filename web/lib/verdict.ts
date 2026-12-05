// Which check set the status, and the one-sentence verdict built from it.
// Mirrors the priority in vetting.vetting_checks: known > fp > suspect > cap (untested always caps).

import { CENTROID_SHIFT_NAME, CHECK_COPY, VERDICT_COPY } from "./check-copy";
import { formatBareLimit, formatCheckValue } from "./check-format";
import { getDict, type Lang } from "./i18n";
import type { Check, CheckEffect, Package, StatusCode } from "./types";

const FAIL_PRIORITY: CheckEffect[] = ["fp", "suspect", "cap"];

/** First failing check by effect priority fp > suspect > cap, then the first untested check. */
export function determiningCheck(checks: readonly Check[]): Check | null {
  for (const effect of FAIL_PRIORITY) {
    const hit = checks.find((c) => c.result === "fail" && c.effect === effect);
    if (hit) return hit;
  }
  return checks.find((c) => c.result === "untested") ?? null;
}

/** The status a determining check of this effect produces; anything else means the data disagree. */
const STATUS_OF_EFFECT: Partial<Record<CheckEffect, StatusCode>> = {
  fp: "false_positive",
  suspect: "fp_suspect",
  cap: "candidate",
};

/** Precedence in vetting_checks: a failure only acts when its effect matches the status it set. */
const STATUS_RANK: Record<StatusCode, number> = {
  known_planet: 4,
  false_positive: 3,
  fp_suspect: 2,
  candidate: 1,
  strong_candidate: 0,
  no_signal: 0,
};
const EFFECT_RANK: Partial<Record<CheckEffect, number>> = { fp: 3, suspect: 2, cap: 1 };

/**
 * For a failed or untested check: "acts" when it carries the status's own rank (two suspect
 * failures both raise suspicion), "overridden" when a higher-priority result set the status.
 */
export function failureRole(check: Check, status: StatusCode): "acts" | "overridden" {
  const rank = EFFECT_RANK[check.effect];
  return rank !== undefined && rank < STATUS_RANK[status] ? "overridden" : "acts";
}

function fill(template: string, values: Record<string, string>): string {
  return template.replace(/\{(\w+)\}/g, (_, k: string) => values[k] ?? "");
}

/** Check name as used inside a sentence (English lower-cases a leading capital word). */
export function checkName(check: Check, lang: Lang, centroidMethod: Package["centroid"]["method"]): string {
  if (check.code === "centroid" && centroidMethod !== "difference_image") return CENTROID_SHIFT_NAME[lang];
  return CHECK_COPY[check.code][lang].name;
}

function inSentence(name: string, lang: Lang): string {
  return lang === "en" && /^[A-Z][a-z]/.test(name) ? name[0].toLowerCase() + name.slice(1) : name;
}

export function verdictSentence(pkg: Package, lang: Lang): string {
  const copy = VERDICT_COPY[lang];
  const { status_code: status, matched_planet: planet, checks } = pkg.verdict;
  const generic = fill(copy.generic, { status: getDict(lang).status[status] });

  if (status === "known_planet") return planet ? fill(copy.known_planet, { planet }) : generic;
  if (status === "no_signal") return copy.no_signal;
  if (status === "strong_candidate") return copy.strong_candidate;

  const check = determiningCheck(checks);
  if (!check || STATUS_OF_EFFECT[check.effect] !== status) return generic;

  if (check.result === "untested") {
    return fill(copy.untested, { check: inSentence(checkName(check, lang, pkg.centroid.method), lang) });
  }
  const key =
    check.code === "centroid" && pkg.centroid.method !== "difference_image" ? "centroid_shift" : check.code;
  const template = copy[key];
  const value = formatCheckValue(check);
  if (!template || (template.includes("{value}") && !value)) return generic;
  return fill(template, { value: value ?? "", limit: formatBareLimit(check) ?? "" });
}
