// Mirrors of the JSON the Python API serves. Sources of truth:
//   analysis package  -> api/package.py (build_package) + vetting.py (vetting_checks)
//   benchmark summary -> api/benchmark_summary.py (demo/benchmark.json)
//   demo index        -> scripts/build_demo.py (write_index)
// Every number the pipeline could not measure arrives as null; the UI shows "Not measured".

export type StatusCode =
  | "no_signal"
  | "false_positive"
  | "fp_suspect"
  | "candidate"
  | "strong_candidate"
  | "known_planet";

/** Benchmark rows can also carry "error" (the run crashed for that target). */
export type BenchmarkStatusCode = StatusCode | "error";

export type Mission = "Kepler" | "TESS" | (string & {});

/** [minus, plus] magnitudes; one side may be missing. [null, null] is sent as null. */
export type ErrPair = [number | null, number | null];

export interface ValueWithError {
  value: number | null;
  err: ErrPair | null;
}

// ------------------------------------------------------------------ vetting checks

export type CheckCode =
  | "known_match"
  | "odd_even"
  | "half_period"
  | "secondary"
  | "centroid"
  | "radius"
  | "kepler_year"
  | "a_rs"
  | "snr"
  | "ml_prob";

export type CheckResult = "pass" | "fail" | "untested" | "not_applicable";

/**
 * What a failure of this check does to the status. For pass / not_applicable it is the
 * effect the check *would* have had if it failed. "info" is only used by known_match.
 */
export type CheckEffect = "fp" | "suspect" | "cap" | "info";

export type CheckUnit = "fraction" | "sigma" | "arcsec" | "R_earth" | "days" | "ratio" | "percent";

export interface Check {
  code: CheckCode;
  result: CheckResult;
  effect: CheckEffect;
  value: number | null;
  /** A single limit, a [low, high] band (kepler_year) or [sigma, ratio] (secondary). */
  threshold: number | [number, number] | null;
  unit: CheckUnit | null;
}

export interface Verdict {
  status_code: StatusCode;
  matched_planet: string | null;
  checks: Check[];
}

// ------------------------------------------------------------------ analysis package

export type StarSourceKind = "nasa" | "tic" | "solar_fallback";

export interface Star {
  source_kind: StarSourceKind;
  source_label: string | null;
  teff_k: number | null;
  radius_rsun: number | null;
  mass_msun: number | null;
  logg: number | null;
  is_fallback: boolean;
}

export interface PeriodCorrection {
  from_days: number | null;
  to_days: number | null;
  action: "doubled" | "halved";
}

export interface Detection {
  detected: boolean;
  snr: number | null;
  n_transits: number | null;
  period_correction: PeriodCorrection | null;
}

export interface Params {
  period_days: number | null;
  t0: number | null;
  depth_ppm: ValueWithError;
  rp_rs: ValueWithError;
  rp_earth: number | null;
  b: ValueWithError;
  inclination_deg: ValueWithError;
  a_rs: ValueWithError;
  a_rs_prior: number | null;
  duration_hours: ValueWithError;
  semi_major_axis_au: number | null;
  teq_k: number | null;
}

export interface AdditionalSignal {
  period_days: number | null;
  depth_ppm: number | null;
  duration_hours: number | null;
  snr: number | null;
  n_transits: number | null;
}

export interface Centroid {
  method: "difference_image" | "light_curve" | null;
  shift_arcsec: number | null;
  offset_arcsec: number | null;
  z: number | null;
}

export interface MlFeature {
  feature: string;
  value: number | null;
  shap: number | null;
}

export interface Ml {
  /** Percent on a 0 to 100 scale (93.5), not a 0 to 1 rate. Advisory only. */
  planet_prob: number | null;
  features: MlFeature[];
}

export interface LightCurve {
  /** Binned out-of-transit series. */
  t: (number | null)[];
  f: (number | null)[];
  /** Full-resolution points around each transit. */
  transit_t: (number | null)[];
  transit_f: (number | null)[];
  transit_times: (number | null)[];
}

export interface Folded {
  /** Phase offset from mid-transit, in days. */
  t: (number | null)[];
  f: (number | null)[];
  model_t: (number | null)[] | null;
  model_f: (number | null)[] | null;
  binned: boolean;
}

export interface Package {
  schema: number;
  meta: {
    slug: string;
    target: string;
    mission: Mission;
    generated_at: string;
    code_commit: string | null;
    mode: "recorded" | "live";
  };
  star: Star;
  verdict: Verdict;
  detection: Detection;
  params: Params;
  additional_signals: AdditionalSignal[];
  centroid: Centroid;
  ml: Ml | null;
  lightcurve: LightCurve;
  folded: Folded | null;
  /** File names when present; download through /api/targets/{slug}/files/{pdf|tex}. */
  files: { pdf: string | null; tex: string | null };
}

