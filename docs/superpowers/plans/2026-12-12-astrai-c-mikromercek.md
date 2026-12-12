# AstrAI C — Roman Mikromercek Ön Eleme Motoru — Uygulama Planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** RGES-PIT simüle Roman mikromercek ışık eğrilerinde (ileride gerçek GBTDS ürünlerinde) olayları tek mercek / gezegensel anomali / ikili yıldız / değişen yıldız-artefakt olarak ön eleyen, kalibre olasılıklar ve kural tabanlı statü üreten, kör benchmark'la ölçülen bir hat kurmak.

**Architecture:** `astrai/microlens/` paketi. Akış: veri adaptörü → iç şema (`MLLightCurve`) → PSPL fiti (MulensModel) → öznitelikler → XGBoost çok sınıflı + izotonik kalibrasyon → `core.Check` tabanlı statü. Benchmark, B planındaki `astrai.core.bench`'i kullanır.

**Tech Stack:** Python 3.14, MulensModel, pyarrow, huggingface_hub, xgboost, scikit-learn, scipy, numpy, pandas, pytest. Torch **yok** (transformer bu planda değil).

**Spec:** `docs/superpowers/specs/2026-12-12-astrai-roman-genisleme-design.md` (§5)

## Global Constraints

- Bağımlılık: B planı tamamlanmış olmalı (`astrai.core.verdict`, `astrai.core.bench`).
- Dal: `feat/mikromercek`. **Asla push yapılmaz.**
- Yeni bağımlılıklar yalnızca `requirements-microlens.txt`'e eklenir: `MulensModel`, `pyarrow`, `huggingface_hub`. Kurulumdan sonra kurulu sürümler `==` ile sabitlenir. Ana `requirements.txt` değişmez.
- Hugging Face verisi **sabit revizyon hash'iyle** okunur (C3'te belirlenir, `astrai/microlens/data/rgespit.py` içinde `REVISION` sabiti).
- Kalıcı disk: `data/microlens/` ≤ 5 GB. Tam veri seti asla indirilmez. Varsayılan alt küme 20.000 olay.
- Zaman birimi her yerde gün (HJD − 2450000). Parlaklık birimi kadir (mag). Akı dönüşümü yalnızca fit içinde yapılır.
- Gerçek t0 (etiket) **asla modele ya da fite girdi olarak verilmez**. Yalnızca değerlendirmede kesit zamanı seçmek için kullanılır.
- Eşik ayarı yalnızca dev'de yapılır. Test yarısı ve 2018 dış testi en sonda birer kez çalışır.
- Durma kuralı (değişmez): dev'de `anomaly_recall ≥ 0.80`, `single_false_anomaly ≤ 0.05`, `variable_catch ≥ 0.90`, ya da 5 iyileştirme turu.
- Çıktılarda "gezegen bulundu", "onaylı" ya da "confirmed" geçmez. Statüler yalnızca spec §5'teki altı statü.
- Ağ isteyen testler `@pytest.mark.live`. Her task sonunda `python -m pytest -q` (çevrimdışı) yeşil.

## Review Focus

1. **Olay sezon boşluğuna denk geliyor** (zirve gözlenmemiş, yalnızca kanatlar var) → fit `converged` olabilir ama `peak_coverage < 0.3` ise statü en fazla `TEK MERCEK` olur ve `ARTEFAKT ŞÜPHESİ`/kapsama gerekçesi yazılır, anomali denmez. (Task C8 testi)
2. **Hiç olay içermeyen düz eğri** → `OLAY YOK`, fit hata fırlatmaz, öznitelikler NaN üretmez (NaN yerine tanımlı "olay yok" değerleri, `delta_chi2` küçük). (Task C5 ve C6 testleri)
3. **Tek bir aykırı nokta (kozmik ışın)** → `max_resid_run` 1 olur, anomali tetiklenmez. (Task C6 testi)
4. **Çok kısa olay (tE < 1 gün, FFP benzeri) ve seyrek örnekleme** → fit, t0 tahmini için zirve noktasını kullanır. tE alt sınırı 0,05 gün; sonuç `KISA OLAY ADAYI`. (Task C5 ve C8 testleri)
5. **Etiket şemasında bilinmeyen sınıf adı** (veri sürümü değişti) → adaptör `ValueError("Bilinmeyen etiket: ...")` fırlatır, sessizce bir sınıfa atamaz. (Task C3 testi)

