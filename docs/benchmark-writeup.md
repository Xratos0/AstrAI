# How do you know a transit pipeline is right? A blind benchmark for AstrAI

[AstrAI](../README.en.md) is a Python pipeline that takes Kepler/TESS light curves, finds periodic transits with BLS, vets them for false positives, fits them with MCMC, and reports a status such as `ADAY` (candidate) or `SAHTE POZİTİF` (false positive). This write-up is about the part that took longer than building the pipeline: finding out whether its answers are any good, and then improving them without fooling myself.

Everything below comes from the logs and result files in this repository ([`benchmark/dev_log.md`](../benchmark/dev_log.md), [`benchmark/rapor/rapor.md`](../benchmark/rapor/rapor.md), and the raw `.jsonl` files). AstrAI outputs candidates and suspected false positives only; it never declares a planet confirmed.

## 1. Problem

Early in the project I fixed bugs by looking at six hand-picked targets. That works until it doesn't: fixing one star quietly breaks another, and you only notice by accident. The Kepler-22 b case was exactly that. There was no way to answer "is the system better now?" other than staring at plots.

What I wanted was a number I could trust: on stars where the answer is known, how often does the pipeline find the right period, and how often does it correctly flag a false positive, without ever seeing the answer?

## 2. Setup

**Targets.** 200 Kepler objects of interest (KOIs) from the NASA Exoplanet Archive cumulative table: 120 CONFIRMED and 80 FALSE POSITIVE. The false positives are stratified over the catalog's disposition flags: `ss` (stellar eclipse), `co` (centroid offset), `nt` (not transit-like) and `ec` (ephemeris match). One KOI per star (the highest-SNR one), with the star's other KOIs kept aside to check whether extra signals are found. The selection uses a fixed seed and is saved in the repo (`benchmark/targets.csv`).

**Split.** By star, 100 targets for development ("dev", 60 confirmed + 40 FP) and 100 for test (60 + 40). Thresholds and fixes are chosen on dev. The test half is for reporting.

**Blind mode.** The pipeline gets a star name and nothing else. The `BİLİNEN GEZEGEN` shortcut (matching against the NASA archive) is disabled, since otherwise the system just reads the answer. Stellar parameters come from TIC rather than from the confirmed-planet table, because being present in that table already leaks the label. The benchmark stars are removed from the ML training set.

**Download, measure, delete.** A full Kepler light curve is 60-80 MB. For 200 targets that is far more than I wanted on disk, so each target is downloaded, analysed, scored and deleted, with results appended to a JSONL file (the run resumes where it stopped). For the dev half only, a compressed cache of processed arrays (about 87 MB) lets me re-run experiments offline in minutes. Total persistent usage stayed under 1 GB, including the shared lightkurve cache (488 MB) from the app and live tests. The test half is never cached.

**Metrics.** Period match means |ΔP|/P <= 0.1%, among confirmed planets that were detected. The false-positive catch rate counts a false positive as caught if it was labelled `SAHTE POZİTİF` or `SAHTE POZİTİF ŞÜPHESİ`; a false positive that produced no signal at all is not counted as caught, and is reported separately. I also track the opposite error: confirmed planets wrongly called `SAHTE POZİTİF`. All rates carry 95% bootstrap confidence intervals (targets resampled 2000 times). I fixed a stopping rule before looking at results: period match >= 90%, FP catch >= 70%, planets wrongly flagged FP <= 10%, or five improvement rounds, whichever comes first.

## 3. Baseline: dev round 0

| Metric (dev, round 0) | Value |
|---|---|
| Confirmed-planet detection | 88.3% (53/60) |
| Period match (detected confirmed) | 94.3% (50/53) |
| False positives caught | 40.0% (16/40), 95% CI [25.7, 54.2] |
| Planets wrongly labelled `SAHTE POZİTİF` | 8.3% (5/60) |
| Median error: depth / duration / planet radius | −0.4% / +1.2% / +3.8% |

