# AstrAI Ölçüt Seti, ML Yeniden Eğitimi ve Genel Doğruluk — Uygulama Planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 200 bilinen KOI üzerinde AstrAI'yi kör ve otomatik puanlayan, diske yük bindirmeyen bir ölçüt seti kurmak; ML'i fiziksel özniteliklerle yeniden eğitmek; uydurma varsayılanları kaldırmak; hızlandırmak; ölçüm doğruluğunu bu set üzerinden genel olarak iyileştirmek ve portföy raporu üretmek.

**Architecture:** Yeni `benchmark/` paketi (hedef seçimi → akış modunda veri → hızlı/kör analiz → JSONL sonuç → metrik → rapor). `transit_analyzer` veri indirme ile analizi ayırır (`analyze_segments`), `fast` mod kazanır. `ml_validator` iki model (physical, legacy) taşır. İyileştirmeler geliştirme yarısında ölçülür, test yarısı yalnızca sonda çalışır.

**Tech Stack:** Python 3.14, lightkurve 2.6, astropy BLS, emcee, xgboost 3.4, scikit-learn, pandas, matplotlib, pytest 9.

**Spec:** `docs/superpowers/specs/2026-12-04-astrai-olcut-seti-design.md`

## Global Constraints

- Kalıcı disk kullanımı < 1 GB; yalnızca geliştirme yarısı için işlenmiş eğri önbelleği (~150–200 MB). Ham indirilen dosyalar her yıldızdan sonra silinir.
- Yeni ağır bağımlılık eklenmez (yalnızca mevcut `requirements.txt` paketleri).
- Ölçüt modu kör: `known_planets` verilmez, yıldız verisi `pscomppars` değil TIC'ten (`blind=True`).
- Ölçüt yıldızları (KIC) ML eğitim verisinden çıkarılır.
- Eşik/parametre ayarı yalnızca geliştirme (`dev`) yarısına bakılarak yapılır; `test` yarısı yalnızca Task 15'te bir kez çalışır.
- Durma kuralı (G8): dev'de periyot eşleşmesi ≥ 0.90 **ve** sahte pozitif yakalama ≥ 0.70 **ve** gezegene yanlış `SAHTE POZİTİF` ≤ 0.10, ya da en fazla 5 iyileştirme turu.
- Commit'ler yalnızca yerel `fix/astrai-dogrulama-duzeltmeleri` dalına; **asla push yapılmaz**.
- Her task sonunda `python -m pytest` (çevrimdışı paket) yeşil kalır.
- Eksik ölçüm hiçbir çıktıda sabit sayıyla doldurulmaz; "ölçülmedi" yazılır.

## Review Focus

1. **MAST'ta verisi olmayan / indirmesi zaman aşımına uğrayan hedef** → runner o satıra `error` yazar, sonraki hedefe geçer, `--resume` aynı hedefi tekrar dener. (Task 8 testi)
2. **Ctrl+C ile yarıda kesilen yıldız** → geçici indirme klasörü silinir, JSONL'de yarım satır kalmaz, yeniden başlatınca kalan hedeflerden devam eder. (Task 7 ve Task 8 testleri)
3. **TIC'te de bulunamayan yıldız** → Güneş varsayımıyla ölçülür, sonuçta `star_is_fallback=True` olur, metriklerde ayrıca sayılır. (Task 1 ve Task 9 testleri)
4. **Katalog değeri NaN olan KOI** (`koi_prad`, `koi_impact` boş) → o metrik o satır için atlanır, puanlama çökmez. (Task 9 testi)
5. **Eski sürümlü önbellek dosyası** (`CACHE_VERSION` değişti) → yok sayılır ve yeniden üretilir. (Task 7 testi)

---

### Task 1: Kör katalog modu

**Files:**
- Modify: `catalog_engine.py` (`get_stellar_parameters`)
- Test: `tests/test_catalog_engine.py`

