import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import type { BenchmarkRow, BenchmarkSummary, CiKey, Interval } from "@/lib/types";

/** The real summary committed at demo/benchmark.json (dev_r5 + test_v2 rows, 200 targets). */
export function demoBenchmark(): BenchmarkSummary {
  return JSON.parse(readFileSync(resolve(process.cwd(), "..", "demo", "benchmark.json"), "utf8")) as BenchmarkSummary;
}

function ci(lo: number, hi: number): Interval {
  return [lo, hi];
}

const CI_NULLS: Record<CiKey, Interval | null> = {
  detection_rate_confirmed: null,
  period_match_rate: null,
  fp_caught_rate: null,
  planet_false_fp_rate: null,
  planet_suspect_rate: null,
  fp_no_signal_rate: null,
};

function row(over: Partial<BenchmarkRow>): BenchmarkRow {
  return {
    kepid: 1,
    koi: "K00001.01",
    split: "test",
    truth_class: "confirmed",
    status_code: "strong_candidate",
    period_days: 10,
    koi_period: 10,
    period_match: "match",
    rp_earth: 2,
    koi_prad: 2,
    snr: 20,
    centroid_method: "light_curve",
    ...over,
  };
}

/**
 * Hand-written summary: every run carries different values so a test can tell which run a number came
 * from. dev_r5 holds the "too good" in-sample values that must never reach the headline.
 */
export function benchmarkFixture(): BenchmarkSummary {
  return {
    headline: {
      run: "test_v2",
      n: 100,
      metrics: {
        detection_rate_confirmed: 0.911,
        period_match_rate: 0.922,
        fp_caught_rate: 0.733,
        planet_false_fp_rate: 0.044,
        planet_suspect_rate: 0.01,
        fp_no_signal_rate: 0.1,
        alias_rate: 0.02,
        ml_auc_physical: 0.85,
        median_runtime_s: 150,
        n_error: 0,
        detection_rate_fp: 0.8,
      },
      ci: {
        ...CI_NULLS,
        detection_rate_confirmed: ci(0.861, 0.961),
        period_match_rate: ci(0.872, 0.972),
        fp_caught_rate: ci(0.583, 0.857),
        planet_false_fp_rate: ci(0, 0.111),
      },
      fp_caught_by_type: { ss: 0.92, co: 0.5789, nt: 0.6667, ec: null },
      rel_err: {
        depth: { median: -0.0004, p16: -0.027, p84: 0.0129, n: 52 },
        rp_rs: { median: 0.0088, p16: -0.0273, p84: 0.0478, n: 52 },
        rp_earth: { median: 0.0189, p16: -0.1219, p84: 0.1841, n: 52 },
        duration: { median: null, p16: null, p84: null, n: 0 },
      },
      confusion: {
        confirmed: { strong_candidate: 38, candidate: 14, no_signal: 4, fp_suspect: 1, false_positive: 3 },
        false_positive: { false_positive: 17, fp_suspect: 12, no_signal: 5, candidate: 4, strong_candidate: 2 },
      },
      note_codes: ["test_reused"],
    },
    first_look: {
      run: "test",
      metrics: {
        detection_rate_confirmed: 0.811,
        period_match_rate: 0.822,
        fp_caught_rate: 0.633,
        planet_false_fp_rate: 0.055,
        planet_suspect_rate: 0.02,
        fp_no_signal_rate: 0.12,
      },
      ci: { ...CI_NULLS, period_match_rate: ci(0.7, 0.9) },
    },
    rounds: [
      { run: "dev_r0", split: "dev", label_codes: [], metrics: m(0.88, 0.943, 0.4, 0.083) },
      { run: "dev_r2", split: "dev", label_codes: [], metrics: m(0.88, 0.943, 0.6, 0.083) },
      { run: "dev_r3", split: "dev", label_codes: [], metrics: m(0.88, 0.943, 0.55, 0.017) },
      { run: "dev_r4", split: "dev", label_codes: ["dev_only_in_sample"], metrics: m(0.95, 0.966, 0.533, 0.0167) },
      { run: "dev_r5", split: "dev", label_codes: ["dev_only_in_sample"], metrics: m(1, 0.977, 0.511, 0.0123) },
      { run: "test", split: "test", label_codes: [], metrics: m(0.811, 0.822, 0.633, 0.055) },
      { run: "test_v2", split: "test", label_codes: [], metrics: m(0.911, 0.922, 0.733, 0.044) },
    ],
    targets: [
      row({ kepid: 11, koi: "K00011.01", split: "dev" }),
      row({ kepid: 12, koi: "K00012.01", split: "dev", truth_class: "false_positive", status_code: "fp_suspect", period_days: 20, koi_period: 10, period_match: "double", centroid_method: "difference_image" }),
      row({ kepid: 21, koi: "K00021.01", period_days: 3.1415926, koi_period: 3.14159 }),
      row({ kepid: 22, koi: "K00022.01", truth_class: "false_positive", status_code: "false_positive", period_days: 5, koi_period: 10, period_match: "half" }),
      row({ kepid: 23, koi: "K00023.01", status_code: "no_signal", period_days: null, period_match: null, rp_earth: null, snr: 6.2, centroid_method: null }),
    ],
    provenance: { generated_at: "2026-12-05T20:18:29Z", code_commit: "0238dbf" },
  };
}

function m(detection: number, period: number, fpCaught: number, planetFalseFp: number) {
  return {
    detection_rate_confirmed: detection,
    period_match_rate: period,
    fp_caught_rate: fpCaught,
    planet_false_fp_rate: planetFalseFp,
  };
}