Period recovery and detection were fine. The weak spot was false-positive vetting: 40%. Of 40 false positives, 7 produced no signal, 17 were detected but not flagged, and only 16 were caught. By type: ss 11/16, co 7/20, nt 3/11, ec 2/7.

The most useful finding was that the centroid test fired on none of the 86 detections. The largest measured shift was 0.081", against a 0.40" threshold. The test was dead weight.

## 4. What changed, and why

### 4.1 Difference-image centroid

The light-curve centroid columns turned out to be a dead end. In crowded fields even confirmed planets showed large apparent offsets (median implied offset about 10"; for co-flagged false positives about 60"), and the 90-degree spacecraft rotation between quarters cancelled the signed average.

I switched to the method the Kepler Data Validation pipeline uses (Bryson et al. 2013): take one quarter per spacecraft orientation (four), build a difference image (out-of-transit minus in-transit) from the target pixel files, require a 5x5-window SNR of at least 5, and compare the centroid of the difference image with that of the out-of-transit image in the same window. A signal whose source is offset by more than 1.5" at z > 5 becomes `SAHTE POZİTİF ŞÜPHESİ`. Pixel files are measured and deleted; only the raw offset and z are cached.

**The first design was wrong.** My first version took the flux-weighted centroid of all positive pixels of the difference image and compared it to the catalog position. Offline it looked wonderful: roughly 26 of 40 false positives caught. A review of the approach caught the problem: that centroid is biased toward the centre of the pixel stamp. For off-centre targets pure noise looked like an offset, and shallow real planets on the target star got flagged. The "26/40" was an artifact. I redid the method on saved difference images, and the version that shipped flags 0 confirmed planets and 0 false alarms in noise trials. I also tried 8 quarters instead of 4, and peak-position-by-WCS; neither helped, or they flagged confirmed planets, so they were not added.

The honest payoff was small: FP catch went from 40.0% to 42.5%, because the difference image could be measured on only 29 detections (the rest had too little window SNR, in which case the light-curve result is kept). Two detections became suspects, and both were real false positives. It was small but correct: no planet was blamed.

### 4.2 Suspect rules validated on an independent catalog

