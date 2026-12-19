# AstrAI: Kepler/TESS Exoplanet Transit Analysis and Blind Benchmark

🇹🇷 Türkçe: [README.md](README.md) · Technical write-up: [docs/benchmark-writeup.md](docs/benchmark-writeup.md)

[![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12%20%7C%203.14-blue.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![ML](https://img.shields.io/badge/ML-XGBoost%2096.5%25%20AUC%20(KOI)-brightgreen.svg)](https://xgboost.readthedocs.io/)
[![Benchmark](https://img.shields.io/badge/Blind%20test-93%25%20period%20%7C%2073%25%20FP%20caught-informational.svg)](benchmark/rapor/rapor.md)
[![XAI](https://img.shields.io/badge/XAI-SHAP%20Explainability-blueviolet.svg)](https://shap.readthedocs.io/)
[![Data](https://img.shields.io/badge/Data-NASA%20MAST%20%26%20Exoplanet%20Archive-red.svg)](https://mast.stsci.edu/)

AstrAI is an end-to-end pipeline for exoplanet transit analysis. It takes photometric time series from NASA's Kepler and TESS missions, finds periodic transits with Box Least Squares (BLS), runs false-positive tests, fits the transit with Bayesian MCMC, and scores the signal with an XGBoost classifier (with SHAP explanations). An optional Gemini panel in the Gradio app can explain the result.

Two design choices matter more than the feature list:

- **The verdict is rule-based.** The final status comes from [`vetting.py`](vetting.py), not from a language model. The optional Gemini panel only explains the decision after it has been made.
- **It is measured.** A 200-target blind benchmark with a held-out test half tells you how often the pipeline is right and where it fails (see [Benchmark results](#-benchmark-results-blind-test)).

AstrAI outputs *candidates* and *suspected false positives*. It never declares a planet "confirmed" or "validated"; that requires independent observations.

---

## 🏗️ Architecture

```mermaid
flowchart TD
    A[Target, e.g. Kepler-7] --> B[Catalog Engine: NASA Exoplanet Archive & TIC]
    B --> C[Transit Analyzer: Lightkurve & BLS periodogram]
    C --> D1[Difference-image centroid test]
    C --> D2[Odd-even transit depth test]
    C --> E[Bayesian MCMC: emcee & corner plots]
    E --> F[JWST feasibility & atmospheric scale height]
    C & B --> G[ML validator: XGBoost & SHAP]
    C & D1 & D2 & E & G --> R[Rule-based vetting: vetting.py]
    R --> H[Astro Agent: optional Gemini panel explains the verdict]
    C & E --> V[Visualizer: Plotly light curve & 3D orbit]
    H & G & E --> I[Paper generator: AAS LaTeX & ReportLab PDF]
    I & V --> J[Gradio app & downloadable reports]
```

---

## 🚀 Capabilities

1. **Autonomous NASA photometry.** Queries MAST for Kepler and TESS data, stitches multiple quarters or sectors, filters outliers, and runs a BLS period search.
2. **False-positive vetting.**
   - *Difference-image centroid test* (the method used by the Kepler Data Validation pipeline): compares in-transit and out-of-transit pixel images from target pixel files and flags signals whose source is offset from the target.
   - *Odd-even test:* compares odd and even transit depths to catch eclipsing binaries, with an error floor based on the scatter of per-transit depths.
   - *Secondary eclipse test* at phase 0.5.
   - *Physical plausibility rules* (Kepler orbital-year period band, a/R\* < 1.5, radius > 25 R⊕), each validated on the KOI catalog (see below).
3. **Bayesian MCMC.** `emcee` posteriors for depth, duration, impact parameter and mid-time (16/50/84 percentiles) and corner plots.
4. **Explainable ML.** An XGBoost classifier trained on the KOI catalog with SHAP plots showing which physical features drove the score. The production model uses physical features only (no SNR); see [Why XGBoost?](#-why-xgboost-a-measured-comparison).
5. **Optional three-agent Gemini panel (Gradio app only, needs `GEMINI_API_KEY`).** An astrophysics theorist (orbit, equilibrium temperature, JWST transmission spectroscopy), a skeptical auditor (centroid, odd-even, instrumental artifacts), and a chief referee who synthesises both with the ML output. They explain; they do not decide.
6. **Interactive visuals.** Zoomable two-panel Plotly light curve with residuals, and a WebGL 3D orbit viewer driven by the measured inclination and semi-major axis.
7. **Report generation.** AAS-format LaTeX (Overleaf-compatible) and a PDF research note.

---

## 💻 Installation and usage

### 1. Local environment and Gradio app

```bash
git clone https://github.com/Xratos0/AstrAI.git
cd AstrAI

python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

pip install -r requirements.txt

# Optional, for the Gemini panel in the Gradio app only:
# cp .env.example .env, set GEMINI_API_KEY, then: python test_connection.py
# The web UI, live mode and benchmark need no key.

python app.py                 # starts the Gradio UI
```

### 2. Docker and Docker Compose

```bash
cp .env.example .env          # Gemini key optional (explanation panel only)
docker compose up --build -d
# open http://localhost:7860
```

---

## Web interface

The web interface is a recorded demo of real analyses: the light curves, false-positive checks and fitted parameters for six targets, and the 200-target blind benchmark results, are read from the saved packages under `demo/`. No API key is needed to run it.

![Kepler-22 analysis](docs/images/web-analysis-kepler22.png)

![KOI-1811 analysis: suspected false positive, set by the centroid offset check](docs/images/web-analysis-koi1811.png)

![Benchmark results page](docs/images/web-benchmark.png)

### Run locally

```bash
# 1. Python dependencies (repository root). The demo needs only these two;
#    use `pip install -r requirements.txt` instead to run analyses as well.
pip install fastapi uvicorn

# 2. Web dependencies
cd web && npm install

# 3. Start the Python service (8765) and the interface (3000) together
npm run dev
```

`npm run dev` starts the API with the `python` command. On macOS and Linux, where `python` may be missing or point to Python 2, activate a virtual environment first (`python3 -m venv .venv && source .venv/bin/activate`) or make `python` point to Python 3.

Then open http://localhost:3000. A new analysis can also be started from the interface: type a target name in the target picker and choose the live analysis item. No API key is needed, but internet access to the NASA MAST archive is. Results are stored under `live/` (not tracked by git), and a run takes a few minutes depending on the machine and the target. The Gradio app (`python app.py`) remains available.

---

## ⚙️ Environment variables (`.env`)

| Variable | Description |
| :--- | :--- |
| `GEMINI_API_KEY` | Only for the Gradio app's Gemini explanation panel. The web UI, live mode and benchmark do not need it. |
| `GEMINI_MODELS` | Optional comma-separated model order. If empty, `astro_agent.DEFAULT_MODELS` is used. Models that return 404 are skipped for the rest of the session. |
| `ASTRAI_MAX_SEGMENTS` | Maximum number of Kepler quarters / TESS sectors to download (default: 20). |
| `ASTRAI_AFFILIATION` | Affiliation printed on PDF/LaTeX reports. If empty, none is printed. |
| `GRADIO_SHARE` | `true` opens a public tunnel link (default: `false`). |

---

## 🧭 Decision logic

`vetting.py` assigns the final status. Status strings are in Turkish in the code and output; English glosses are given here.

| Status | Condition |
| :--- | :--- |
| `SİNYAL YOK` (no signal) | BLS depth SNR < 7.1, or too few transits (at least 2 for short periods, at least 3 above 20 days) |
| `SAHTE POZİTİF` (false positive) | Odd-even depth difference (>= 3 sigma), or a secondary eclipse at phase 0.5 (>= 3 sigma and >= 10% of the primary) |
| `SAHTE POZİTİF ŞÜPHESİ` (suspected false positive) | Difference-image offset (> 1.5" and z > 5), radius > 25 R⊕, Kepler orbital-year band (330–400 d), or fitted a/R\* < 1.5 |
| `ADAY` (candidate) | A test could not be run, SNR < 10, or ML planet probability < 50% |
| `KUVVETLİ ADAY` (strong candidate) | All tests clean, SNR >= 10, ML favors a planet |
| `BİLİNEN GEZEGEN` (known planet) | Period matches a planet in the NASA archive within 0.5% |

No signal is ever declared a "confirmed planet" on its own; confirmation needs independent observations.

---

## 📊 Benchmark results (blind test)

To measure how accurate the system is, I built a benchmark of 200 Kepler targets (`benchmark/`): 120 confirmed planets and 80 false positives, covering four false-positive types from the KOI catalog flags (`ss` stellar eclipse, `co` centroid offset, `nt` not transit-like, `ec` ephemeris match). The set is split in two: **dev** (100 targets) is used only for development and threshold selection; **test** (100 targets) is used at the end.

The analysis is blind: no catalog period or known-planet lookup is used, stellar parameters come from TIC (not from the confirmed-planet table, which would leak the answer), and all benchmark stars are excluded from ML training. Light curves are downloaded, measured, and deleted; persistent disk use stays under 100 MB.

| Metric | Dev round 0 (baseline) | Dev round 3 (last before test) | Test, first look (before A2) | **Test, second look (code 1b5b4d5)** | **Test2 (clean, single look, code 299c4b2)** |
|---|---|---|---|---|---|
| Confirmed-planet detection | 88.3% | 88.3% | 93.3% [86–98] | **93.3%** [86–99] | 98.3% [96–100] |
| Period accuracy (among detected confirmed) | 94.3% | 94.3% | 92.9% [85–98] | **92.9%** [86–98] | 95.8% [92–99] |
| False-positive catch rate | 40.0% | 55.0% | 75.0% [61–87] | **72.5%** [58–86] | 70.0% [59–80] |
| Planets wrongly labelled `SAHTE POZİTİF` | 8.3% | 1.7% | 6.7% [2–13] | **5.0%** [0–11] | 3.3% [1–7] |
| Planets labelled `SAHTE POZİTİF ŞÜPHESİ` | 0.0% | 0.0% | 1.7% [0–5] | **1.7%** [0–5] | 2.5% [0–6] |
| Median error: depth / duration / radius | −0.4% / +1.2% / +3.8% | −0.3% / +1.4% / +3.8% | −0.4% / +0.9% / +3.0% | **−0.6% / +0.8% / +1.9%** | −0.3% / +0.9% / +4.3% |

The Test2 column is 200 new KOIs absent from the benchmark set behind the other columns (120 confirmed, 80 false positives; seed 20261212; `benchmark/targets_test2.csv`), measured in a single look. Code and thresholds did not change after the run started. Raw results: `benchmark/rapor/data/test2.jsonl`; numbers and confidence intervals: `benchmark/rapor_test2/metrics.txt`; report: [`benchmark/rapor_test2/rapor.md`](benchmark/rapor_test2/rapor.md).

The false-positive type mix differs from the original set (test2: ss 39 / co 28 / nt 29 / ec 17; `targets.csv`: 41 / 39 / 20 / 10), so the overall FP-catch figures of the two columns are not like-for-like.

- **Model note.** Before test2, the ML model was retrained excluding all 400 benchmark stars (`targets.csv` and `targets_test2.csv`); physical-model AUC on the held-out KOI test set is 0.965 (was 0.968). The earlier columns were produced with the previous model and were not re-scored with the new one; the old JSONL files were kept.
- **Stopping rule (test2).** The rule (period >= 90%, FP catch >= 70%, planets wrongly flagged FP <= 10%) was **met**: period accuracy 95.8%, FP catch 70.0% (56/80; exactly at the threshold, 95% interval 59–80%), planets wrongly labelled `SAHTE POZİTİF` 3.3% (4/120). The run finished in three invocations of the same command because of a NASA MAST outage and a hung download; errored rows were retried, and code, thresholds and model did not change.

Brackets are 95% bootstrap confidence intervals. The stopping rule fixed in advance (period >= 90%, FP catch >= 70%, planets wrongly flagged FP <= 10%) was met on the test half at both looks; on dev, FP catch stayed at 55–60%. With only 40 false positives per half, the FP catch rate could plausibly be anywhere from 58% to 86%, so much of the dev/test gap is sampling noise.

**The test half was used twice.** The first look was a single run after thresholds were chosen on dev (code 313fdca). After a final review and the A2 change (a per-transit error floor in the odd-even test, developed on dev only), the test half was re-run with the current code (1b5b4d5). The second look is therefore not a fully independent measurement. Both result files are in `benchmark/rapor/data/`.

What changed during development (details in [`benchmark/dev_log.md`](benchmark/dev_log.md), story in [`docs/benchmark-writeup.md`](docs/benchmark-writeup.md)):

- **Difference-image centroid test** (Kepler DV method). The light-curve centroid columns were not discriminating in crowded fields and never fired.
- **Suspect rules validated on the KOI catalog**, independently of the benchmark: Kepler orbital-year band, a/R\* < 1.5, radius > 25 R⊕ (>= 98% of signals in each region are false positives; at most 0.4% of confirmed planets lost). For a/R\* the catalog's `koi_dor` column was used: 454 of 455 KOIs with `koi_dor < 1.5` are false positives, 1 is confirmed. `koi_dor` is NASA's own fit, not this project's MCMC estimate, so it validates the threshold, not the estimator.
- **Parallel runner and download fixes:** a round dropped from about 3 hours to about 45 minutes.
- **Physical transit-duration limit (Kepler-22 b):** when stellar parameters are known, single dips longer than 1.5 × the central transit duration at the longest searched period are masked before the search. On dev (round 4, measured on dev only) confirmed-planet detection rose from 88.3% to 95.0%; Kepler-22 b, K02482.01, K04015.01 and K07016.01 are now found, and Kepler-22 passes the live test as a known planet. The test split was not rerun for this change.
- **Planets at the detection limit (round 5, dev only):** the single-event veto now runs up to 10 rounds instead of 4, and if nothing is found the short-period band is searched again over the full baseline (the first pass uses 400 days for speed). Confirmed-planet detection on dev went from 95.0% to 100% (60/60; K02525.01, K04506.01 and K05581.01 at the catalog period). Side effect: 5 false positives that previously produced no signal are now detected and labelled candidates (FP no-signal rate 15% → 2.5%; FP catch unchanged at 55%).

**Known weaknesses.** All confirmed planets are now found on dev, but the last two fixes were developed by looking at dev's seven misses and were not measured on the test split (overfitting risk); false positives that are newly visible are labelled candidates. A few high-SNR planets trigger false alarms in the odd-even or secondary tests. 12.5% of false positives on the test half are never detected at all (3.75% on test2). The physical ML model reaches AUC 0.85 on the benchmark (versus 0.97 on the held-out KOI test split), because it is fed this pipeline's own, noisier measurements. The older model that includes SNR scored better on the blind sets (test AUC 0.90 vs 0.85; dev 0.863 vs 0.836), but SNR is an output of the Kepler pipeline rather than an independent physical feature, so the production model leaves it out. `catalog_engine._apply_tic` can leave unmatched fields at solar values while carrying a TIC label on a partial TIC hit (known, not fixed). With `--workers N`, peak temporary disk use during downloads is about N × 60–80 MB.

The 0.97, 0.85 and 0.90 figures in this section (and dev 0.863 / 0.836) were produced with the previous model, before the benchmark stars were excluded from training; those figures were not re-measured with the retrained model. The retrained model's AUC on test2 (n=195, detected targets only): physical 0.878, SNR-including 0.899. Physical AUC on the held-out KOI test set is 0.965.
Full report, plots, and named failures: [`benchmark/rapor/rapor.md`](benchmark/rapor/rapor.md). Raw results for reproducibility are in `benchmark/rapor/data/`: `test_v2.jsonl` (test, second look; the main result), `test.jsonl` (test, first look), `test2.jsonl` (test2, clean single look), `dev_r3.jsonl` and `dev_r2.jsonl`.

```bash
python -m benchmark.runner --split dev --out benchmark/results/dev.jsonl --workers 4
python -m benchmark.metrics --results benchmark/results/dev.jsonl
python -m benchmark.report  --results benchmark/results/dev.jsonl --out benchmark/rapor
# test2: the default targets file has no test2 rows, so --targets is required
python -m benchmark.metrics --results benchmark/rapor/data/test2.jsonl --targets benchmark/targets_test2.csv
python -m benchmark.report --results benchmark/rapor/data/test2.jsonl --targets benchmark/targets_test2.csv --out benchmark/rapor_test2
```

---

## 🤖 Why XGBoost? (a measured comparison)

XGBoost was not assumed; it was compared (`python -m benchmark.model_compare`). Same 9 physical features (no SNR), 7,352 KOI-catalog signals with definite labels, 5-fold cross-validation grouped by star (signals of the same star never appear in both train and test). Extra check: 235 KOIs from the benchmark set were fully excluded from training and tested separately, using catalog features.

| Model | CV ROC-AUC | Average precision | Benchmark KOIs AUC (n=235) | Time |
|---|---|---|---|---|
| **XGBoost (used)** | **0.965 ± 0.007** | 0.929 | 0.898 | 4 s |
| HistGradientBoosting (LightGBM-style) | 0.964 ± 0.006 | 0.927 | 0.900 | 14 s |
| Neural network (MLP, log features) | 0.963 ± 0.006 | 0.925 | 0.925 | 8 s |
| Random Forest | 0.961 ± 0.007 | 0.924 | 0.886 | 12 s |
| Logistic regression (log features) | 0.783 ± 0.008 | 0.569 | 0.788 | 2 s |

This table was run before the test2 retrain (only the original 200 benchmark stars excluded) and was not re-run.

- The tree ensembles and the neural network are statistically tied (differences are within fold-to-fold scatter). XGBoost was kept because it scored highest on cross-validation and was the fastest of the four near-tied models. The MLP's edge on the 235-KOI check is a single small set and close to its error margin.
- Logistic regression falling far behind shows the problem is non-linear.
- The real limit is the input, not the model: with catalog features the same stars give AUC about 0.90, but 0.85 when fed this pipeline's own measurements. Larger gains should come from better measurements (especially stellar radius) or from models that read the light curve itself (the AstroNet / ExoMiner family), not from swapping classifiers. In any case, the ML score does not make the final call; rule-based `vetting.py` does.

---

## 🔭 Microlensing (Roman, experimental)

A triage tool that assigns Roman-like microlensing light curves to one of six statuses (OLAY YOK, DEĞİŞEN YILDIZ, ARTEFAKT ŞÜPHESİ, TEK MERCEK, KISA OLAY ADAYI, ANOMALİ ADAYI). ANOMALİ ADAYI marks an event flagged for detailed modelling.

**What it does not do:** it does not confirm planets. Real Roman light curves are not yet public; results are on RGES-PIT simulations (`RGES-PIT/MachineLearning`, `RGES-PIT/FalsePositives`). The 2018 external test was not measured.

Benchmark (single-look test split n = 3085, dev n = 2997; 95% group bootstrap interval):

| Metric | Test | Dev (reference) |
|---|---|---|
| anomaly_recall (ObsGroup_0_chi2 > 160, single-source planetary events) | 0.425 [0.398, 0.453] | 0.461 [0.432, 0.489] |
| single_false_anomaly | 0.024 [0.015, 0.033] | 0.027 [0.017, 0.037] |
| variable_catch | 0.939 [0.925, 0.953] | 0.934 [0.917, 0.949] |
| early_anomaly_rate | 0.073 [0.057, 0.089] | 0.057 [0.046, 0.070] |

Stop rule (all three criteria together): `anomaly_recall` 0.425 < 0.80 (not met); `single_false_anomaly` 0.024 ≤ 0.05 (met); `variable_catch` 0.939 ≥ 0.90 (met).

Main limitations:

- `anomaly_recall` is far below the 0.80 target and was measured only on single-source planetary events with `ObsGroup_0_chi2 > 160`; binary-star separation was not measured.
- `variable_catch` partly separates the data source: the false-positive curves differ systematically from the RGES-PIT curves in brightness and error bars.
- `MIN_EVENT_POINTS = 5` was never tuned; on test 412 of 1045 single-lens events end as ARTEFAKT ŞÜPHESİ (dev: 460 of 1054).
- `early_anomaly_rate` cuts at the true t0 and uses a model trained on full curves.

Details: [`docs/microlens-benchmark.md`](docs/microlens-benchmark.md); round log: [`benchmark/microlens_dev_log.md`](benchmark/microlens_dev_log.md).

Reproduction (`<cache>` is a temporary directory; BLAS threads set to 1):

```bash
pip install -r requirements-microlens.txt
python -m astrai.microlens.bench.select --n-per-class 5000 --n-fp 5000 --cache-dir <cache> --out benchmark/microlens_targets_v2.csv
# heavy pass: one run per split (dev, train, test)
python -m astrai.microlens.bench.runner --targets benchmark/microlens_targets_v2.csv --split dev --out benchmark/microlens_results/microlens_v2.jsonl --workers 6 --n-per-class 5000 --n-fp 5000 --cache-dir <cache>
# cheap pass + model
python -m astrai.microlens.bench.evaluate --rows benchmark/microlens_results/microlens_v2.jsonl --split dev --model-out models/microlens_xgb.joblib
# single event
python -m astrai.microlens.cli --parquet <file.parquet> --event <event_id> [--json]
```


## 🔭 Atmospheric characterisation priority (experimental)

The `astrai/habitability/` module ranks known planets from the NASA Exoplanet Archive `pscomppars` table for JWST atmosphere follow-up. Each planet receives a tier (T0–T4) and flags.

**Method.** Catalogue uncertainties are propagated through 4000 Monte Carlo draws using split-normal distributions (default `seed = 0`; same input and seed give identical output). Stellar-flux zone (HZ) boundaries follow Kopparapu et al. 2014, the mass-radius composition split follows Zeng et al. 2016, and the transmission/emission spectroscopy metrics (TSM, ESM) follow Kempton et al. 2018. Missing inputs are never filled with placeholder values; the affected probability stays `ölçülmedi` (not measured).

**Values filled in by the archive.** `pscomppars` completes missing parameters itself. These are not treated as measurements and are handled like missing inputs:

- A calculated radius (`pl_rade_reflink` = "Calculated Value") or a limit radius (`pl_radelim ≠ 0`) is not used: `rade_calculated`, `rade_limit`.
- A limit mass (`pl_bmasselim = 1` or `−1`) and a mass from the mass-radius relation (`pl_bmassprov` = "M-R relationship") are not used for P(rocky) or TSM: `mass_upper_limit`, `mass_lower_limit`, `mass_from_mr`. Without a mass, TSM is not computed (`tsm_no_mass`).
- For non-transiting planets (`tran_flag ≠ 1`), TSM and ESM are not computed and `jwst_observable` is never set: `non_transiting`.
- If the mass is M·sin(i) (a lower bound): without a radius, P(rocky) comes from the mass threshold and is an upper estimate (`msini_only`); with a radius, the Zeng limit is also a lower bound, so P(rocky) is a lower estimate (`mass_msini`); TSM is an upper estimate.

**Inputs without uncertainties.** When an input that feeds the tier has no error bar (or only one side), the flag `no_uncertainty:<column>` is added (e.g. `no_uncertainty:pl_rade`). The flag is written only for inputs actually used for that planet: `pl_rade`, `pl_bmasse`, the columns of the flux path taken (`pl_insol`, or `pl_orbsmax` with `st_lum` / `st_rad` and `st_teff`), and `st_teff` for the HZ. Inputs used only for TSM/ESM (`st_rad`, `pl_orbsmax` for Teq) are not flagged; TSM and ESM are computed from medians anyway. A probability of 0.00 or 1.00 computed from point values is the output of a step function, not a certainty.

| Tier | Meaning |
| :--- | :--- |
| `T0` | Excluded: ruled out with high confidence by radius or flux |
| `T1` | Insufficient data or uncertain |
| `T2` | Optimistic-HZ candidate, composition uncertain |
| `T3` | Conservative-HZ probability ≥ 0.5 and rocky probability ≥ 0.7 |
| `T4` | A JWST atmosphere result with a verified source exists |

**What it does not do.** Tiers indicate observation priority only. They say nothing about surface conditions, whether an atmosphere exists, or any biological outcome. For planets with only an M·sin(i) mass and no measured radius, the rocky probability is an upper estimate.

**Reproduce.**

```bash
python -m astrai.habitability.run            # uses the cached catalogue
python -m astrai.habitability.run --refresh  # re-fetches the catalogue from the archive
```

Outputs go to `data/habitability/`: `tiers.parquet` and `tiers_summary.md`. `--out` changes only the output folder; the catalogue cache is set with `--cache` (default `data/habitability/pscomppars.csv`). A cache written before the new columns were added is refused; the error message says to re-fetch with `--refresh`.

**JWST file.** `data/jwst_atmosphere_results.yaml` is curated by hand. Two seed citations (TRAPPIST-1 b and c) are currently unverified (`verified: false`); those records are listed separately and do not set a tier. `verified: true` means the arXiv abstract page matched the record's ID and planet; the numeric constraints were not checked against the full texts. `checked` is the date the citation was checked.

---

## 🧪 Tests

```bash
python -m pytest                      # offline unit + synthetic-data tests
python -m pytest -m live              # real NASA/MAST data (needs network, slow)
```

---

## 📁 Directory layout

```
AstrAI/
├── app.py                  # Gradio UI and orchestration
├── astro_agent.py          # Optional Gemini explanation panel (Gradio only)
├── catalog_engine.py       # NASA Exoplanet Archive and TIC (MAST) stellar parameters
├── astrai/                 # Core package
│   ├── core/               # Structured Check/Status records, legacy status-text parser, benchmark tools
│   └── transit/            # search (BLS), checks (odd-even, secondary, centroid), fit (MCMC), vetting (status)
├── transit_analyzer.py     # Download, analysis flow, plots; computations re-exported from astrai/transit
├── ml_validator.py         # XGBoost planet probability and SHAP analysis
├── vetting.py              # Rule-based final status (shell; logic in astrai/transit/vetting.py)
├── tests/                  # pytest suite (synthetic + live)
├── benchmark/              # blind benchmark: targets, runner, metrics, report, results
├── docs/                   # benchmark write-up, design specs and plans
├── visualizer.py           # Plotly light curves and 3D WebGL orbit viewer
├── train_classifier.py     # Model training and validation script (7,352 dispositioned KOIs)
├── paper_generator.py      # AAS LaTeX and ReportLab PDF generator
├── survey_engine.py        # Multi-target autonomous blind survey
├── test_connection.py      # API and model health check
├── requirements.txt        # Python dependencies
├── Dockerfile              # Container definition
├── docker-compose.yml      # Container service orchestration
├── api/ · web/ · demo/     # FastAPI service, Next.js interface, recorded demo packages
└── observations/           # Gradio output (not tracked)
```

---

## 📜 License

Released under the [MIT License](LICENSE). Free for scientific and educational use.
