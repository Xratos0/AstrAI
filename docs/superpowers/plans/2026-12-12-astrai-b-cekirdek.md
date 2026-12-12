# AstrAI B — Çekirdek Katman (Check/Status, Benchmark Araçları) — Uygulama Planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Karar mantığını Türkçe metin öneklerinden kurtarıp yapısal `Check` kayıtlarına taşımak. Benchmark araçlarını (JSONL deposu, bootstrap) yeniden kullanılabilir hale getirmek. `transit_analyzer.py`'nin saf hesaplarını alt modüllere ayırmak. Bunların hiçbiri gözlenebilir davranışı **değiştirmez**.

**Architecture:** Yeni `astrai/` paketi. Önce davranışın anlık görüntüsü (golden) alınır, sonra her task bu görüntüye karşı doğrulanır. Kök modüller (`vetting.py`, `transit_analyzer.py`) geriye dönük uyumlu kabuk olarak kalır.

**Tech Stack:** Python 3.14, pytest, mevcut bağımlılıklar. Yeni bağımlılık yok.

**Spec:** `docs/superpowers/specs/2026-12-12-astrai-roman-genisleme-design.md` (§3, §4)

## Global Constraints

- Dal: `refactor/cekirdek` (A planının dalından sonra, `main` üzerinden). **Asla push yapılmaz.**
- **Davranış değişmez:** `tests/golden/` altındaki her anlık görüntü her task sonunda birebir eşleşir. Buna `decide()`'ın `reasons` listesinin sırası ve metni de dahildir.
- Mevcut her içe aktarma çalışır: `import vetting`, `from vetting import decide, vetting_checks, STATUSES, STATUS_CODES, MAX_PLANET_RADIUS_EARTH, KEPLER_YEAR_BAND, MIN_A_RS, SNR_STRONG, ML_PROB_CAP, KNOWN_PERIOD_TOLERANCE`, ve B1'de kaydedilen `dir(transit_analyzer)` adlarının tamamı.
- Türkçe statü metni ayrıştırma (`startswith("ŞÜPHELİ")`, `"TEST EDİLEMEDİ"`, `"TEMİZ"`) **yalnızca** `astrai/core/legacy.py` içinde bulunur. Task B4 sonunda `grep -rn 'startswith("ŞÜPHELİ\|startswith("TEMİZ' --include=*.py . | grep -v legacy.py | grep -v tests/` boş döner.
- Her task sonunda `python -m pytest -q` yeşil.

## Review Focus