After round 1, I looked offline at the 16 detected-but-missed false positives. Four had P between 340 and 376 days (Kepler's orbital year is 372.5 days), two had a fitted a/R\* near 1.0-1.2 (the orbit grazes the star), one had a radius of 27 R⊕. The temptation was obvious: write rules that catch exactly those. That would be overfitting to 100 targets.

Instead I tested each candidate rule against the whole KOI catalog excluding the benchmark stars (2,597 confirmed, 4,755 false positives):

| Rule | False-positive share in region | Confirmed planets lost |
|---|---|---|
| 330 < P < 400 d (Kepler only) | 98% (228/232) | 0.2% (4/2597) |
| Radius > 25 R⊕ (first tried 30) | 99% (1756/1767) | 0.4% (11/2597) |
| a/R\* < 1.5 (catalog `koi_dor`) | 99.8% (454/455) | 0.04% (1/2597) |

For a/R\*, `koi_dor` is NASA's own fit, not my MCMC estimate (which uses a stellar-density prior). So this validates the threshold, not my estimator. I say so in the code comment. All three rules yield `SAHTE POZİTİF ŞÜPHESİ`, not a hard `SAHTE POZİTİF`. Because only the decision rules changed, round 2 was scored by re-applying `vetting.decide` to round 1's measurements (`benchmark.rescore`, with a consistency test): FP catch rose from 42.5% to 60.0%, and nt jumped from 0.27 to 0.82.

### 4.3 Odd-even error floor (A2)

In round 2, 5 confirmed planets were labelled `SAHTE POZİTİF`, four of them by the odd-even test. The test computed its error from white noise only. At high SNR, spots, transit-timing variations and red noise move the depth from transit to transit by more than white noise suggests, so tiny real differences became "significant". The fix: error = max(white-noise error, standard error of per-epoch depths), when each parity has at least 3 epochs. The 3-sigma threshold stayed. On dev, planets wrongly flagged FP went from 5 to 1 (8.3% to 1.7%), at the cost of 2 lost false positives (FP catch 60.0% to 55.0%); the confidence intervals overlap. In a 40-seed synthetic check the new sigma has an RMS of about 1.4 instead of 1, so the floor still slightly underestimates real scatter. I kept that note in the log.

### 4.4 Engineering that mattered more than expected

- **MCMC infinite loop.** `fit_transit` could hang on stars with a catalog a/R\* below 1 or above 5000, or on densely folded data (more than 5000 in-transit points). Fixed in `fe757fe`; rows 73-100 of round 0 were run with the fix and rows 1-72 without. I judged the two parts comparable because detection and vetting logic were identical (the fix only affects run time on those stars).
- **Lightkurve stdout race.** In parallel downloads, a stdout race caused about 137 unnecessary re-downloads in round 0. After the fix, one 17-segment star went from 39 s to 15 s, and the test run had 1 retry.
- **Parallel runner** (`--workers`). A round fell from about 3 hours to about 45 minutes. Separately, profiling a single Kepler-8 analysis (BLS dominated) and optimising it cut analysis time from 286 s to 132 s.

## 5. Results

| | Dev r0 | Dev r1 | Dev r2 | Dev r3 | Test, 1st look | Test, 2nd look |
|---|---|---|---|---|---|---|
| Detection (confirmed) | 88.3% | 88.3% | 88.3% | 88.3% | 93.3% | 93.3% |
| Period match | 94.3% | 94.3% | 94.3% | 94.3% | 92.9% | 92.9% |
| FP catch | 40.0% | 42.5% | 60.0% | 55.0% | 75.0% | 72.5% |
| FP catch 95% CI | [25.7, 54.2] | n/a | [44.4, 75.0] | [38.6, 71.1] | [61.4, 87.2] | [58.3, 85.7] |
| Planets wrongly `SAHTE POZİTİF` | 8.3% | 8.3% | 8.3% | 1.7% | 6.7% | 5.0% |

(Round 1 and round 2 use `dev_r1.jsonl`/`dev_r2.jsonl`; I did not compute a bootstrap interval for round 1.)

**Test, first look.** After I stopped improving (the dev FP target of 70% was never reached; I chose to stop improving after round 2 and move to the test half), I ran the test half once: FP catch 75.0% [61.4, 87.2], period match 92.9%, planets wrongly flagged 6.7%, with the stopping rule met. By type: ss 0.92, co 0.58, nt 0.78, ec 0.67.

**Test, second look, with a caveat.** After the A2 change and a final review round, I re-ran the test half with the current code. FP catch became 72.5% [58.3, 85.7], planets wrongly flagged 5.0% [0.0, 11.1], period match 92.9% [85.7, 98.3], detection 93.3% [86.4, 98.5], median radius error +1.9%. This is the headline in the report, and the stopping rule is still met. **But the test half has now been looked at twice**, and the second run came after I had seen the first run's failures. Treat the second look as slightly optimistic and not independent. I kept both result files.

The gap between dev (55-60%) and test (72-75%) is mostly sampling error: with 40 false positives per half, the intervals span about 30 points and overlap. I do not claim the test half is intrinsically easier or the pipeline better than dev suggests.

### 5b. Clean test2 set, single look

After the second test look I drew a new set of 200 KOIs (120 confirmed, 80 false positives; seed 20261212; commit `782a1f5`) with no star in common with the earlier 200, retrained the ML model excluding all 400 stars (physical AUC on the held-out KOI test set 0.965, previously 0.968), and froze code and model at `299c4b2` before running. I ran it once. Earlier columns in section 5 were produced with the previous model and were not re-scored.

| | Test2 (single look, code 299c4b2) | 95% CI |
|---|---|---|
| Detection (confirmed) | 98.3% | [95.7, 100.0] |
| Period match | 95.8% | [91.6, 99.1] |
| FP catch | 70.0% (56/80) | [59.5, 79.8] |
| Planets wrongly `SAHTE POZİTİF` | 3.3% (4/120) | [0.8, 6.8] |
| Planets `SAHTE POZİTİF ŞÜPHESİ` | 2.5% (3/120) | [0.0, 5.6] |
| Median error: depth / duration / radius | -0.3% / +0.9% / +4.3% | not computed (not a rate) |

Stopping rule (period >= 90%, FP catch >= 70%, planets wrongly flagged FP <= 10%): **met**. FP catch is exactly at the 70% threshold, and its interval runs from 59.5% to 79.8%. By type: ss 0.82, co 0.50, nt 0.69, ec 0.53 (no CI computed). The FP type mix differs from the original set (test2: ss 39 / co 28 / nt 29 / ec 17; `targets.csv`: 41 / 39 / 20 / 10), so the overall FP-catch figures of the two columns are not like-for-like.

The run took three invocations of the identical command: NASA MAST had an outage (TimeoutError / RemoteServiceError) and one download hung; the runner's resume dropped error rows and retried them. Code, thresholds and model did not change between invocations. The result has 200 rows, 0 errors. Raw data: `benchmark/rapor/data/test2.jsonl`; metrics and intervals: `benchmark/rapor_test2/metrics.txt`.

## 6. What still fails

- **Long-period planets (partly fixed after this write-up's results).** Kepler-22 b (K00087.01, P = 289.9 d) was missed through round 3. Running the search step by step showed why: its four ~430 ppm transits were clean, but 1–3-day dips two to three times deeper (thermal/focus systematics) captured the periodogram, and after the single-event veto ran out of rounds it masked a real transit. No transit around this star can last that long at any searched period, so dips whose best-fitting box is longer than 1.5 × the central transit duration at the longest period are now masked before the search. On dev (round 4, dev only) detection of confirmed planets went from 88.3% to 95.0%: Kepler-22 b, K02482.01 and K04015.01 are found at the catalog period, K07016.01 at a wrong period (and flagged by the Kepler-year rule). Kepler-22 now passes the live test. The remaining three dev misses had two other causes. K04506.01 (P = 5.6 d, SNR ≈ 12) is below threshold in the first 400 days that the short-period band uses for speed, and above it over the full four years; when nothing is found, the short band is now searched again over the full baseline. K02525.01 and K05581.01 sat behind many short, deep single events that exhausted a four-round single-event veto; it now runs up to ten rounds. Round 5 on dev finds all 60 confirmed planets. Side effect: five false positives that produced no signal before are now detected and labelled candidates. Both changes were developed by looking at dev's misses and were not measured on the test split, so treat the 100% as an optimistic, in-sample number.
- **False positives that are never detected.** 12.5% of test false positives (5 of 40) produce no signal. They cannot be vetted.
- **Missed false positives labelled candidates.** On test, six false positives remain `ADAY` or `KUVVETLİ ADAY` (K01568.01, K01640.01, K02089.01, K02549.01, K06915.01, K08051.01). co is the weakest type (57.9%). On dev, the difference image could be measured on only 29 of 86 detections, so most signals fall back to the light-curve result.
- **Locking onto the wrong planet.** K02248.01 (catalog 2.8181 d, found 0.76196 d) and K02210.02 (catalog 210.63 d, found 2.8889 d) were matched to a sibling KOI of the same star. My target selection removed CANDIDATE KOIs per star, so the target is not always the star's strongest signal; this is a property of the benchmark as much as of the pipeline. K04441.01 came out at exactly double its period, and K05706.01 at 328.75 d versus 425.48 d.
- **Radius outliers.** On dev round 0, 8 of 50 planets had radius errors above 30%, while depth and Rp/R\* errors were all under 30%. That points to the stellar radius (from TIC), not the photometry, though I have not yet compared radii directly. 5 of 100 test stars fell back to solar values.
- **Physical ML is weaker than the legacy model.** On the test half (91 detected targets) the physical model scores AUC 0.849 against 0.900 for the older model that includes SNR (dev: 0.845 vs 0.871 at round 3). One example from dev: HAT-P-7 b got a 17.4% planet probability from the physical model and 45.6% from the legacy one. The legacy model includes `koi_model_snr`, which is an output of the Kepler pipeline's own fit rather than an independent physical feature, so I kept the physical model in production even though it scores lower on these sets. It also scores 0.965 cross-validated on the KOI catalog and about 0.90 on the benchmark stars with catalog features, but 0.85 when fed my own measurements, so the limit is measurement quality (stellar radius above all), not the classifier. A model comparison (XGBoost, HistGradientBoosting, Random Forest, MLP, logistic regression) was tied within noise among the first four, with logistic regression far behind. These AUC figures were produced with the previous model, before the benchmark stars were excluded from training; those figures were not re-measured with the retrained model. The retrained model's AUC on test2 (n=195, detected targets only) is 0.878 for the physical model and 0.899 for the SNR-including legacy model.
- **Label noise.** The reference is the KOI catalog, which has its own errors, and the sample is small.
- **Planets wrongly flagged.** On test, `K02368.01`, `K03032.01` and `K04441.01` remain wrongly called `SAHTE POZİTİF`, and `K01439.01` (P = 394.6 d) is labelled a suspect by the orbital-year rule, exactly the roughly 0.2% loss the catalog analysis predicted.

## 7. Lessons

1. **Measure offline on saved data before changing a threshold.** The difference-image design that looked best offline was an artifact of stamp-centre bias. Storing the intermediate data made it possible to catch that before it shipped, and to try variants in minutes.
2. **Validate rules on an independent catalog.** Looking at 16 failures suggests rules; checking them against 7,352 other signals tells you whether they generalise and what they cost in lost planets.
3. **Report confidence intervals, and say when the test set was reused.** With 40 false positives per half, a 15-point difference is mostly noise. And a test set looked at twice is no longer a clean test.
4. **Keep the decision rule-based; use the LLM to explain.** Every status is traceable to a threshold and a test. Gemini explains the verdict after the fact; it cannot change it.
5. **Do not over-read the number.** These are measurements against catalog labels on 400 Kepler stars (two sets of 200). They do not say AstrAI finds planets, and ML models that read the light curve directly (AstroNet, ExoMiner) work at a different level.

## 8. Reproduce

```bash
# metrics from the saved result files
python -m benchmark.metrics --results benchmark/rapor/data/test_v2.jsonl   # test, second look
python -m benchmark.metrics --results benchmark/rapor/data/test.jsonl      # test, first look
python -m benchmark.metrics --results benchmark/rapor/data/dev_r3.jsonl    # dev, final
python -m benchmark.metrics --results benchmark/rapor/data/dev_r2.jsonl

# 95% bootstrap confidence intervals
python -c "import pandas as pd; from benchmark import metrics; r=metrics._load_results('benchmark/rapor/data/test_v2.jsonl'); t=pd.read_csv('benchmark/targets.csv'); print(metrics.bootstrap_ci(r,t))"

# full run (downloads, measures, deletes; needs network)
python -m benchmark.runner --split dev --out benchmark/results/dev.jsonl --workers 4
python -m benchmark.report --results benchmark/results/dev.jsonl --out benchmark/rapor

# classifier comparison
python -m benchmark.model_compare
```

Figures from the test report (second look):

![Period accuracy](../benchmark/rapor/period_accuracy.png)

![Planet radius error](../benchmark/rapor/radius_error.png)

![Confusion matrix](../benchmark/rapor/confusion.png)

![ROC, detected targets only (n=91)](../benchmark/rapor/roc.png)