---

### Task C1: Paket iskeleti ve iç şema

**Files:**
- Create: `requirements-microlens.txt`, `astrai/microlens/__init__.py`, `astrai/microlens/schema.py`
- Test: `tests/microlens/__init__.py`, `tests/microlens/test_schema.py`

**Interfaces:**
- Produces (`astrai/microlens/schema.py`):
  - `class MLClass(str, Enum)`: `SINGLE_LENS="single_lens"`, `PLANETARY_ANOMALY="planetary_anomaly"`, `BINARY_STAR="binary_star"`, `VARIABLE_OR_ARTIFACT="variable_or_artifact"`.
  - `PLANET_Q_MAX = 0.03` (ikili mercekte q < 0,03 → `PLANETARY_ANOMALY`).
  - `@dataclass class MLLightCurve`: `event_id: str; t: np.ndarray; mag: np.ndarray; mag_err: np.ndarray; band: np.ndarray; meta: dict = field(default_factory=dict)`. `__post_init__`: diziler eşit uzunlukta, `t` artan sırada (değilse sıralar), sonlu olmayan satırları atar.
  - `@dataclass class MLLabel`: `event_id: str; cls: MLClass; t0: float | None; u0: float | None; tE: float | None; q: float | None; s: float | None; rho: float | None; source: str`.
  - `def class_from_lens(n_lenses: int, q: float | None, is_variable: bool) -> MLClass`.

- [ ] **Step 1:** `requirements-microlens.txt` oluştur ve kur: `pip install -r requirements-microlens.txt`. Sürümleri `pip freeze | grep -i -E "mulensmodel|pyarrow|huggingface"` ile `==` olarak sabitle.
- [ ] **Step 2: Failing tests:** `test_lightcurve_sorts_and_drops_nonfinite` (karışık sıralı t ve bir NaN mag → sıralı, 1 eksik), `test_class_from_lens` (1 mercek → SINGLE; 2 mercek q=0.001 → PLANETARY; q=0.3 → BINARY; is_variable → VARIABLE_OR_ARTIFACT).
- [ ] **Step 3:** → FAIL. **Step 4:** Uygula. **Step 5:** → PASS, paket yeşil.
- [ ] **Step 6:** `git commit -m "feat(microlens): paket iskeleti ve iç şema"`

### Task C2: Sentetik olay üreteci

**Files:**
- Create: `tests/microlens/synth_ml.py`
- Test: `tests/microlens/test_synth_ml.py`

**Interfaces:**
- Produces:
  - `paczynski(u: np.ndarray) -> np.ndarray`: A(u) = (u² + 2) / (u·√(u² + 4)).
  - `make_pspl(t0=36.0, u0=0.1, tE=20.0, mag_base=20.0, fs=1.0, season_days=72.0, cadence_min=12.1, noise_mag=0.01, seed=0, event_id="syn") -> MLLightCurve`: Akı = fs·A + (1 − fs), mag = mag_base − 2,5·log10(akı) + gürültü.
  - `make_planetary(t0=36.0, u0=0.1, tE=20.0, q=1e-3, s=1.0, alpha=1.0, rho=1e-3, **kw) -> MLLightCurve`: MulensModel ikili mercek, VBBL yöntemi.
  - `make_binary_star(..., q=0.3, s=1.0)`: aynı fonksiyonla.
  - `make_variable(period=5.0, amp_mag=0.3, **kw)`: sinüs.
  - `make_flat(**kw)`: yalnızca gürültü.
  - `add_outlier(lc, idx, delta_mag=-1.0) -> MLLightCurve`.
  - `with_gap(lc, start, end) -> MLLightCurve`: aralıktaki noktaları siler.

- [ ] **Step 1: Failing tests:**
  - `test_paczynski_value`: `paczynski(np.array([0.1]))[0] == pytest.approx(10.0375, rel=1e-4)`.
  - `test_pspl_peak_mag`: `noise_mag=0`, t0'a en yakın noktada `mag ≈ 20 − 2.5*log10(10.0375)` (abs 1e-3).
  - `test_planetary_differs_from_pspl`: Aynı t0/u0/tE ile `max|mag_planet − mag_pspl| > 0.05`.
  - `test_cadence_and_length`: `len(make_pspl().t) == int(72*1440/12.1)` (±1).
