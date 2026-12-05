import { describe, expect, it } from "vitest";
import { benchmarkFixture, demoBenchmark } from "@/test/benchmark";
import { filterTargets, headlineFractions, periodRatioSeries, roundsLayout } from "./benchmark";

describe("headlineFractions", () => {
  it("rebuilds the headline rates as counts from the test rows of the real summary", () => {
    expect(headlineFractions(demoBenchmark())).toEqual({
      detection_rate_confirmed: { num: 56, den: 60 },
      period_match_rate: { num: 52, den: 56 },
      fp_caught_rate: { num: 29, den: 40 },
      planet_false_fp_rate: { num: 3, den: 60 },
    });
  });

  it("drops a count that does not reproduce the published rate", () => {
    // The fixture's five rows cannot reproduce 0.911 etc., so nothing is shown rather than a wrong count.
    expect(headlineFractions(benchmarkFixture())).toEqual({});
  });
});

describe("filterTargets", () => {
  const rows = demoBenchmark().targets;

  it("filters by half, catalogue class and status", () => {
    expect(rows).toHaveLength(200);
    expect(filterTargets(rows, { split: "test", truth: "all", status: "all" })).toHaveLength(100);
    expect(filterTargets(rows, { split: "dev", truth: "all", status: "all" })).toHaveLength(100);
    expect(filterTargets(rows, { split: "test", truth: "confirmed", status: "all" })).toHaveLength(60);
    expect(filterTargets(rows, { split: "test", truth: "confirmed", status: "false_positive" })).toHaveLength(3);
    expect(filterTargets(rows, { split: "all", truth: "all", status: "no_signal" })).toHaveLength(10);
  });
});

describe("roundsLayout", () => {
  it("puts dev rounds first, a gap, then the two test looks, and marks the in-sample rounds", () => {
    const layout = roundsLayout(benchmarkFixture().rounds);
    expect(layout.runs).toEqual(["dev_r0", "dev_r2", "dev_r3", "dev_r4", "dev_r5", null, "test", "test_v2"]);
    expect(layout.x).toEqual([0, 1, 2, 3, 4, 5, 6, 7]);
    expect(layout.inSample).toEqual([false, false, false, true, true, false, false, false]);
    expect(layout.values.period_match_rate).toEqual([0.943, 0.943, 0.943, 0.966, 0.977, null, 0.822, 0.922]);
    expect(layout.values.fp_caught_rate[5]).toBeNull();
  });
});

describe("periodRatioSeries", () => {
  it("plots found / catalogue period for detected confirmed planets, test and dev as separate series", () => {
    const { data, nTest, nDev } = periodRatioSeries(benchmarkFixture().targets);
    // confirmed + detected: K00011 (dev, ratio 1), K00021 (test, ratio ~1). K00023 has no signal.
    expect(nTest).toBe(1);
    expect(nDev).toBe(1);
    expect(data[0]).toHaveLength(2);
    expect(data[1].filter((v) => v != null)).toHaveLength(1);
    expect(data[2].filter((v) => v != null)).toEqual([1]);
  });

  it("counts the real summary: 56 test and 60 dev detected confirmed planets", () => {
    const { nTest, nDev } = periodRatioSeries(demoBenchmark().targets);
    expect(nTest).toBe(56);
    expect(nDev).toBe(60);
  });
});