1. **Eski JSONL satırı** (`centroid_verdict` alanı yok, yalnızca `centroid_status` metni var) → `legacy.centroid_verdict_from_status` ile doğru token çıkar, statü değişmez. (Task B1 golden + Task B3 testi)
2. **`centroid_status` None** (sinyal yok ya da test hiç çalışmamış) → `NOT_APPLICABLE`, statüye etkisi yok. (Task B3 testi)
3. **Bilinen gezegen kaydında `pl_name` boş** → eşleşme sayılmaz, hem `decide` hem `vetting_checks` için (bugünkü davranış). (Task B1 golden'a özel vaka olarak eklenir)
4. **Testlerde monkeypatch edilen `transit_analyzer` adları** (ör. `fetch_light_curves`) → B7'den sonra da `transit_analyzer` ad alanı üzerinden çağrılır, yani yamalar etkili kalır. (Task B7 Step 1 grep + mevcut testler)
5. **`decide()`'a `detected` anahtarı olmadan, periyotlu sözlük** → tespit sayılır (bugünkü davranış). (Mevcut `test_missing_detected_flag_with_period_is_treated_as_detection`)

---

### Task B1: Davranış anlık görüntüleri (golden)

**Files:**
- Create: `scripts/make_golden.py`, `tests/golden/vetting_golden.jsonl`, `tests/golden/metrics_test_v2.json`, `tests/golden/transit_analyzer_names.json`, `tests/test_golden.py`

**Interfaces:**
- Produces:
  - `scripts/make_golden.py::row_to_inputs(row: dict) -> tuple[dict, dict | None]`: Benchmark satırını `decide()` girdisine çevirir. Eşleme:
    - `transit = {detected, period_days, snr, a_rs, mission: "Kepler", odd_even_verdict, secondary_verdict, centroid_status, centroid_method, centroid_offset_arcsec}`.
    - `odd_even_status` ve `secondary_status` verdict'ten türetilir: `"UNTESTED"` → `"TEST EDİLEMEDİ (golden)"`, `"EB"`/`"HALF_PERIOD"`/`"SECONDARY"` → `"ŞÜPHELİ (golden)"`, `"OK"` → `"TEMİZ (golden)"`, `None` → anahtar yok.
    - `ml = {"planet_prob": ml_prob_physical, "estimated_radius_earth": rp_earth}` (tespit yoksa `None`).
  - Golden satırı: `{"src": "<dosya>#<kepid>", "transit": {...}, "ml": {...}, "known": [...], "decide": <decide çıktısı>, "checks": <vetting_checks çıktısı>}`.
  - Kaynaklar: `benchmark/rapor/data/*.jsonl` satırlarının tamamı. Ek olarak elle yazılmış özel vakalar: (a) `pl_name` boş bilinen gezegen, (b) bilinen gezegen eşleşmesi + EB aynı anda, (c) üç testin üçü de UNTESTED, (d) `centroid_status` None ama tespit var.
  - `metrics_test_v2.json`: `benchmark.metrics.score()` ve `bootstrap_ci()` çıktıları (`test_v2.jsonl` + `targets.csv`).
  - `transit_analyzer_names.json`: `sorted(dir(transit_analyzer))`.

- [ ] **Step 1:** `scripts/make_golden.py`'yi yaz ve **mevcut kodla** çalıştır: `python scripts/make_golden.py`. Üç golden dosya oluşur.
- [ ] **Step 2: Tests** (`tests/test_golden.py`):
  - `test_decide_matches_golden`: Her satır için `vetting.decide(transit, ml, known) == satır["decide"]` (tam eşitlik, `reasons` dahil).
  - `test_vetting_checks_match_golden`: Aynısı, `vetting_checks` için.
  - `test_metrics_match_golden`: `score` ve `bootstrap_ci` eşit (float'lar `pytest.approx(rel=1e-12)`).
  - `test_transit_analyzer_names_preserved`: `set(golden) <= set(dir(transit_analyzer))`.
- [ ] **Step 3:** `python -m pytest tests/test_golden.py -q` → PASS (karakterizasyon testi, şu an geçmeli). Satır sayısını raporla (≈ 700 + 4).
- [ ] **Step 4:** `git add scripts/make_golden.py tests/golden tests/test_golden.py && git commit -m "test: vetting/metrics/ad davranış anlık görüntüleri"`

### Task B2: Çekirdek tipler

**Files:**
- Create: `astrai/__init__.py`, `astrai/core/__init__.py`, `astrai/core/verdict.py`
- Test: `tests/test_core_verdict.py`

**Interfaces:**
- Produces (`astrai/core/verdict.py`):
  - `class CheckResult(str, Enum)`: `PASS="pass"`, `FAIL="fail"`, `UNTESTED="untested"`, `NOT_APPLICABLE="not_applicable"`.
  - `class Effect(str, Enum)`: `FP="fp"`, `SUSPECT="suspect"`, `CAP="cap"`, `INFO="info"`.
  - `class Status(Enum)` üyeleri ve `(code, tr)` değerleri:
    - `NO_SIGNAL=("no_signal","SİNYAL YOK")`
    - `FALSE_POSITIVE=("false_positive","SAHTE POZİTİF")`
    - `FP_SUSPECT=("fp_suspect","SAHTE POZİTİF ŞÜPHESİ")`
    - `CANDIDATE=("candidate","ADAY")`
    - `STRONG_CANDIDATE=("strong_candidate","KUVVETLİ ADAY")`
    - `KNOWN_PLANET=("known_planet","BİLİNEN GEZEGEN")`
    
    Ayrıca `.code` ve `.tr` özellikleri ve `Status.from_tr(s: str) -> Status`.
  - `@dataclass(frozen=True) class Check`: `code: str; result: CheckResult; effect: Effect; value: float | None = None; threshold: object = None; unit: str | None = None; reason_tr: str | None = None`. `to_dict() -> dict` bugünkü `_check` sözlüğünü verir (anahtarlar `code, result, effect, value, threshold, unit`; enum'lar `.value` metni). `reason_tr` sözlüğe girmez.
  - `def resolve_status(checks: list[Check], known: bool) -> Status`: `known` → KNOWN_PLANET. Değilse `FAIL` ya da `UNTESTED` olan check'lerin etkilerine bak (UNTESTED'ın etkisi her zaman CAP sayılır): FP → FALSE_POSITIVE, SUSPECT → FP_SUSPECT, CAP → CANDIDATE, hiçbiri → STRONG_CANDIDATE.

- [ ] **Step 1: Failing tests:**
  - `test_status_labels_match_legacy`: `[s.tr for s in Status] == list(vetting.STATUSES)` ve `{s.tr: s.code for s in Status} == vetting.STATUS_CODES`.
  - `test_resolve_priority`: FP + SUSPECT → FALSE_POSITIVE; SUSPECT + CAP → FP_SUSPECT; yalnız UNTESTED(effect=SUSPECT) → CANDIDATE; boş → STRONG_CANDIDATE; known=True + FP → KNOWN_PLANET.
  - `test_check_to_dict_shape`: `set(Check("snr", CheckResult.PASS, Effect.CAP, 12.0, 10.0, "sigma").to_dict()) == {"code","result","effect","value","threshold","unit"}` ve `["result"] == "pass"`.
- [ ] **Step 2:** → FAIL (modül yok).
- [ ] **Step 3:** Uygula.
- [ ] **Step 4:** → PASS. Tüm paket yeşil.
- [ ] **Step 5:** `git commit -m "feat(core): Check, CheckResult, Effect, Status, resolve_status"`

### Task B3: Yapısal centroid verdict'i ve legacy ayrıştırıcı

**Files:**
- Create: `astrai/core/legacy.py`
- Modify: `transit_analyzer.py` (`centroid_test`, `difference_image_test` dönüşleri; `analyze_segments` dönüş sözlüğü)
- Test: `tests/test_core_legacy.py`, `tests/test_core_exports.py` (yeni anahtar)

**Interfaces:**
- Produces:
  - `legacy.centroid_verdict_from_status(status: str | None) -> str | None`: `None` → `None`, `"TEST EDİLEMEDİ"` önekli → `"UNTESTED"`, `"ŞÜPHELİ"` → `"SHIFT"`, `"TEMİZ"` → `"OK"`, başka metin → `ValueError`.
  - `legacy.check_verdict_from_status(status: str | None) -> str | None`: Tek-çift ve ikincil testi için yalnızca UNTESTED tespiti: `"TEST EDİLEMEDİ"` önekli → `"UNTESTED"`, `None` → `None`, diğer metinler → `"TESTED"`.
  - `centroid_test(...)` ve `difference_image_test(...)` dönüş sözlüklerine `"verdict": "OK" | "SHIFT" | "UNTESTED"` eklenir. Metin `status` aynen kalır.
  - `analyze_segments` dönüşüne `"centroid_verdict"` eklenir: fark görüntüsü sonucu metni kullanıldıysa onun verdict'i, yoksa ışık eğrisi centroid'inin verdict'i.

- [ ] **Step 1: Failing tests:** Dört önek için `centroid_verdict_from_status` tablosu; bilinmeyen metin `ValueError`; `test_core_exports.py`'ye `res["centroid_verdict"] in {"OK","SHIFT","UNTESTED"}`.
- [ ] **Step 2:** → FAIL.
- [ ] **Step 3:** Uygula. Verdict'i statü metninden geriye **ayrıştırma**. Metni üreten aynı dalda token'ı da ata.
- [ ] **Step 4:** → PASS. `tests/test_golden.py` dahil tüm paket yeşil.
- [ ] **Step 5:** `git commit -m "feat(core): yapısal centroid verdict'i ve legacy metin ayrıştırıcı"`

### Task B4: Vetting'i Check listesinden türet

**Files:**
- Create: `astrai/transit/__init__.py`, `astrai/transit/vetting.py`
- Modify: `vetting.py` (ince kabuk olur)
- Test: `tests/test_transit_checks.py` (+ mevcut `test_vetting.py`, `test_vetting_checks.py`, `test_golden.py` değişmeden)

**Interfaces:**
- Consumes: `astrai.core.verdict.*`, `astrai.core.legacy.*`
- Produces (`astrai/transit/vetting.py`):
  - Sabitler bugünkü değerleriyle buraya taşınır: `SNR_STRONG=10.0`, `MAX_PLANET_RADIUS_EARTH=25.0`, `KEPLER_YEAR_BAND=(330.0,400.0)`, `MIN_A_RS=1.5`, `KNOWN_PERIOD_TOLERANCE=0.005`, `ML_PROB_CAP=50.0`, `STATUSES`, `STATUS_CODES` (son ikisi `Status`'tan üretilir).
  - `transit_checks(transit: dict, ml: dict | None, known_planets: list | None) -> tuple[list[Check], dict | None]`: Check listesi ve eşleşen bilinen gezegen kaydı. Check kodları ve sırası bugünkü `vetting_checks` ile aynı: `known_match, odd_even, half_period, secondary, centroid, radius, kepler_year, a_rs, snr, ml_prob`. Untested tespiti önce yapısal alandan (`*_verdict == "UNTESTED"`, `centroid_verdict`), alan yoksa `legacy` ayrıştırıcıdan yapılır.
  - `decide(transit, ml, known_planets=None) -> dict` ve `vetting_checks(transit, ml, known_planets=None) -> dict`: İkisi de `transit_checks` + `resolve_status`'tan türetilir, çıktı biçimleri birebir aynı.
  - `decide()` `reasons` sırası (golden ile aynı olmalı): tek-çift EB → ikincil → yarım periyot → centroid kayması → yarıçap → Kepler yılı → a/R* → yapılamayan testler (**centroid, tek-çift, ikincil** sırasıyla) → SNR → ML. Bilinen eşleşme `reasons[0]`'a eklenir, kuvvetli aday gerekçesi sona eklenir. Metinler bugünkü f-string'lerle birebir aynı (`reason_tr` alanında taşınır).
  - Kök `vetting.py`: yalnızca `from astrai.transit.vetting import *` ve açık bir `__all__` (Global Constraints'teki adlar + `_match_known`, `_match_known_planet`, `_check`, `_bound_check`).

- [ ] **Step 1: Failing test** `test_transit_checks_structured_fields_win`: `centroid_verdict="SHIFT"` ve `centroid_status=None` → centroid check `FAIL`, statü FP_SUSPECT. (Eski kod None metinle bunu göremez; yeni yol yapısal alanı okur.)
- [ ] **Step 2:** → FAIL.
- [ ] **Step 3:** Uygula. Kök `vetting.py`'yi kabuğa çevir.
- [ ] **Step 4:** `python -m pytest -q` → hepsi PASS (özellikle `test_golden.py`, `test_vetting.py`, `test_vetting_checks.py`, `test_benchmark_rescore.py`).
- [ ] **Step 5:** Global Constraints'teki grep komutu boş döner.
- [ ] **Step 6:** `git commit -m "refactor(vetting): kararlar yapısal Check listesinden türetiliyor"`

### Task B5: Rescore kuralları tekrar etmesin

**Files:**
- Create: `benchmark/rows.py`
- Modify: `benchmark/rescore.py`, `scripts/make_golden.py` (`row_to_inputs` buraya taşınır ve buradan içe aktarılır)
- Test: `tests/test_benchmark_rescore.py` (mevcut, değişmeden geçmeli), `tests/test_benchmark_rows.py`

**Interfaces:**
- Produces: `benchmark.rows.row_to_inputs(row: dict) -> tuple[dict, dict | None]` (B1'deki eşleme). `rescore.rescore(rows)`: satır SAHTE POZİTİF ya da tespitsiz değilse statüyü `vetting.decide(*row_to_inputs(r))["status"]` ile yeniden hesaplar ve **yalnızca** sonuç `SAHTE POZİTİF ŞÜPHESİ` ise üzerine yazar (bugünkü semantik). `suspect_reasons` silinir.

- [ ] **Step 1: Failing test** `test_row_to_inputs_untested_maps_to_status_prefix`: `odd_even_verdict="UNTESTED"` → `transit["odd_even_status"].startswith("TEST EDİLEMEDİ")`.
- [ ] **Step 2:** → FAIL.
- [ ] **Step 3:** Uygula.
- [ ] **Step 4:** Tüm paket yeşil.
- [ ] **Step 5:** `git commit -m "refactor(benchmark): rescore vetting kurallarını tekrar etmiyor"`

### Task B6: Yeniden kullanılabilir benchmark araçları

**Files:**
- Create: `astrai/core/bench.py`
- Modify: `benchmark/runner.py` (`_prune_results`, `_append_row` gövdeleri çekirdeği çağırır), `benchmark/metrics.py` (`bootstrap_ci` çekirdeği çağırır)
- Test: `tests/test_core_bench.py`

**Interfaces:**
- Produces (`astrai/core/bench.py`):
  - `append_jsonl(path: Path, row: dict) -> None`: Tek satır, `ensure_ascii=False`, `flush` + `os.fsync`.
  - `prune_jsonl(path: Path, key: str) -> set`: Yırtık JSON ve `error` dolu satırları atar, dosyayı atomik yeniden yazar, tamamlanmış `key` değerlerini döndürür. Bugünkü `_prune_results` ile aynı semantik.
  - `bootstrap_rates(flags: dict[str, tuple[np.ndarray, np.ndarray]], n_boot: int = 2000, seed: int = 0) -> dict[str, tuple[float, float]]`: Her anahtar için (pay göstergesi, payda göstergesi) bool dizileri. Hedefler birlikte yeniden örneklenir, %2,5 ve %97,5 persentilleri döner. Payda 0 olan örnekler atlanır.
  - `@dataclass class StopRule: thresholds: dict[str, tuple[str, float]]` (`">="` veya `"<="`), `max_rounds: int`; `met(metrics: dict) -> bool`.
- Consumes: `benchmark.metrics._row_flags` (mevcut), bootstrap için.

- [ ] **Step 1: Failing tests:**
  - `test_prune_drops_torn_and_error_rows` (geçici dosyada 1 iyi, 1 yırtık, 1 error satırı → 1 kalır, dönen küme {iyi key}).
  - `test_bootstrap_rates_degenerate` (tüm paylar True → (1.0, 1.0)).
  - `test_stop_rule` (`{"period_match_rate": (">=", 0.9)}`; 0.91 → True, 0.89 → False).
- [ ] **Step 2:** → FAIL.
- [ ] **Step 3:** Uygula. Runner ve metrics'i çekirdeğe bağla.
- [ ] **Step 4:** Tüm paket yeşil. `test_metrics_match_golden` dahil (bootstrap aynı seed ve aynı örnekleme sırasıyla birebir aynı sayıları vermeli; vermiyorsa örnekleme sırasını eskisine eşitle).
- [ ] **Step 5:** `git commit -m "refactor(core): JSONL deposu, bootstrap ve durma kuralı çekirdekte"`

### Task B7: `transit_analyzer.py`'nin saf hesaplarını ayır

**Files:**
- Create: `astrai/transit/search.py` (BLS, periyot ızgarası, tepe seçimi, tekil olay ve uzun olay maskeleri, `search_transit`, `find_additional_signals`), `astrai/transit/checks.py` (tek-çift, ikincil, alias, centroid, fark görüntüsü hesapları), `astrai/transit/fit.py` (limb darkening, `fit_transit` ve geometri yardımcıları)
- Modify: `transit_analyzer.py` (indirme, `_stitch/_clean/_flatten`, `analyze_target`, `analyze_segments`, grafik kalır; taşınanlar içe aktarılıp aynı adla yeniden bağlanır)
- Modify: `README.md` dizin yapısı bölümü

**Interfaces:**
- Produces: `transit_analyzer` ad alanında B1'de kaydedilen tüm adlar. Taşınan sabitler (`SNR_THRESHOLD`, `UNTESTED`, `*_LIMIT`, `PEAKS_PER_BAND`...) `transit_analyzer` üzerinden de erişilebilir.

- [ ] **Step 1:** `grep -rn "monkeypatch.setattr(\(ta\|transit_analyzer\)" tests/` ve `grep -rn "transit_analyzer\.\w* = " tests/`. Çıkan her adı listele. Bu adlar `transit_analyzer.py`'de **tanımlı kalır**, taşınmaz. Ya da analiz fonksiyonları onları `transit_analyzer` ad alanı üzerinden çağıracak şekilde bırakılır.
- [ ] **Step 2:** Taşımayı yap. Mantık değişikliği yok, yalnızca dosya sınırları değişiyor.
- [ ] **Step 3:** `python -m pytest -q` → hepsi PASS, özellikle `test_transit_analyzer_names_preserved`, `test_period_search.py`, `test_fit.py`, `test_difference_image.py`, `test_normal_speed.py`.
- [ ] **Step 4 (ağ, isteğe bağlı ama önerilir):** `python -m pytest -m live -q` → canlı testler önceki gibi.
- [ ] **Step 5:** README dizin yapısına `astrai/` ekle. `git commit -m "refactor(transit): saf hesaplar astrai.transit alt modüllerinde"`
