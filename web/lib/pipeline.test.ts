import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { PIPELINE } from "./pipeline";

// The numbers on the How it works page, pinned twice: to a fixed list here, and to the Python source
// they come from. If a threshold changes in vetting.py or transit_analyzer.py, this test fails.
const py = (name: string) => readFileSync(resolve(process.cwd(), "..", name), "utf8");

describe("pipeline thresholds", () => {
  it("match the fixed list", () => {
    expect(PIPELINE).toEqual({
      clean: { clipSigmaUpper: 4, windowDays: 1.8 },
      search: { snr: 7.1, shortBandMaxDays: 20, minTransitsShort: 2, minTransitsLong: 3 },
      checks: {
        oddEvenSigma: 3,
        secondarySigma: 3,
        secondaryRatio: 0.1,
        lcCentroidArcsec: 0.4,
        lcCentroidSigma: 3,
        diffImageArcsec: 1.5,
        diffImageZ: 5,
      },
      fit: { walkers: 32, steps: 1500, fastWalkers: 24, fastSteps: 600 },
      rules: { minARs: 1.5, maxRpEarth: 25, keplerYear: [330, 400], snrStrong: 10, mlProbCap: 50 },
    });
  });

  it("match transit_analyzer.py", () => {
    const src = py("transit_analyzer.py");
    expect(src).toMatch(/remove_outliers\(sigma_upper=4\.0,/);
    expect(src).toMatch(/win_len = int\(round\(1\.8 \//);
    expect(src).toMatch(/^SNR_THRESHOLD = 7\.1\b/m);
    expect(src).toMatch(/^SHORT_BAND_MAX_PERIOD = 20\.0\b/m);
    expect(src).toMatch(/^MIN_TRANSITS_SHORT = 2\b/m);
    expect(src).toMatch(/^MIN_TRANSITS_LONG = 3\b/m);
    expect(src).toMatch(/^ODD_EVEN_SIGMA_LIMIT = 3\.0\b/m);
    expect(src).toMatch(/elif sigma >= ODD_EVEN_SIGMA_LIMIT:/);
    expect(src).toMatch(/^SECONDARY_SIGMA_LIMIT = 3\.0\b/m);
    expect(src).toMatch(/^SECONDARY_RATIO_LIMIT = 0\.10\b/m);
    expect(src).toMatch(/if sigma >= SECONDARY_SIGMA_LIMIT and ratio >= SECONDARY_RATIO_LIMIT:/);
    expect(src).toMatch(/^CENTROID_ARCSEC_LIMIT = \{"Kepler": 0\.40,/m);
    expect(src).toMatch(/if sigma >= 3\.0 and delta_arcsec >= arcsec_limit:/);
    expect(src).toMatch(/^DIFF_IMAGE_OFFSET_LIMIT = \{"Kepler": 1\.5,/m);
    expect(src).toMatch(/^DIFF_IMAGE_Z_LIMIT = 5\.0\b/m);
    expect(src).toMatch(/if offset_arcsec > limit and z > DIFF_IMAGE_Z_LIMIT:/);
    expect(src).toMatch(/nwalkers=32, nsteps=1500,/);
    expect(src).toMatch(/mcmc_kwargs = dict\(nwalkers=24, nsteps=600, burn=200\) if fast else \{\}/);
  });

  it("match the benchmark runner (fast mode)", () => {
    expect(py("benchmark/runner.py")).toMatch(/analyze_segments\(segments, mission, target, stellar, fast=True,/);
  });

  it("match vetting.py", () => {
    const src = py("vetting.py");
    expect(src).toMatch(/^SNR_STRONG = 10\.0\b/m);
    expect(src).toMatch(/^MAX_PLANET_RADIUS_EARTH = 25\.0\b/m);
    expect(src).toMatch(/^KEPLER_YEAR_BAND = \(330\.0, 400\.0\)/m);
    expect(src).toMatch(/^MIN_A_RS = 1\.5\b/m);
    expect(src).toMatch(/^ML_PROB_CAP = 50\.0\b/m);
    // Operators shown on the page: Rp > 25, a/R* < 1.5, 330 < P < 400, SNR < 10, probability < 50.
    expect(src).toMatch(/radius > MAX_PLANET_RADIUS_EARTH/);
    expect(src).toMatch(/float\(a_rs\) < MIN_A_RS/);
    expect(src).toMatch(/band\[0\] < float\(period\) < band\[1\]/);
    expect(src).toMatch(/snr < SNR_STRONG/);
    expect(src).toMatch(/prob < ML_PROB_CAP/);
  });
});