- [ ] **Step 2–5:** FAIL → uygula → PASS → `git commit -m "test(microlens): sentetik olay üreteci"`

### Task C3: RGES-PIT adaptörü ve şema belgesi

**Files:**
- Create: `astrai/microlens/data/__init__.py`, `astrai/microlens/data/rgespit.py`, `docs/microlens-data-schema.md`
- Test: `tests/microlens/test_rgespit.py`

**Interfaces:**
- Produces (`rgespit.py`):
  - `REPO_ML = "RGES-PIT/MachineLearning"`, `REPO_FP = "RGES-PIT/FalsePositives"`, `REVISION: str` (Step 1'de bulunan commit hash'i).
  - `inspect_schema(repo_id: str, revision: str) -> dict[str, list[str]]`: Dosya listesi ve her Parquet tablosunun kolonları (yalnızca metadata, `pyarrow.parquet.read_schema` + `huggingface_hub` dosya listesi; veri indirilmez).
  - `COLUMN_MAP: dict` ve `LABEL_MAP: dict[str, MLClass]`: Step 1 sonucuna göre doldurulur.
  - `to_internal(obs: pd.DataFrame, meta: pd.DataFrame) -> tuple[list[MLLightCurve], list[MLLabel]]`: `COLUMN_MAP`/`LABEL_MAP` ile çevirir. Haritada olmayan etiket → `ValueError(f"Bilinmeyen etiket: {x!r}")`.
  - `load_subset(n_per_class: int = 5000, seed: int = 0, cache_dir: Path = Path("data/microlens/cache"), repo_id: str = REPO_ML, revision: str = REVISION) -> tuple[list[MLLightCurve], list[MLLabel]]`: Önce metadata tablosundan sınıf başına `n_per_class` olay seçer (seed'li). Sonra gözlem tablosunu yalnızca seçilen olaylar için **row-group / filtre ile** okur. İç şemayı `cache_dir/subset_<revision[:8]>_<n>_<seed>.parquet` olarak saklar. İkinci çağrı önbellekten okur.
  - `load_false_positives(n: int, seed: int, ...)`: `REPO_FP` için aynısı, hepsi `VARIABLE_OR_ARTIFACT`.

- [ ] **Step 1 (ağ, keşif):** `python -c "from astrai.microlens.data.rgespit import inspect_schema; ..."` ile iki deponun dosya ve kolon listesini çıkar. En son commit hash'ini `REVISION` yap. Tam etiket değer kümesini metadata tablosundan oku. Bulduklarını `docs/microlens-data-schema.md`'ye yaz: tablolar, kolonlar, birimler (zaman HJD mi, BJD mi, ofset ne; parlaklık mag mı, akı mı; filtre adları), etiket değerleri → `MLClass` eşlemesi ve gerekçesi. **Spec'te ya da bu planda varsayılmış kolon adı yoktur, adlar buradan gelir.** Zaman/parlaklık birimi iç şemadan farklıysa dönüşümü `to_internal`'a yaz.
- [ ] **Step 2: Failing tests** (`tests/microlens/test_rgespit.py`, çevrimdışı): Test içinde, belgedeki **gerçek kolon adlarıyla** 3 olaylık küçük `obs` ve `meta` DataFrame'leri kur.
  - `test_to_internal_roundtrip` (3 eğri, sınıflar doğru, t artan).
  - `test_unknown_label_raises`.
  - `@pytest.mark.live test_load_subset_small` (`n_per_class=5`, 4 sınıf × 5, ikinci çağrı ağ kullanmadan döner; `huggingface_hub` indirmesini sayan bir sahte ile ya da süreyle doğrula).
- [ ] **Step 3–4:** FAIL → uygula → PASS (çevrimdışı).
- [ ] **Step 5 (ağ):** `load_subset(n_per_class=5000)` ve `load_false_positives(n=5000)` çalıştır. Disk kullanımı `du -sh data/microlens` ile < 5 GB olmalı.
- [ ] **Step 6:** `.gitignore`'a `data/microlens/`. `git commit -m "feat(microlens): RGES-PIT adaptörü ve veri şeması belgesi"`

### Task C4: Kadans, boşluk ve kısmi eğri araçları

**Files:**
- Create: `astrai/microlens/cadence.py`
- Test: `tests/microlens/test_cadence.py`

**Interfaces:**
- Produces:
  - `truncate(lc: MLLightCurve, t_now: float) -> MLLightCurve`: `t ≤ t_now` noktaları.
  - `season_windows(t: np.ndarray, gap_days: float = 5.0) -> list[tuple[float, float]]`: `gap_days`'ten büyük boşluklarla ayrılmış aralıklar.
  - `peak_coverage(lc: MLLightCurve, t0: float, tE: float) -> float`: [t0 − tE, t0 + tE] aralığında gözlenen sürenin kesri. 1 saati aşan boşluklar "gözlenmemiş" sayılır.
  - `near_season_edge(t0: float, windows: list[tuple[float, float]], margin_days: float = 0.5) -> bool`.

- [ ] **Step 1: Failing tests:** `test_truncate`, `test_season_windows_two_seasons` (iki 72 günlük blok + 100 gün boşluk → 2 pencere), `test_peak_coverage_gap` (`with_gap(make_pspl(), 30, 42)`, t0=36, tE=6 → `0.0 ≤ cov ≤ 0.05`; boşluksuz → `> 0.95`), `test_near_edge`.
- [ ] **Step 2–5:** FAIL → uygula → PASS → `git commit -m "feat(microlens): kadans ve kısmi eğri araçları"`

### Task C5: PSPL fiti

**Files:**
- Create: `astrai/microlens/fit.py`
- Test: `tests/microlens/test_fit.py`

**Interfaces:**
- Consumes: `MLLightCurve`, MulensModel.
- Produces:
  - `@dataclass class PSPLFit`: `t0: float; u0: float; tE: float; fs: float; fb: float; chi2: float; chi2_flat: float; dof: int; converged: bool`. `delta_chi2` özelliği: `chi2_flat − chi2`.
  - `fit_pspl(lc: MLLightCurve, band: str | None = None) -> PSPLFit`: Varsayılan bant, en çok noktası olan bant. Başlangıç değerleri: t0 = en parlak 5 noktanın medyan zamanı, u0 = 0,3, tE = 10. Sınırlar: u0 ∈ [1e-4, 3], tE ∈ [0,05, 500] gün. MulensModel `Event` ile fs/fb doğrusal çözülür, `scipy.optimize.minimize` (Nelder-Mead) ile optimize edilir, ardından ±tE ızgarasında 3 farklı t0 başlangıcı denenir ve en düşük χ² seçilir. `chi2_flat`: sabit parlaklık modeli (ağırlıklı ortalama) χ²'si. Hata fırlatmaz; optimizasyon başarısızsa `converged=False`.

- [ ] **Step 1: Failing tests:**
  - `test_recovers_pspl`: `make_pspl(u0=0.1, tE=20, noise_mag=0.01)` → `|t0−36| < 0.05`, `|u0−0.1| < 0.01`, `|tE/20−1| < 0.05`, `delta_chi2 > 1000`.
  - `test_flat_curve_small_delta`: `make_flat()` → `delta_chi2 < 50`, istisna yok.
  - `test_short_event`: `make_pspl(tE=0.5, u0=0.05)` → `tE < 1.0` ve `converged`.
  - `test_never_uses_label`: `fit_pspl` imzasında t0/u0/tE parametresi yok (`inspect.signature` ile).
- [ ] **Step 2–4:** FAIL → uygula → PASS.
- [ ] **Step 5:** `git commit -m "feat(microlens): PSPL fiti"`

### Task C6: Öznitelikler

**Files:**
- Create: `astrai/microlens/features.py`
- Test: `tests/microlens/test_features.py`

**Interfaces:**
- Consumes: `PSPLFit`, `cadence.peak_coverage`, `cadence.season_windows`.
- Produces:
  - `FEATURE_NAMES: list[str]` = `["delta_chi2_per_dof", "log_tE", "u0", "blend_frac", "peak_snr", "asymmetry", "max_resid_run", "max_window_chi2", "peak_coverage", "near_edge", "eta_von_neumann", "skew_mag", "n_points"]`.
  - `extract(lc: MLLightCurve, fit: PSPLFit) -> dict[str, float]`: Tanımlar:
    - `delta_chi2_per_dof` = Δχ²/dof
    - `blend_frac` = fb/(fs+fb)
    - `peak_snr` = (taban mag − en parlak 3 nokta ortalaması)/medyan hata
    - `asymmetry` = t0 öncesi ve sonrası [t0 ± tE] residual χ² oranının log10'u
    - `max_resid_run` = |residual|/hata > 3 olan, aynı işaretli ardışık en uzun nokta dizisi
    - `max_window_chi2` = 1 günlük kayan pencerede residual χ²/beklenen değerin en büyüğü
    - `eta_von_neumann` = ardışık farkların karesel ortalaması / varyans
    - `near_edge` = 0/1
    
    Olay yoksa (`delta_chi2_per_dof < 0.01`) fit tabanlı alanlar 0 olur, NaN olmaz. Tüm değerler sonlu.

- [ ] **Step 1: Failing tests:**
  - `test_all_finite_and_named` (dört sentetik tür için `set(extract(...)) == set(FEATURE_NAMES)` ve hepsi sonlu).
  - `test_planetary_has_resid_run` (`make_planetary` → `max_resid_run ≥ 5`; `make_pspl` → `≤ 2`).
  - `test_single_outlier_not_run` (`add_outlier(make_pspl(), 1000)` → `max_resid_run ≤ 2`).
  - `test_flat_no_nan`.
- [ ] **Step 2–5:** FAIL → uygula → PASS → `git commit -m "feat(microlens): öznitelikler"`

### Task C7: Sınıflandırıcı ve kalibrasyon

**Files:**
- Create: `astrai/microlens/classify.py`, `models/.gitkeep`
- Test: `tests/microlens/test_classify.py`

**Interfaces:**
- Consumes: `FEATURE_NAMES`, `MLClass`.
- Produces:
  - `@dataclass class MLModel`: `booster: xgb.XGBClassifier; calibrators: dict[MLClass, IsotonicRegression]; classes: list[MLClass]; feature_names: list[str]`.
  - `train(X: pd.DataFrame, y: list[MLClass], seed: int = 0, calib_frac: float = 0.2) -> MLModel`: Eğitimin %20'sini (tabakalı, seed'li) kalibrasyona ayırır. XGBoost `objective="multi:softprob"`, `n_estimators=400`, `max_depth=5`, `learning_rate=0.05`, `subsample=0.8`, `colsample_bytree=0.8`. Sınıf başına izotonik regresyon, sonra satır normalizasyonu.
  - `predict_proba(model: MLModel, X: pd.DataFrame) -> pd.DataFrame`: Kolonlar `MLClass` değerleri, satır toplamı 1.
  - `expected_calibration_error(p: np.ndarray, y: np.ndarray, n_bins: int = 10) -> float`.
  - `save(model, path: Path)` / `load(path) -> MLModel` (joblib). Varsayılan yol `models/microlens_xgb.joblib`, yanında `models/microlens_meta.json` (eğitim tarihi, veri revizyonu, n, metrikler).

