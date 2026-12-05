// Numbers shown on the How it works page. Each one is copied from the Python pipeline and pinned to the
// source by lib/pipeline.test.ts, so the page cannot drift from what the code does.
//   transit_analyzer.py: _clean, _window_length, SNR_THRESHOLD, SHORT_BAND_MAX_PERIOD, MIN_TRANSITS_*,
//                        ODD_EVEN_SIGMA_LIMIT, SECONDARY_*, CENTROID_ARCSEC_LIMIT (+ 3σ literal),
//                        DIFF_IMAGE_OFFSET_LIMIT, DIFF_IMAGE_Z_LIMIT, fit_transit defaults
//   vetting.py:          MIN_A_RS, MAX_PLANET_RADIUS_EARTH, KEPLER_YEAR_BAND, SNR_STRONG, ML_PROB_CAP
// Kepler values; TESS uses wider centroid limits. The benchmark runner calls analyze_segments(fast=True),
// whose MCMC is shorter (fastWalkers x fastSteps).

export const PIPELINE = {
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
  rules: { minARs: 1.5, maxRpEarth: 25, keplerYear: [330, 400] as [number, number], snrStrong: 10, mlProbCap: 50 },
};
