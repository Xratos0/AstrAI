// Single mapping from verdicts and checks to visual tones. Status colours exist only for
// pass / fail / suspect / untested; everything else stays neutral so colour always means something.

import type { BenchmarkStatusCode, Check } from "./types";

/**
 * pass     check passed / no false-positive flags
 * fail     false positive (or a check whose failure makes it one)
 * suspect  suspected false positive
 * untested could not be measured or produced no verdict
 * cap      failed a check that only limits the status to "candidate" (no status colour)
 * known    matches a catalogued planet (uses the accent, not a status colour)
 * neutral  not applicable / informational
 */
export type Tone = "pass" | "fail" | "suspect" | "untested" | "cap" | "known" | "neutral";

export function checkTone(check: Pick<Check, "result" | "effect">): Tone {
  switch (check.result) {
    case "untested":
      return "untested";
    case "not_applicable":
      return "neutral";
    case "pass":
      return check.effect === "info" ? "neutral" : "pass";
    case "fail":
      if (check.effect === "fp") return "fail";
      if (check.effect === "suspect") return "suspect";
      if (check.effect === "cap") return "cap";
      return "neutral";
  }
}

const STATUS_TONE: Record<BenchmarkStatusCode, Tone> = {
  known_planet: "known",
  strong_candidate: "pass",
  candidate: "neutral",
  fp_suspect: "suspect",
  false_positive: "fail",
  no_signal: "untested",
  error: "untested",
};

export function statusTone(code: BenchmarkStatusCode): Tone {
  return STATUS_TONE[code];
}