- [ ] **Step 1: Failing tests:** Sentetik 4 × 100 olay (C2 + C5 + C6 ile üretilir; bir kez üretilip `tmp_path_factory` modül fixture'ında tutulur).
  - `test_macro_auc` (5 katlı değil, tek tabakalı bölme: `roc_auc_score(..., multi_class="ovr", average="macro") > 0.9`).
  - `test_probs_sum_to_one`.
  - `test_calibration_not_worse` (kalibre ECE ≤ ham ECE + 0.02).
  - `test_save_load_roundtrip` (aynı tahminler).
- [ ] **Step 2–5:** FAIL → uygula → PASS → `git commit -m "feat(microlens): XGBoost + izotonik kalibrasyon"`

### Task C8: Mikromercek statü kuralları

**Files:**
- Create: `astrai/microlens/vetting.py`
- Test: `tests/microlens/test_vetting.py`

**Interfaces:**
- Consumes: `astrai.core.verdict.Check, CheckResult, Effect`; `PSPLFit`; öznitelik sözlüğü; `predict_proba` satırı.
- Produces:
  - `class MLStatus(Enum)` (`code`, `tr`):
    - `NO_EVENT=("no_event","OLAY YOK")`
    - `VARIABLE=("variable","DEĞİŞEN YILDIZ")`
    - `ARTIFACT_SUSPECT=("artifact_suspect","ARTEFAKT ŞÜPHESİ")`
    - `SINGLE_LENS=("single_lens","TEK MERCEK")`
    - `SHORT_EVENT=("short_event","KISA OLAY ADAYI")`
    - `ANOMALY=("anomaly","ANOMALİ ADAYI")`
  - Başlangıç eşikleri (yalnızca dev'de ayarlanır, her değişiklik `benchmark/microlens_dev_log.md`'ye yazılır): `EVENT_DCHI2_PER_DOF = 0.05`, `VARIABLE_PROB = 0.5`, `ANOMALY_PROB = 0.5`, `ANOMALY_MIN_RUN = 3`, `SHORT_TE_DAYS = 2.0`, `MIN_PEAK_COVERAGE = 0.3`, `MIN_EVENT_POINTS = 5`.
  - `microlens_checks(fit: PSPLFit, feats: dict, probs: dict[MLClass, float]) -> list[Check]`. Kodlar: `event`, `variable`, `coverage`, `edge`, `anomaly`, `short`.
  - `decide_microlens(fit, feats, probs) -> dict`: `{"status": MLStatus, "status_tr": str, "status_code": str, "reasons": list[str], "checks": [c.to_dict()...], "probs": {cls.value: p}}`. Öncelik:
    1. olay yok → `NO_EVENT`
    2. `p(VARIABLE) ≥ VARIABLE_PROB` → `VARIABLE`
    3. kapsama < `MIN_PEAK_COVERAGE` ya da sezon kenarı ya da olay içi nokta < `MIN_EVENT_POINTS` → `ARTIFACT_SUSPECT` (anomali denmez)
    4. `p(PLANETARY)+p(BINARY) ≥ ANOMALY_PROB` **ve** `max_resid_run ≥ ANOMALY_MIN_RUN` → `ANOMALY`
    5. `tE < SHORT_TE_DAYS` → `SHORT_EVENT`
    6. aksi halde `SINGLE_LENS`
  - Mutlak kural: hiçbir `status_tr` ya da `reasons` metni "gezegen bulundu", "onay", "confirmed" içermez.

- [ ] **Step 1: Failing tests:** Her öncelik dalı için birer test (sahte `PSPLFit`/özniteliğe/olasılıkla); `test_gap_over_peak_never_anomaly` (kapsama 0.1 + yüksek anomali olasılığı → `ARTIFACT_SUSPECT`); `test_never_says_confirmed` (tüm dallarda yasaklı kelime yok).
- [ ] **Step 2–5:** FAIL → uygula → PASS → `git commit -m "feat(microlens): kural tabanlı mikromercek statüsü"`

### Task C9: Kör benchmark (dev / test / 2018 dış)

**Files:**
- Create: `astrai/microlens/bench/__init__.py`, `astrai/microlens/bench/select.py`, `astrai/microlens/bench/runner.py`, `astrai/microlens/bench/metrics.py`, `astrai/microlens/data/challenge2018.py`, `benchmark/microlens_dev_log.md`
- Test: `tests/microlens/test_bench.py`

**Interfaces:**
- Consumes: `load_subset`, `load_false_positives`, `fit_pspl`, `extract`, `train/predict_proba/load`, `decide_microlens`, `cadence.truncate`; `astrai.core.bench.append_jsonl, prune_jsonl, bootstrap_rates, StopRule`.
- Produces:
  - `select.build_targets(labels: list[MLLabel], seed: int = 20261212, fracs: tuple[float, float, float] = (0.6, 0.2, 0.2)) -> pd.DataFrame` (kolonlar: `event_id, cls, t0, tE, split`; `split ∈ {train, dev, test}`). Sınıf başına tabakalı. `--out benchmark/microlens_targets.csv`.
  - `challenge2018.load(root: Path = Path("data/external/2018_challenge")) -> tuple[list[MLLightCurve], list[MLLabel]]`: Dosyalar elle indirilir. Biçim, dosyalar incelenince fonksiyonun docstring'ine yazılır. Klasör yoksa `FileNotFoundError` ve indirme talimatı.
  - `runner.run_event(lc: MLLightCurve, label: MLLabel, model: MLModel) -> dict`: Satır alanları: `event_id, split, truth_cls, status_full, status_m5, status_0, status_p5, probs_full, t0_fit, tE_fit, delta_chi2, runtime_s, error`. Kesitler `truncate(lc, label.t0 + Δ)`, Δ ∈ {−5, 0, +5} gün. Kesitte nokta < 20 ise o kesit `None`.
  - `runner.main`: `python -m astrai.microlens.bench.runner --split dev|test|ext2018 --out benchmark/microlens_results/<split>.jsonl --workers N` (kaldığı yerden devam eder).
  - `metrics.score(rows: pd.DataFrame) -> dict`:
    - `anomaly_recall`: gerçek PLANETARY∪BINARY olaylardan `status_full == ANOMALY` olanların oranı
    - `planetary_recall`: yalnız PLANETARY
    - `single_false_anomaly`: gerçek SINGLE'lardan ANOMALY olanların oranı
    - `variable_catch`: gerçek VARIABLE'lardan VARIABLE olanların oranı
    - `early_anomaly_rate`: `status_0 == ANOMALY` / gerçek anomali
    - `confusion`, `ece`, `median_runtime_s`
    
    `bootstrap_rates` ile %95 güven aralıkları.
  - `metrics.STOP_RULE = StopRule({"anomaly_recall": (">=", 0.80), "single_false_anomaly": ("<=", 0.05), "variable_catch": (">=", 0.90)}, max_rounds=5)`.

- [ ] **Step 1: Failing tests:** `test_build_targets_stratified_disjoint` (bölümler ayrık, sınıf oranları ±%2); `test_run_event_synthetic` (sentetik PSPL → `status_full == "TEK MERCEK"`, üç kesit dolu); `test_score_rates` (elle kurulmuş 8 satırlık DataFrame → beklenen oranlar); `test_resume` (`prune_jsonl` ile yarım dosyadan devam).
- [ ] **Step 2–4:** FAIL → uygula → PASS.
- [ ] **Step 5 (uzun):** Modeli yalnızca `train` bölümünde eğit (`python -m astrai.microlens.classify --train benchmark/microlens_targets.csv`). Sonra `--split dev` koşusu ve `metrics`. Sonucu `benchmark/microlens_dev_log.md`'ye "Tur 0" olarak yaz.
- [ ] **Step 6:** Durma kuralı karşılanana ya da 5 tur dolana kadar **yalnızca dev'e bakarak** eşik ve öznitelik iyileştirmesi. Her tur: değişiklik, gerekçe, dev metrikleri ve güven aralıkları log'a yazılır. Her tur ayrı commit.
- [ ] **Step 7:** Bir kez `--split test`, bir kez `--split ext2018` (2018 dosyaları yoksa bu adımı atla ve log'a "ölçülmedi" yaz). Sonuçları log'a ve `docs/microlens-benchmark.md`'ye yaz: tablo, güven aralıkları, durma kuralı durumu, bilinen zayıflıklar, test setine kaç kez bakıldığı.
- [ ] **Step 8:** `git commit -m "feat(microlens): kör benchmark ve ilk sonuçlar"`

### Task C10: Tek olay CLI'si ve dokümantasyon

**Files:**
- Create: `astrai/microlens/cli.py`
- Modify: `README.md` (yeni "Mikromercek (Roman, deneysel)" bölümü), `README.en.md`
- Test: `tests/microlens/test_cli.py`

**Interfaces:**
- Produces: `python -m astrai.microlens.cli --parquet <iç şema dosyası> --event <id> [--json]`. Fit özetini, olasılıkları, statüyü, gerekçeleri ve check tablosunu yazar. `--json` ile `decide_microlens` çıktısını JSON olarak verir (enum'lar metin).

- [ ] **Step 1: Failing test:** `test_cli_json_on_synthetic` (sentetik eğriyi geçici parquet'e yaz, CLI'yi `subprocess` ile çalıştır, JSON'da `status_code` var).
- [ ] **Step 2–4:** FAIL → uygula → PASS.
- [ ] **Step 5:** README bölümü: ne yaptığı, ne yapmadığı ("gezegen onaylamaz; Roman gerçek verisi henüz yok, sonuçlar simülasyon üzerinde"), benchmark sonuç tablosu, yeniden üretim komutları.
- [ ] **Step 6:** `git commit -m "docs(microlens): CLI ve README"`