**Interfaces:**
- Produces: `get_stellar_parameters(target_name: str, blind: bool = False) -> dict` — `blind=True` iken `pscomppars` sorgulanmaz, doğrudan `query_tic`; `known_planets` her zaman `[]`; TIC de yoksa Güneş ve `is_fallback=True`.

- [ ] **Step 1: Failing tests** — `test_blind_mode_never_queries_pscomppars` (`requests.get` çağrılırsa `AssertionError` fırlatan sahte; `query_tic` sahte değer döner; `info["source"]` içinde `"TIC"`, `info["known_planets"] == []`) ve `test_blind_mode_falls_back_to_sun_flagged` (`query_tic` → `None`; `info["is_fallback"] is True`).
- [ ] **Step 2:** `python -m pytest tests/test_catalog_engine.py -q` → 2 FAIL (`unexpected keyword 'blind'`).
- [ ] **Step 3:** `blind` parametresini ekle; `blind` ise `pscomppars` bloğunu atla ve `_apply_tic` çağır.
- [ ] **Step 4:** Aynı komut → PASS; `python -m pytest -q` yeşil.
- [ ] **Step 5:** `git commit -m "feat(catalog): ölçüt seti için kör (yalnızca TIC) mod"`

### Task 2: Analizi veri indirmeden ayır + hızlı mod

**Files:**
- Modify: `transit_analyzer.py` (`fetch_light_curves`, `analyze_target`; yeni `analyze_segments`)
- Test: `tests/test_analyze_end_to_end.py`

**Interfaces:**
- Produces:
  - `fetch_light_curves(target: str, download_dir: str | None = None) -> tuple[list[lk.LightCurve], str]` — `download_dir` lightkurve `download_all(download_dir=...)`'a geçer.
  - `analyze_segments(segments: list[lk.LightCurve], mission: str, target: str, stellar_data: dict, fast: bool = False, output_dir: Path | None = None, tpf=None) -> dict` — bugünkü `analyze_target` gövdesinin indirme sonrası kısmı. `fast=True`: grafik/corner üretilmez, `fit_transit(nwalkers=24, nsteps=600, burn=200)`, dönen sözlükte `plot_path`/`corner_path` = `None`, `folded_t/f`, `model_t/f` yine döner.
  - `analyze_target(target_name, stellar_data=None, fast=False) -> dict` — `fetch_light_curves` + `fetch_tpf` (fast değilse) + `analyze_segments`.

- [ ] **Step 1: Failing test** `test_fast_mode_skips_plots_and_is_faster` — sentetik HJ (`make_lc(3.0, 0.01, 3.0)`), `analyze_segments([lc], "Kepler", "SYN", SUN, fast=True, output_dir=tmp_path)`; assert `res["detected"]`, `res["period_days"] ≈ 3.0 (rel 1e-4)`, `res["plot_path"] is None`, `list(tmp_path.iterdir()) == []`.
- [ ] **Step 2:** `python -m pytest tests/test_analyze_end_to_end.py -q` → FAIL (`analyze_segments` yok).
- [ ] **Step 3:** Ayrıştırmayı yap; mevcut `_run` yardımcısı `fetch_light_curves`/`fetch_tpf` sahteleriyle çalışmaya devam etmeli.
- [ ] **Step 4:** Komut → PASS; `python -m pytest -q` yeşil (mevcut uçtan uca testler değişmeden geçmeli).
- [ ] **Step 5:** `git commit -m "refactor(analyzer): analyze_segments ve hızlı mod"`

### Task 3: b ve eğim hata payları

**Files:**
- Modify: `transit_analyzer.py` (`fit_transit` dönüşü, `analyze_segments` dönüşü), `paper_generator.py` (tablo satırı), `app.py` (KPI alt satırı)
- Test: `tests/test_fit.py`, `tests/test_paper_generator.py`

**Interfaces:**
- Produces: `fit_transit` sözlüğüne `b_err_plus`, `b_err_minus`, `inclination_err_plus`, `inclination_err_minus` (16/50/84 persentil). `analyze_segments` sonucuna `impact_param_b_err` = `[minus, plus]`, `inclination_deg_err` = `[minus, plus]` (2 ondalık).

