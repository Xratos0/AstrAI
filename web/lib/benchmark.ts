// Pure helpers for the Benchmark page. Every number they return is derived from demo/benchmark.json
// (api/benchmark_summary.py); nothing here invents or smooths a value.

import { mergeSeries } from "./chart-data";
import type {
  BenchmarkRow,
  BenchmarkRun,
  BenchmarkStatusCode,
  BenchmarkSummary,
  RoundMetricKey,
  TruthClass,
} from "./types";

/** The four headline rates, in display order. */
export const KPI_KEYS = [
  "detection_rate_confirmed",
  "period_match_rate",
  "fp_caught_rate",
  "planet_false_fp_rate",
] as const satisfies readonly RoundMetricKey[];

/** The pipeline reported a periodic signal (any status except "no signal" or a crashed run). */
export function isDetected(row: Pick<BenchmarkRow, "status_code">): boolean {
  return row.status_code !== "no_signal" && row.status_code !== "error";
}

const CAUGHT: readonly BenchmarkStatusCode[] = ["false_positive", "fp_suspect"];

export interface Fraction {
  num: number;
  den: number;
}

/**
 * The headline rates as "n of d", counted from the test rows of the table (test_v2).
 * A count is returned only when it reproduces the published rate exactly, so a mismatch hides the count
 * instead of showing a number that disagrees with the percentage next to it.
 */
export function headlineFractions(summary: BenchmarkSummary): Partial<Record<RoundMetricKey, Fraction>> {
  const test = summary.targets.filter((r) => r.split === "test");
  const conf = test.filter((r) => r.truth_class === "confirmed");
  const fp = test.filter((r) => r.truth_class === "false_positive");
  const detConf = conf.filter(isDetected);
  const counts: Record<RoundMetricKey, Fraction> = {
    detection_rate_confirmed: { num: detConf.length, den: conf.length },
    period_match_rate: { num: detConf.filter((r) => r.period_match === "match").length, den: detConf.length },
    fp_caught_rate: { num: fp.filter((r) => CAUGHT.includes(r.status_code)).length, den: fp.length },
    planet_false_fp_rate: { num: conf.filter((r) => r.status_code === "false_positive").length, den: conf.length },
  };
  const out: Partial<Record<RoundMetricKey, Fraction>> = {};
  for (const key of KPI_KEYS) {
    const rate = summary.headline.metrics[key];
    const { num, den } = counts[key];
    if (rate != null && den > 0 && Math.abs(num / den - rate) < 1e-9) out[key] = counts[key];
  }
  return out;
}

export type SplitFilter = "all" | "dev" | "test";
export type TruthFilter = "all" | TruthClass;
export type StatusFilter = "all" | BenchmarkStatusCode;

export interface TargetFilters {
  split: SplitFilter;
  truth: TruthFilter;
  status: StatusFilter;
}

export function filterTargets(rows: readonly BenchmarkRow[], f: TargetFilters): BenchmarkRow[] {
  return rows.filter(
    (r) =>
      (f.split === "all" || r.split === f.split) &&
      (f.truth === "all" || r.truth_class === f.truth) &&
      (f.status === "all" || r.status_code === f.status),
  );
}

export interface RoundsLayout {
  /** Category index per column (uPlot needs a numeric x). */
  x: number[];
  /** Run per column; null is the empty column between the dev rounds and the test looks. */
  runs: (BenchmarkRun | null)[];
  /** Dev rounds 4 and 5: tuned on the dev half's misses, never measured on test. */
  inSample: boolean[];
  values: Record<RoundMetricKey, (number | null)[]>;
}

/**
 * Dev rounds in their order, one empty column, then the two test looks. The gap breaks the lines: the
 * rounds are grouped by half, not by time (the first test look ran between dev rounds 2 and 3).
 */
export function roundsLayout(rounds: BenchmarkSummary["rounds"]): RoundsLayout {
  const dev = rounds.filter((r) => r.split === "dev");
  const test = rounds.filter((r) => r.split === "test");
  const cols = [...dev, null, ...test];
  const metric = (key: RoundMetricKey) => cols.map((r) => (r ? r.metrics[key] : null));
  return {
    x: cols.map((_, i) => i),
    runs: cols.map((r) => (r ? r.run : null)),
    inSample: cols.map((r) => r?.label_codes.includes("dev_only_in_sample") ?? false),
    values: {
      detection_rate_confirmed: metric("detection_rate_confirmed"),
      period_match_rate: metric("period_match_rate"),
      fp_caught_rate: metric("fp_caught_rate"),
      planet_false_fp_rate: metric("planet_false_fp_rate"),
    },
  };
}

/**
 * Found / catalogue period for detected confirmed planets. x = catalogue period (days), series 1 = test
 * half (second look), series 2 = dev half (round 5, in-sample).
 */
export type RatioData = [x: number[], test: (number | null)[], dev: (number | null)[]];

export function periodRatioSeries(rows: readonly BenchmarkRow[]): { data: RatioData; nTest: number; nDev: number } {
  const pick = (split: "dev" | "test") =>
    rows.filter(
      (r) =>
        r.split === split &&
        r.truth_class === "confirmed" &&
        isDetected(r) &&
        r.period_days != null &&
        r.period_days > 0 &&
        r.koi_period != null &&
        r.koi_period > 0,
    );
  const test = pick("test");
  const dev = pick("dev");
  const ratio = (r: BenchmarkRow) => (r.period_days as number) / (r.koi_period as number);
  const data = mergeSeries(
    test.map((r) => r.koi_period),
    test.map(ratio),
    dev.map((r) => r.koi_period),
    dev.map(ratio),
  ) as RatioData;
  return { data, nTest: test.length, nDev: dev.length };
}