// ------------------------------------------------------------------ demo index

export type DemoRole =
  | "small_rocky"
  | "hot_jupiter"
  | "long_period"
  | "eclipsing_binary"
  | "background_source"
  | "candidate";

export interface DemoTarget {
  slug: string;
  target: string;
  mission: Mission;
  /** Live items carry no role. */
  role: DemoRole | null;
  /** "demo": recorded index entry. "live": a package produced by a live run. */
  source: "demo" | "live";
  /** Live items arrive with "ok"; only demo items carry a vetting status. */
  status_code: StatusCode | "ok";
  generated_at: string;
}

export interface Health {
  ok: boolean;
  mode: "demo";
  live?: boolean;
}

// ------------------------------------------------------------------ live jobs (api/live_jobs.py)

export type StepCode = "star" | "download" | "search" | "checks" | "difference_image" | "fit" | "classify" | "note";

export type StepState = "pending" | "running" | "done" | "skipped";

export type LiveErrorCode = "not_found" | "network" | "cancelled" | "timeout" | "internal";

export interface LiveJob {
  job_id: string;
  target: string;
  slug: string;
  state: "running" | "done" | "failed" | "cancelled";
  started_at: string;
  steps: { code: StepCode; state: StepState }[];
  error_code: LiveErrorCode | null;
}

// ------------------------------------------------------------------ benchmark summary

/** All rates are 0 to 1 and null when their denominator was 0. */
export interface HeadlineMetrics {
  detection_rate_confirmed: number | null;
  period_match_rate: number | null;
  fp_caught_rate: number | null;
  planet_false_fp_rate: number | null;
  planet_suspect_rate: number | null;
  fp_no_signal_rate: number | null;
  alias_rate: number | null;
  ml_auc_physical: number | null;
  median_runtime_s: number | null;
  n_error: number;
  detection_rate_fp: number | null;
}

export type CiKey =
  | "detection_rate_confirmed"
  | "period_match_rate"
  | "fp_caught_rate"
  | "planet_false_fp_rate"
  | "planet_suspect_rate"
  | "fp_no_signal_rate";

export type Interval = [number, number];

export type RoundMetricKey =
  | "detection_rate_confirmed"
  | "period_match_rate"
  | "fp_caught_rate"
  | "planet_false_fp_rate";

export interface RelErr {
  median: number | null;
  p16: number | null;
  p84: number | null;
  n: number;
}

export type TruthClass = "confirmed" | "false_positive";

/** KOI false-positive flags: stellar eclipse, centroid offset, not transit-like, ephemeris match. */
export type FpType = "ss" | "co" | "nt" | "ec";

export type PeriodMatch = "match" | "double" | "half" | "wrong" | "none";

export interface BenchmarkRow {
  kepid: number;
  koi: string | null;
  split: "dev" | "test";
  truth_class: TruthClass | null;
  status_code: BenchmarkStatusCode;
  period_days: number | null;
  koi_period: number | null;
  period_match: PeriodMatch | null;
  rp_earth: number | null;
  koi_prad: number | null;
  snr: number | null;
  centroid_method: "difference_image" | "light_curve" | null;
}

export type BenchmarkRun = "dev_r0" | "dev_r2" | "dev_r3" | "dev_r4" | "dev_r5" | "test" | "test_v2";

export interface BenchmarkSummary {
  headline: {
    run: "test_v2";
    n: number;
    metrics: HeadlineMetrics;
    ci: Record<CiKey, Interval | null>;
    fp_caught_by_type: Partial<Record<FpType, number | null>>;
    rel_err: Partial<Record<"depth" | "rp_rs" | "rp_earth" | "duration", RelErr>>;
    /** truth class -> status code -> count */
    confusion: Partial<Record<TruthClass, Partial<Record<BenchmarkStatusCode, number>>>>;
    note_codes: "test_reused"[];
  };
  first_look: {
    run: "test";
    metrics: Record<CiKey, number | null>;
    ci: Record<CiKey, Interval | null>;
  };
  rounds: {
    run: BenchmarkRun;
    split: "dev" | "test";
    label_codes: "dev_only_in_sample"[];
    metrics: Record<RoundMetricKey, number | null>;
  }[];
  /** Rows for dev_r5 then test_v2, 100 each. */
  targets: BenchmarkRow[];
  provenance: { generated_at: string; code_commit: string | null };
}