- [ ] **Step 1: Failing tests** — `test_fit_reports_b_uncertainty` (`_physical_case(noise=1e-3)`; `0 < b_err_minus` ve `0 < b_err_plus`; gerçek b=0.3, `b - 3*b_err_minus ≤ 0.3 ≤ b + 3*b_err_plus`) ve `test_report_shows_b_uncertainty` (TRANSIT'e `impact_param_b_err=[0.1, 0.2]` ekle; `.tex` içinde `"^{+0.20}_{-0.10}"` geçer).
- [ ] **Step 2:** İlgili testler → FAIL.
- [ ] **Step 3:** Persentilleri hesapla ve geçir; PDF/LaTeX ve KPI'da `b = 0.39 (+0.20/−0.10)` biçimi.
- [ ] **Step 4:** → PASS; tüm paket yeşil.
- [ ] **Step 5:** `git commit -m "feat: b ve eğim için hata payları"`

### Task 4: Uydurma varsayılanları kaldır

**Files:**
- Create: `display.py`
- Modify: `paper_generator.py`, `astro_agent.py`, `visualizer.py` (`create_3d_orbit_viewer`), `app.py` (`_build_kpi_banner`)
- Test: `tests/test_display.py`, `tests/test_paper_generator.py`, `tests/test_astro_agent.py`

**Interfaces:**
- Produces: `fmt_measure(value, spec: str = ".2f", unit: str = "") -> str` — `None`/NaN/eksik → `"ölçülmedi"`; aksi halde biçimli değer + birim.

- [ ] **Step 1: Failing tests** — `test_fmt_measure_missing_is_not_measured` (`fmt_measure(None) == "ölçülmedi"`, `fmt_measure(float("nan")) == "ölçülmedi"`, `fmt_measure(3.14159, ".2f", " gün") == "3.14 gün"`); `test_paper_does_not_invent_missing_values` (`generate_pdf_report` yalnızca `{"period_days": 3.0}` ve boş `ml_results` ile; `.tex` içinde `"95.00"`, `"0.0500"`, `"88"` geçmez, `"ölçülmedi"` geçer); `test_agent_dossier_does_not_invent_values` (kayıt eden sahte istemci; yalnızca `target`+`period_days` ile çağrı; teorisyen istemi `"0.05 AU"`, `"88.0°"`, `"5778"` içermez).
- [ ] **Step 2:** → FAIL.
- [ ] **Step 3:** Tüm `.get(key, <sayı>)` varsayılanlarını `.get(key)` + `fmt_measure` ile değiştir; Güneş varsayımında (`is_fallback`) "yıldız parametreleri varsayım" uyarısı; 3D görüntüleyicide eksik `semi_major_axis_au`/`inclination_deg` varsa "veri yok" notu.
- [ ] **Step 4:** → PASS; tüm paket yeşil.
- [ ] **Step 5:** `git commit -m "fix: eksik ölçümler 'ölçülmedi' olarak gösterilir"`

### Task 5: Ölçüt hedeflerini seç

**Files:**
- Create: `benchmark/__init__.py`, `benchmark/select_targets.py`, `benchmark/targets.csv` (üretilen, commit edilir)
- Test: `tests/test_benchmark_select.py`

**Interfaces:**
- Produces:
  - `fetch_koi_table() -> pd.DataFrame` — `cumulative` tablosundan: `kepid, kepoi_name, koi_disposition, koi_period, koi_time0bk, koi_depth, koi_duration, koi_prad, koi_ror, koi_impact, koi_model_snr, koi_fpflag_ss, koi_fpflag_co, koi_fpflag_nt, koi_fpflag_ec`.
  - `select_targets(koi: pd.DataFrame, n_confirmed: int = 120, n_fp: int = 80, seed: int = 42) -> pd.DataFrame` — yıldız başına tek hedef (en yüksek `koi_model_snr`), sınıf = hedef KOI'nin `koi_disposition`'ı; onaylılar periyot bantlarına (<1, 1–10, 10–50, 50–200, >200 g) mümkün olduğunca eşit; FP'ler `ss`, `co`, `nt` bayraklarından her biri en az 20; ek sütunlar `split` (`dev`/`test`, yıldız bazında %50/%50, tohumlu), `other_koi_periods` (aynı yıldızdaki diğer KOI periyotları, `;` ile).
  - CLI: `python -m benchmark.select_targets` → `benchmark/targets.csv`.

- [ ] **Step 1: Failing tests** (sahte 2000 satırlık KOI tablosuyla, ağsız) — `test_selection_sizes_and_uniqueness` (120 CONFIRMED + 80 FALSE POSITIVE, `kepid` tekil); `test_selection_is_deterministic` (aynı tohum → aynı `kepoi_name` listesi); `test_split_is_by_star_and_balanced` (her `kepid` tek split'te, `dev` sayısı 100±2); `test_fp_types_represented` (`ss`, `co`, `nt` her biri ≥ 20); `test_other_kois_recorded`.
- [ ] **Step 2:** → FAIL.
- [ ] **Step 3:** Uygula; bir bant yetersizse eksik kalan kota diğer bantlardan doldurulur.
- [ ] **Step 4:** → PASS; `python -m benchmark.select_targets` çalıştır, `benchmark/targets.csv` 200 satır.
- [ ] **Step 5:** `git commit -m "feat(benchmark): 200 hedefli tabakalı ölçüt seti"`

### Task 6: ML'i fiziksel özniteliklerle yeniden eğit

**Files:**
- Modify: `train_classifier.py` (fonksiyonlara böl + CLI), `ml_validator.py` (model kaydı)
- Create (üretilen): `exoplanet_classifier.pkl`, `feature_names.pkl`, `feature_medians.pkl` (physical); `exoplanet_classifier_legacy.pkl`, `feature_names_legacy.pkl`, `feature_medians_legacy.pkl`; `benchmark/ml_training.json` (AUC özetleri)
- Test: `tests/test_train_classifier.py`, `tests/test_ml_validator.py`

**Interfaces:**
- Consumes: `benchmark/targets.csv` (`kepid` sütunu) — Task 5.
- Produces:
  - `FEATURES_PHYSICAL = ['koi_period','koi_duration','koi_depth','koi_prad','koi_teq','koi_insol','koi_steff','koi_slogg','koi_srad']`, `FEATURES_LEGACY = FEATURES_PHYSICAL + ['koi_model_snr']`.
  - `train_model(koi: pd.DataFrame, features: list[str], exclude_kepids: set[int], seed: int = 42) -> tuple[xgb.XGBClassifier, dict, dict]` → (model, eğitim medyanları, `{"auc_test": float, "n_train": int, "n_test": int}`); bugünkü XGBoost ayarları ve `GroupShuffleSplit(test_size=0.2)` korunur.
  - `evaluate_exoplanet_signal(transit_data, stellar_data, output_dir=None, model: str = "physical") -> dict` — `"physical"` varsayılan (uygulamanın modeli), `"legacy"` karşılaştırma için.

- [ ] **Step 1: Failing tests** — `test_excluded_stars_never_in_training` (sahte KOI tablosu; dönen modelin eğitim satırlarında dışlanan `kepid` yok — `train_model` eğitim kümesi `kepid`'lerini metrikte `train_kepids` olarak da döndürsün); `test_physical_features_exclude_snr`; `test_ml_validator_physical_ignores_snr` (aynı girdi, `snr` 5 ve 500 → `planet_prob` aynı); `test_ml_validator_legacy_available`.
- [ ] **Step 2:** → FAIL.
- [ ] **Step 3:** Uygula; CLI `python train_classifier.py` her iki modeli eğitip dosyalara ve `benchmark/ml_training.json`'a yazar.
- [ ] **Step 4:** → PASS; CLI'yi çalıştır (ağ: KOI tablosu ~2 MB); `ml_training.json`'da iki AUC.
- [ ] **Step 5:** `git commit -m "feat(ml): SNR'sız fiziksel model + ölçüt yıldızları dışlanarak yeniden eğitim"`

### Task 7: Akış modunda veri ve geliştirme önbelleği

**Files:**
- Create: `benchmark/lc_store.py`
- Test: `tests/test_benchmark_lc_store.py`

**Interfaces:**
- Consumes: `fetch_light_curves(target, download_dir)` — Task 2.
- Produces:
  - `CACHE_VERSION = 1`
  - `get_segments(kepid: int, cache_dir: Path | None) -> tuple[list[lk.LightCurve], str]` — önbellekte `KIC{kepid}_v{CACHE_VERSION}.npz` varsa oradan; yoksa `tempfile.mkdtemp()` içine indirir, `cache_dir` verilmişse `np.savez_compressed` ile kaydeder (`time` float64; `flux`, `flux_err`, `centroid_col`, `centroid_row` float32; `segment` int16; `mission` str), **`finally` içinde geçici klasörü siler**. Dönen segmentler `centroid_col/row` sütunlarını taşır.

- [ ] **Step 1: Failing tests** (indirme sahte, ağsız) — `test_raw_download_dir_removed_after_success` ve `test_raw_download_dir_removed_after_failure` (sahte `fetch_light_curves` geçici yolu kaydeder; dönüşten/istisnadan sonra yol yok); `test_cache_roundtrip_preserves_arrays` (18 segment × 3600 nokta; yeniden yüklenen dizilerde zaman eşit, akı `rtol=1e-6`); `test_cache_file_is_small` (18 × 3600 noktalık npz ≤ 2.5 MB); `test_old_cache_version_ignored` (`KIC1_v0.npz` varken indirme yeniden çağrılır); `test_no_cache_dir_leaves_nothing` (`cache_dir=None` → diskte dosya kalmaz).
- [ ] **Step 2:** → FAIL.
- [ ] **Step 3:** Uygula.
- [ ] **Step 4:** → PASS.
- [ ] **Step 5:** `git commit -m "feat(benchmark): akış modu indirme ve dev önbelleği"`

### Task 8: Ölçüt çalıştırıcısı

**Files:**
- Create: `benchmark/runner.py`
- Test: `tests/test_benchmark_runner.py`

**Interfaces:**
- Consumes: `get_segments` (T7), `analyze_segments(fast=True)` (T2), `get_stellar_parameters(blind=True)` (T1), `evaluate_exoplanet_signal(model=...)` (T6), `vetting.decide(known_planets=None)`.
- Produces:
  - `run_target(row: pd.Series, cache_dir: Path | None) -> dict` — JSONL şeması: `kepid, kepoi_name, split, truth_class, detected, status, period_days, depth_ppm, rp_rs, rp_earth, duration_hours, impact_b, impact_b_err, inclination_deg, snr, ml_prob_physical, ml_prob_legacy, odd_even_verdict, secondary_verdict, centroid_status, additional_periods, star_is_fallback, runtime_s, error`.
  - `run_benchmark(targets_csv: Path, split: str, out_jsonl: Path, limit: int | None = None) -> None` — `split=="dev"` ise `cache_dir=benchmark/cache`, `test` ise `None`; `out_jsonl`'de bulunan `kepid`'ler atlanır (devam); her hedef tamamlanınca tek satır yazılıp `flush`; hedef başına istisna yakalanır → `error` dolu, `detected=False`.
  - CLI: `python -m benchmark.runner --split dev --out benchmark/results/dev_r0.jsonl [--limit N]`.

- [ ] **Step 1: Failing tests** (tüm alt çağrılar sahte) — `test_resume_skips_done_targets`; `test_error_target_recorded_and_run_continues` (2. hedefte `get_segments` istisna → 3 satır, 2.'sinde `error`); `test_interrupted_target_writes_no_partial_line` (`KeyboardInterrupt` → dosyada yalnızca tamamlanan satırlar, her satır geçerli JSON); `test_blind_mode_used` (`get_stellar_parameters` `blind=True` ile, `decide` `known_planets=None` ile çağrıldı); `test_test_split_uses_no_cache`.
- [ ] **Step 2:** → FAIL.
- [ ] **Step 3:** Uygula.
- [ ] **Step 4:** → PASS; `python -m benchmark.runner --split dev --out benchmark/results/smoke.jsonl --limit 2` canlı duman testi (2 satır, `error` boş).
- [ ] **Step 5:** `git commit -m "feat(benchmark): devam edebilen kör çalıştırıcı"` (`benchmark/results/` ve `benchmark/cache/` `.gitignore`'a eklenir; JSONL özetleri Task 13+'da `dev_log.md`'ye yazılır).

### Task 9: Metrikler ve durma kuralı

**Files:**
- Create: `benchmark/metrics.py`
- Test: `tests/test_benchmark_metrics.py`

**Interfaces:**
- Consumes: JSONL şeması (T8), `targets.csv` (T5).
- Produces:
  - `period_match(p: float | None, p_true: float, tol: float = 1e-3) -> str` — `"match" | "double" | "half" | "wrong" | "none"`.
  - `score(results: pd.DataFrame, targets: pd.DataFrame) -> dict` — anahtarlar: `n`, `n_error`, `detection_rate_confirmed`, `detection_rate_fp`, `period_match_rate` (tespit edilen onaylılar içinde), `alias_rate`, `rel_err` (`depth`, `rp_rs`, `rp_earth`, `duration` → `{median, p16, p84, n}`; yalnızca periyodu eşleşen onaylılar, NaN katalog değerleri atlanır), `b_abs_err_median`, `fp_caught_rate` (`SAHTE POZİTİF` veya `SAHTE POZİTİF ŞÜPHESİ` / tüm FP), `fp_caught_by_type` (`ss`, `co`, `nt`, `ec`), `fp_no_signal_rate`, `planet_false_fp_rate` (onaylılarda tam `SAHTE POZİTİF` / tüm onaylılar), `planet_suspect_rate`, `fallback_star_rate`, `ml_auc_physical`, `ml_auc_legacy`, `extra_koi_recovery_rate`, `confusion` (sınıf × statü sayıları), `median_runtime_s`.
  - `stop_rule_met(m: dict) -> bool` — `period_match_rate >= 0.90 and fp_caught_rate >= 0.70 and planet_false_fp_rate <= 0.10`.
  - CLI: `python -m benchmark.metrics --results <jsonl> [--targets benchmark/targets.csv]` → metrikleri JSON olarak yazdırır.

- [ ] **Step 1: Failing tests** — `test_period_match_classes` (`period_match(2.0, 1.0) == "double"`, `(0.5, 1.0) == "half"`, `(1.0005, 1.0) == "match"`, `(None, 1.0) == "none"`); `test_score_on_handmade_results` (4 satırlık el yapımı sonuçla her oran elle hesaplanan değere eşit; satırlardan biri `star_is_fallback=True` → `fallback_star_rate == 0.25`); `test_nan_catalog_values_skipped`; `test_error_rows_counted_not_crashing` (`error` dolu satır `n_error`'a sayılır); `test_stop_rule_boundaries` (0.90/0.70/0.10 sınırları dahil).
- [ ] **Step 2:** → FAIL.  - [ ] **Step 3:** Uygula.  - [ ] **Step 4:** → PASS.
- [ ] **Step 5:** `git commit -m "feat(benchmark): metrikler ve durma kuralı"`

### Task 10: Portföy raporu

**Files:**
- Create: `benchmark/report.py`
- Test: `tests/test_benchmark_report.py`

**Interfaces:**
- Consumes: `score` (T9).
- Produces: `write_report(metrics: dict, results: pd.DataFrame, targets: pd.DataFrame, out_dir: Path, title: str) -> Path` — `rapor.md` + `period_accuracy.png`, `radius_error.png`, `confusion.png`, `roc.png`; rapor hatalı hedefleri (periyot `wrong`, gezegene `SAHTE POZİTİF`) adlarıyla listeler.
- CLI: `python -m benchmark.report --results <jsonl> --out benchmark/rapor`.

- [ ] **Step 1: Failing test** `test_report_files_and_honesty` (el yapımı 6 satır; 4 PNG ve `rapor.md` var; `rapor.md` yanlış periyotlu hedefin `kepoi_name`'ini içerir; metin "onaylandı" kelimesini içermez).
- [ ] **Step 2:** → FAIL.  - [ ] **Step 3:** Uygula (matplotlib, `Agg`).  - [ ] **Step 4:** → PASS.
- [ ] **Step 5:** `git commit -m "feat(benchmark): portföy raporu"`

### Task 11: Ek sinyallere (TCE) sahte pozitif testleri

**Files:**
- Modify: `transit_analyzer.py` (`find_additional_signals`, `analyze_segments`)
- Test: `tests/test_period_search.py`

**Interfaces:**
- Produces: `additional_signals` öğelerine `odd_even_verdict`, `secondary_verdict`, `ses_mes`, `status` (`"TCE"` ya da `"TCE (SAHTE POZİTİF)"`) alanları.

- [ ] **Step 1: Failing test** `test_additional_eclipsing_binary_signal_is_flagged` (P=3 gezegen + `inject` ile P=11 dönüşümlü derinlikli ikinci sinyal (yardımcıya `odd_depth` ekle); ek sinyalin `odd_even_verdict == "EB"` ve `status` "SAHTE POZİTİF" içerir).
- [ ] **Step 2:** → FAIL.  - [ ] **Step 3:** Uygula (`odd_even_test`, `secondary_eclipse_test` her ek sinyal için).  - [ ] **Step 4:** → PASS; paket yeşil.
- [ ] **Step 5:** `git commit -m "feat: ek sinyallere sahte pozitif testleri"`

### Task 12: Normal mod hızı

**Files:**
- Modify: `transit_analyzer.py` (`fetch_light_curves` paralel indirme; profilde öne çıkan tekrarlar)
- Create: `benchmark/profile_normal.py` (ölçüm betiği)

**Interfaces:**
- Produces: `fetch_light_curves` segmentleri `ThreadPoolExecutor(max_workers=4)` ile indirir; dönüş sırası zamana göre sıralı.

- [ ] **Step 1:** `python -m benchmark.profile_normal Kepler-8` → indirme ve analiz sürelerini (cProfile ilk 15 satır) `benchmark/dev_log.md`'ye "Hız: başlangıç" olarak yaz.
- [ ] **Step 2: Failing test** `test_parallel_download_preserves_time_order` (sahte arama sonucu 6 öğe, rastgele gecikmeli `download`; dönen segmentler zaman sıralı ve 6 adet).
- [ ] **Step 3:** → FAIL; uygula; profilde toplam sürenin > %15'ini alan gereksiz tekrarları kaldır (ör. aynı veride tekrarlanan `_arrays`/`_bin`, ek sinyal turlarında tüm bant aramasının yeniden kurulması).
- [ ] **Step 4:** → PASS; profil betiğini tekrar çalıştır. Kabul: Kepler-8 analiz süresi (indirme önbellekteyken) başlangıcın ≤ %60'ı; sonucu `dev_log.md`'ye yaz. Paket yeşil.
- [ ] **Step 5:** `git commit -m "perf: paralel indirme ve analiz tekrarlarının kaldırılması"`

### Task 13: Geliştirme yarısında başlangıç ölçümü (tur 0)

**Files:**
- Create: `benchmark/dev_log.md`

- [ ] **Step 1:** Kullanıcıya trafik notu: dev turu ~7 GB indirme, ~1.5–2 saat; arka planda çalıştır: `python -m benchmark.runner --split dev --out benchmark/results/dev_r0.jsonl`.
- [ ] **Step 2:** `python -m benchmark.metrics --results benchmark/results/dev_r0.jsonl` çıktısını `dev_log.md`'ye "Tur 0" tablosu olarak yaz (tüm `score` anahtarları + `stop_rule_met`). `benchmark/cache` boyutunu kaydet (< 300 MB olmalı).
- [ ] **Step 3:** Hata sınıflarını say: periyot `wrong`/`double`/`half` hedefleri, gezegene `SAHTE POZİTİF`, kaçan FP türleri, büyük yarıçap/süre hataları; her sınıf için 2–3 örnek `kepoi_name` ve teşhis notu.
- [ ] **Step 4:** `git commit -m "docs(benchmark): dev tur 0 sonuçları"`

### Task 14: İyileştirme turları (en fazla 5)

**Files:** hata sınıfına göre `transit_analyzer.py` / `vetting.py`; testler ilgili `tests/test_*.py`; `benchmark/dev_log.md`.

Her tur, `stop_rule_met` sağlanana veya 5. tur bitene kadar:

- [ ] **Step 1:** `dev_log.md`'deki en çok hedefi etkileyen hata sınıfını seç (teşhisi örnek hedeflerle yaz).
- [ ] **Step 2:** O sınıfı üreten sentetik testi yaz (`tests/synth.py` yardımcılarıyla) ve FAIL gör.
- [ ] **Step 3:** Genel düzeltmeyi uygula (tek hedefe özel kural yok). Tasarımın öngördüğü adaylar:
  - Sistematik düşüş: `max_duration_days(period: float, m_star: float, r_star: float) -> float = 1.5 * t14_days(period, a_over_rstar(period, m_star, r_star), 0.1, 0.0)`; `search_transit(..., stellar: dict | None = None)` bu üst sınırı aşan süreleri ve tepe adaylarını eler.
  - Kısa periyotta taban: `fit_transit(..., baseline: str = "constant" | "quadratic")`; `quadratic` → θ'ya `f1, f2` (taban = f0 + f1·t + f2·t²).
  - Diğerleri tur 0 teşhisine göre.
- [ ] **Step 4:** Sentetik test PASS + tüm paket yeşil + `python -m benchmark.runner --split dev --out benchmark/results/dev_r<N>.jsonl` (önbellekten, dakikalar) + metrikleri `dev_log.md`'ye "Tur N" olarak ekle; kötüleşen metrik varsa yaz.
- [ ] **Step 5:** `git commit -m "fix(benchmark tur N): <hata sınıfı>"`

### Task 15: Test yarısı, rapor ve kapanış

**Files:**
- Create: `benchmark/rapor/` (rapor + PNG), Modify: `README.md`, `tests/test_live_targets.py`, Obsidian `MasterVault/wiki/astrai.md`

- [ ] **Step 1:** Kullanıcıya trafik notu (~7 GB, 1.5–2 saat); arka planda `python -m benchmark.runner --split test --out benchmark/results/test.jsonl` (önbelleksiz).
- [ ] **Step 2:** `python -m benchmark.report --results benchmark/results/test.jsonl --out benchmark/rapor` ve dev son turu raporla karşılaştırma bölümü.
- [ ] **Step 3:** README'ye "Ölçüt Sonuçları" bölümü (ana metrikler + `benchmark/rapor/rapor.md` bağlantısı); canlı testlerde Kepler-22 `xfail`'i artık geçiyorsa kaldır; `python -m pytest -m live` çalıştır.
- [ ] **Step 4:** Disk denetimi: `benchmark/cache` + `~/.cache/lightkurve` toplamı raporla (< 1 GB); Obsidian notunu güncelle (sonuçlar, açık işler).
- [ ] **Step 5:** `git commit -m "docs(benchmark): test seti sonuçları ve portföy raporu"` (push yok).
