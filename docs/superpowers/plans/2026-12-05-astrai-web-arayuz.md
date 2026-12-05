# AstrAI Web Arayüzü (1. aşama) Uygulama Planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Anahtarsız demo moduyla gezilebilen, ürün kalitesinde bir web arayüzü: Hedef analizi, Ölçüt sonuçları ve Nasıl çalışır sayfaları.

**Architecture:** `api/` altında ince bir FastAPI katmanı, `demo/` içindeki önceden üretilmiş analiz paketlerini ve önceden hesaplanmış ölçüt özetini sunar. `web/` altındaki Next.js (App Router) ön yüz yalnızca bu API ile konuşur (Next `rewrites` ile `/api` → `127.0.0.1:8000`). Paketleri `scripts/build_demo.py` gerçek hattı (indir → analiz → ML → karar → PDF → Gemini) çalıştırarak üretir. Çekirdek modüllere yalnızca geriye uyumlu küçük eklemeler yapılır.

**Tech Stack:** Python 3.14, FastAPI 0.142 (kurulu), pytest; Next.js (App Router, TypeScript), Tailwind, shadcn/ui, next-themes, uPlot (canvas grafikler), Vitest; `concurrently` ile tek komutla başlatma.

**Spec:** `docs/superpowers/specs/2026-12-05-astrai-web-arayuz-design.md`

## Global Constraints

- Repo `C:\Users\bugra\Desktop\Tum Projeler\AstrAI`, dal `fix/astrai-dogrulama-duzeltmeleri`; push yok, PR yok.
- Sırlar yalnızca `.env`'de; Gemini anahtarı hiçbir API yanıtına, pakete ya da ön yüz koduna girmez.
- Mevcut Python modülleri değişmeden çalışır; mevcut çevrimdışı takım (`pytest`, 220 test) her görevin sonunda yeşil.
- Mevcut dönüş anahtarları silinmez ya da yeniden adlandırılmaz; yalnızca yeni anahtar eklenir.
- `app.py` (Gradio) değiştirilmez.
- Windows 11, Node 24, Python 3.14; Python komutları `PYTHONIOENCODING=utf-8` ile.
- Demo verisi toplamı < 15 MB; tek paket JSON'u < 1.5 MB. Kalıcı disk < 1 GB.
- Arayüz metninde emoji, pazarlama dili ("otonom", "görev kontrol", "ultra", "devrimsel"), neon/parlayan gradyan, cam efekti, "uzay" süsü, 3D yörünge, gereksiz animasyon yok. Magic UI / Aceternity kullanılmaz.
- Ölçülmeyen değer "not measured / ölçülmedi" gösterilir; asla 0, NaN ya da tahmin.
- Sistem hiçbir sinyali "confirmed planet" diye sunmaz; ML olasılığı ve dil modeli metni "danışma amaçlı, kararı vermez" etiketiyle gösterilir.
- Arayüz dili: İngilizce varsayılan + Türkçe seçeneği; paket dilden bağımsız kodlar ve sayılar taşır.
- Ölçüt başlık sayıları = test ikinci bakış (`test_v2`) %95 GA ile + "test yarısı iki kez kullanıldı" notu; dev'deki %100 asla başlık değil; dev r4–r5 "yalnız dev, örneklem içi" etiketli.
- Demo modunda sahte ilerleme animasyonu yok; her pakette "kayıtlı analiz — tarih, kod sürümü (commit)" görünür.
- Demo hedefleri: Kepler-10, Kepler-7, Kepler-22, KIC 10848459 (KOI-754), KIC 3966262 (KOI-1811, fark görüntüsü), KIC 10730250 (K08030.01, ADAY örneği).
- Commit mesajları `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` ile biter.

## Review Focus

1. **SİNYAL YOK paketi** (tespit yok; uydurma, ML, karar testleri boş): paket kurulur, API sunar, sayfa yalnızca ışık eğrisi + "anlamlı sinyal yok" kararını gösterir, kırık grafik ya da `undefined` yok. → Görev 3 ve Görev 8 testleri.
2. **NaN / inf / numpy tipleri / None:** paket `json.dumps(allow_nan=False)` ile yazılabilir; eksik değerler `null`; arayüz `null`'ı "not measured" gösterir. → Görev 3 ve Görev 7 testleri.
3. **Yıldız Güneş varsayımına düştü** (`is_fallback`): yıldız kartında ve parametre tablosunda yarıçap/sıcaklık güvenilmez uyarısı. → Görev 8 testi.
4. **Gemini metni yok ya da üretim sırasında hata:** paket yine yazılır, `llm` = `null`, bölüm gizlenir. → Görev 4 ve Görev 8 testleri.
5. **API çalışmıyor / bilinmeyen hedef / yol aşımı:** Python servisi kapalıyken sayfa başlatma komutunu gösteren bir hata durumu verir; bilinmeyen slug 404; dosya uç noktası `..` ve demo dışı yolları reddeder. → Görev 6 ve Görev 7 testleri.

---

## Dosya yapısı

```
vetting.py                    + vetting_checks() (yapısal kayıtlar)
transit_analyzer.py           + fit hata payları, ikincil tutulma sigma/derinlik, düzleştirilmiş seri dışa aktarımı
ml_validator.py               + feature_impacts (ham SHAP listesi)
api/__init__.py
api/package.py                analiz çıktısı -> dil bağımsız paket (saf fonksiyonlar)
api/benchmark_summary.py      jsonl -> ölçüt özeti (derleme anında)
api/main.py                   FastAPI uygulaması
demo/index.json               demo hedef listesi
demo/<slug>/package.json      analiz paketi
demo/<slug>/note.pdf, note.tex
demo/benchmark.json           önceden hesaplanmış ölçüt özeti
scripts/build_demo.py         paketleri gerçek hatla üretir (devam ettirilebilir)
scripts/build_benchmark.py    demo/benchmark.json üretir
tests/test_vetting_checks.py, tests/test_core_exports.py, tests/test_api_package.py,
tests/test_benchmark_summary.py, tests/test_api_main.py, tests/test_build_demo.py
web/                          Next.js uygulaması
  app/(site)/page.tsx                 -> /analysis'e yönlendirir
  app/(site)/analysis/[slug]/page.tsx Hedef analizi
  app/(site)/benchmark/page.tsx       Ölçüt sonuçları
  app/(site)/how-it-works/page.tsx    Nasıl çalışır
  lib/api.ts, lib/types.ts, lib/format.ts, lib/i18n/{en,tr}.ts, lib/i18n/index.ts
  components/analysis/*, components/benchmark/*, components/charts/*
```

---

### Görev 1: Yapısal karar testleri (`vetting_checks`)

**Files:**
- Modify: `vetting.py`
- Test: `tests/test_vetting_checks.py`

**Interfaces:**
- Produces: `vetting_checks(transit: dict, ml: dict | None, known_planets: list | None = None) -> dict` dönüşü:
  `{"status_code": str, "matched_planet": str | None, "checks": list[Check]}`;
  `Check = {"code": str, "result": "pass"|"fail"|"untested"|"not_applicable", "effect": "fp"|"suspect"|"cap"|"info", "value": float|None, "threshold": float|list|None, "unit": str|None}`.
- Kodlar (sıra sabit): `known_match`, `odd_even`, `half_period`, `secondary`, `centroid`, `radius`, `kepler_year`, `a_rs`, `snr`, `ml_prob`.
- `status_code` eşlemesi: `STATUS_CODES = {"SİNYAL YOK": "no_signal", "SAHTE POZİTİF": "false_positive", "SAHTE POZİTİF ŞÜPHESİ": "fp_suspect", "ADAY": "candidate", "KUVVETLİ ADAY": "strong_candidate", "BİLİNEN GEZEGEN": "known_planet"}` (modül düzeyi sabit).
- Etki eşlemesi (`decide` ile birebir): odd_even fail → `fp`; secondary fail → `fp`; half_period fail → `cap`; centroid fail → `suspect`; radius, kepler_year, a_rs fail → `suspect`; snr, ml_prob fail → `cap`; herhangi bir testin `untested` sonucu (centroid, odd_even, secondary) → `cap`; known_match → `info`.
- Değer/eşikler: odd_even `value`=`odd_even_sigma`, `threshold`=3.0, birim `sigma`; secondary `value`=`secondary_sigma` (Görev 2), `threshold`=[3.0, 0.10] (σ, birincile oran); centroid ışık eğrisi yöntemi: `value`=`centroid_shift_arcsec`, `threshold`=`CENTROID_ARCSEC_LIMIT[mission]`; fark görüntüsü yöntemi: `value`=`centroid_offset_arcsec`, `threshold`=`DIFF_IMAGE_OFFSET_LIMIT[mission]`, birim `arcsec`; radius `MAX_PLANET_RADIUS_EARTH`; kepler_year `list(KEPLER_YEAR_BAND)` (yalnız Kepler; TESS'te `not_applicable`); a_rs `MIN_A_RS`; snr `SNR_STRONG`; ml_prob 50.0. Eşikler `vetting` ve `transit_analyzer` sabitlerinden import edilir, elle yazılmaz.

- [ ] **Step 1: Failing testleri yaz**

```python
import pytest
from vetting import decide, vetting_checks, STATUS_CODES

BASE = {"detected": True, "mission": "Kepler", "period_days": 3.5, "snr": 40.0, "a_rs": 9.0,
        "odd_even_verdict": "OK", "odd_even_status": "TEMİZ (...)", "odd_even_sigma": 0.4,
        "secondary_verdict": "OK", "secondary_status": "TEMİZ (...)", "secondary_sigma": 0.5,
        "centroid_status": "TEMİZ (...)", "centroid_method": "light_curve", "centroid_shift_arcsec": 0.01}
ML = {"planet_prob": 80.0, "estimated_radius_earth": 2.0}

CASES = {
    "clean": ({}, ML),
    "eb": ({"odd_even_verdict": "EB", "odd_even_status": "ŞÜPHELİ (...)", "odd_even_sigma": 5.0}, ML),
    "secondary": ({"secondary_verdict": "SECONDARY", "secondary_status": "ŞÜPHELİ (...)", "secondary_sigma": 8.0}, ML),
    "half": ({"odd_even_verdict": "HALF_PERIOD", "odd_even_status": "ŞÜPHELİ (Yarım...)"}, ML),
    "centroid_di": ({"centroid_status": "ŞÜPHELİ (Fark...)", "centroid_method": "difference_image",
                     "centroid_offset_arcsec": 4.3, "centroid_z": 35.0}, ML),
    "untested": ({"centroid_status": "TEST EDİLEMEDİ (...)"}, ML),
    "low_snr": ({"snr": 8.0}, ML),
    "kepler_year": ({"period_days": 372.0}, ML),
    "a_rs": ({"a_rs": 1.2}, ML),
    "big_radius": ({}, {"planet_prob": 80.0, "estimated_radius_earth": 30.0}),
    "low_ml": ({}, {"planet_prob": 20.0, "estimated_radius_earth": 2.0}),
}

@pytest.mark.parametrize("name", CASES)
def test_status_matches_decide(name):
    over, ml = CASES[name]
    t = {**BASE, **over}
    assert vetting_checks(t, ml)["status_code"] == STATUS_CODES[decide(t, ml)["status"]]

def test_known_match_and_no_signal():
    t = {**BASE}
    r = vetting_checks(t, ML, known_planets=[{"pl_name": "X b", "pl_orbper": 3.5}])
    assert r["status_code"] == "known_planet" and r["matched_planet"] == "X b"
    assert vetting_checks({"detected": False}, None) == {"status_code": "no_signal", "matched_planet": None, "checks": []}

def test_check_records_carry_measured_value_and_threshold():
    r = vetting_checks({**BASE, **CASES["centroid_di"][0]}, ML)
    c = next(x for x in r["checks"] if x["code"] == "centroid")
    assert c == {"code": "centroid", "result": "fail", "effect": "suspect", "value": 4.3, "threshold": 1.5, "unit": "arcsec"}
    assert [x["code"] for x in r["checks"]] == ["known_match", "odd_even", "half_period", "secondary", "centroid",
                                                 "radius", "kepler_year", "a_rs", "snr", "ml_prob"]

def test_tess_kepler_year_not_applicable():
    r = vetting_checks({**BASE, "mission": "TESS"}, ML)
    assert next(x for x in r["checks"] if x["code"] == "kepler_year")["result"] == "not_applicable"
```

- [ ] **Step 2: Çalıştır, başarısız olduğunu gör** — `PYTHONIOENCODING=utf-8 python -m pytest tests/test_vetting_checks.py -v` → ImportError `vetting_checks`.
- [ ] **Step 3: `vetting_checks` ve `STATUS_CODES`'u `vetting.py`'ye ekle.** Statü önceliği `decide` ile aynı (known > fp > suspect > cap > strong). `decide` ve davranışı değişmez; eksik değer `None` → ilgili test `untested` (centroid/odd_even/secondary) ya da `not_applicable` (radius/a_rs/ml_prob değer yoksa).
- [ ] **Step 4: Çalıştır** — aynı komut PASS; ardından `python -m pytest -q` tam takım yeşil.
- [ ] **Step 5: Commit** — `git add vetting.py tests/test_vetting_checks.py && git commit -m "feat(vetting): arayüz için yapısal test kayıtları (vetting_checks)"`

---

### Görev 2: Çekirdekten arayüzün ihtiyaç duyduğu dışa aktarımlar

**Files:**
- Modify: `transit_analyzer.py` (`fit_transit` dönüşü ~246; `analyze_segments` tespit dönüşü ~1429 ve SİNYAL YOK dönüşü ~1241)
- Modify: `ml_validator.py` (`evaluate_exoplanet_signal` dönüşü ~179)
- Test: `tests/test_core_exports.py`

**Interfaces:**
- Produces (yeni anahtarlar, mevcutlar aynen kalır):
  - `fit_transit`: `rp_rs_err_plus/minus`, `a_rs_err_plus/minus`, `duration_err_plus/minus` (16/50/84 yüzdelikleri, gün cinsinden süre).
  - `analyze_segments` (tespit): `rp_rs_err: [minus, plus]`, `a_rs_err: [minus, plus]`, `duration_hours_err: [minus, plus]`, `secondary_sigma: float|None`, `secondary_depth_ppm: float|None`, `lc_t: np.ndarray`, `lc_f: np.ndarray` (son düzleştirilmiş tam seri, `flat_lc` sonlu noktalar), `transit_duration_days: float`.
  - `analyze_segments` (SİNYAL YOK): `lc_t`, `lc_f` (`flat_lc_init`).
  - `evaluate_exoplanet_signal`: `feature_impacts: list[{"feature": str, "value": float, "shap": float}]` (SHAP başarısızsa `[]`).

- [ ] **Step 1: Failing testleri yaz** — `tests/synth.py` içindeki sentetik ışık eğrisi üreticisini ve `tests/test_analyze_end_to_end.py`'deki çağrı biçimini kullan (`fast=True`):
  - `test_analyze_exports_full_series_and_errors`: `len(res["lc_t"]) == len(res["lc_f"]) > 1000`; `res["rp_rs_err"][0] > 0 and res["rp_rs_err"][1] > 0`; `res["a_rs_err"]` ve `res["duration_hours_err"]` iki pozitif sayı; `res["secondary_sigma"]` float ya da None; `res["transit_duration_days"] == pytest.approx(res["transit_duration_hours"] / 24, rel=1e-3)`.
  - `test_existing_keys_unchanged`: önceki dönüş anahtarlarının kümesi (testte sabit liste olarak yazılı: `target, mission, detected, detection_status, n_transits, odd_even_verdict, secondary_status, secondary_verdict, period_correction, additional_signals, centroid_shift_arcsec, centroid_sigma, centroid_offset_arcsec, centroid_z, centroid_method, centroid_error, t0, a_rs, a_rs_prior, ses_mes, period_days, transit_depth_percent, depth_err_plus, depth_err_minus, rp_rs_ratio, transit_duration_hours, inclination_deg, impact_param_b, impact_param_b_err, inclination_deg_err, snr, scale_height_km, atm_signal_ppm, jwst_status, centroid_status, odd_even_status, odd_even_sigma, semi_major_axis_au, plot_path, corner_path, output_dir, folded_t, folded_f, model_t, model_f`) `res.keys()`'in alt kümesi.
  - `test_no_signal_exports_series`: düz gürültüde `detected is False` ve `len(res["lc_t"]) > 0`.
  - `test_ml_feature_impacts`: `ml_validator`'ın `__main__`'deki örnek girdisiyle (`output_dir=None`) `len(r["feature_impacts"]) == 10`, her öğe `{"feature","value","shap"}` anahtarlı, `top_positive_features` hâlâ var.
- [ ] **Step 2: Çalıştır** — `python -m pytest tests/test_core_exports.py -v` → KeyError ile FAIL.
- [ ] **Step 3: Eklemeleri yap.** `secondary_sigma` = `secondary["sigma"]`, `secondary_depth_ppm` = `secondary["depth"] * 1e6` (None ise None). `lc_t/lc_f` `np.asarray(..., float)` ve `np.isfinite` ile süzülmüş.
- [ ] **Step 4: Çalıştır** — yeni testler PASS; `python -m pytest -q` tam takım yeşil (`app._save_session_cache` diziyi zaten `tolist()` ile yazıyor; önbellek boyutu büyür, kabul).
- [ ] **Step 5: Commit** — `git commit -m "feat(analiz): arayüz için hata payları, ikincil tutulma ölçümü, tam seri ve ham SHAP dışa aktarımı"`

---

### Görev 3: Analiz paketi (`api/package.py`)

**Files:**
- Create: `api/__init__.py`, `api/package.py`
- Test: `tests/test_api_package.py`

**Interfaces:**
- Consumes: Görev 1 `vetting_checks`, `STATUS_CODES`; Görev 2 anahtarları.
- Produces:
  - `PACKAGE_SCHEMA = 1`
  - `downsample_series(t, f, period, t0, duration, max_points=4000) -> tuple[list[float], list[float], list[float], list[float]]` → `(t_bin, f_bin, t_transit, f_transit)`: geçiş dışı noktalar eşit zaman kutularında medyana indirgenir (toplam ≤ `max_points`); geçiş çevresi (`|faz| < 1.5 × süre`) tam çözünürlükte ayrı dizi olarak döner, en fazla 20 000 nokta (aşarsa eşit adımla seyreltilir). `period` None ise geçiş dizileri boş.
  - `build_package(transit: dict, stellar: dict, ml: dict | None, llm: dict | None, meta: dict) -> dict`
  - `to_json(package: dict) -> str` (`allow_nan=False`, `ensure_ascii=False`, sayılar t: 5, f: 6 ondalık).
- Paket biçimi (tüm anahtarlar her zaman var; yoksa `null`):
```
{schema, meta: {slug, target, mission, generated_at, code_commit, mode: "recorded"},
 star: {source_kind: "nasa"|"tic"|"solar_fallback", source_label, teff_k, radius_rsun, mass_msun, logg, is_fallback},
 verdict: {status_code, matched_planet, checks: [...]},           # Görev 1
 detection: {detected, snr, n_transits, period_correction},
 params: {period_days, t0, depth_ppm:{value,err:[m,p]}, rp_rs:{value,err}, rp_earth, b:{value,err},
          inclination_deg:{value,err}, a_rs:{value,err}, a_rs_prior, duration_hours:{value,err},
          semi_major_axis_au, teq_k},
 additional_signals: [{period_days, depth_ppm, duration_hours, snr, n_transits}],
 centroid: {method, shift_arcsec, offset_arcsec, z},
 ml: {planet_prob, features: [{feature, value, shap}]} | null,
 lightcurve: {t, f, transit_t, transit_f, transit_times: [...] } ,
 folded: {t, f, model_t, model_f} | null,
 llm: {text, lang, model} | null,
 files: {pdf: "note.pdf"|null, tex: "note.tex"|null}}
```
  `source_kind` `stellar["source"]` önekinden çıkarılır ("NASA" → nasa, "TESS Input" → tic, aksi halde solar_fallback). `transit_times` gözlem aralığındaki geçiş merkezleri (`t0 + n·P`). Paket hiçbir dosya yolu (`plot_path`, `output_dir`, `corner_path`) ve hiçbir Türkçe serbest metin gerekçe (`decide()["reasons"]`, `*_status` metinleri) taşımaz.

- [ ] **Step 1: Failing testleri yaz** — sentetik `transit`/`stellar`/`ml` sözlükleri testte elle kurulur (Görev 2 anahtarlarıyla, `lc_t` 60 000 nokta, numpy dizileri, `np.float64` değerler, bir `nan`):
  - `test_package_is_strict_json`: `json.loads(to_json(pkg))` başarılı; `"NaN" not in s and "Infinity" not in s`; `len(s.encode()) < 1_500_000`.
  - `test_no_paths_or_turkish_reasons`: `s` içinde `"observations"`, `":\\"`, `"TEMİZ"`, `"ŞÜPHELİ"` geçmez.
  - `test_downsample_keeps_transits_full_res`: P=3, süre=0.1 g, 60 000 noktalık dizide `len(t_bin) <= 4000`, geçiş çevresi noktalarının tamamı `t_transit`'te, `t_transit` sıralı.
  - `test_missing_values_are_null`: `rp_rs_err` yoksa `pkg["params"]["rp_rs"]["err"] is None`; `ml=None` → `pkg["ml"] is None`.
  - `test_no_signal_package`: `transit = {"detected": False, "lc_t": ..., "lc_f": ..., "snr": 4.2, "n_transits": 0, ...}` → `verdict.status_code == "no_signal"`, `folded is None`, `lightcurve.transit_t == []`, `params.period_days is None`.
  - `test_star_source_kind`: üç kaynak metni için `nasa`, `tic`, `solar_fallback`.
- [ ] **Step 2: Çalıştır** — `python -m pytest tests/test_api_package.py -v` → FAIL (modül yok).
- [ ] **Step 3: `api/package.py`'yi yaz.** Sayı temizliği tek bir yardımcıda: numpy skaler → Python, sonlu değilse `None`.
- [ ] **Step 4: Çalıştır** — PASS; tam takım yeşil.
- [ ] **Step 5: Commit** — `git commit -m "feat(api): dilden bağımsız analiz paketi biçimi"`

---

### Görev 4: Demo üretim betiği (`scripts/build_demo.py`)

**Files:**
- Create: `scripts/build_demo.py`, `demo/index.json` (betik yazar)
- Modify: `.gitignore` (`!demo/**/*.pdf`, `!demo/**/*.tex` istisnaları `*.pdf`/`*.tex` satırlarından sonra)
- Test: `tests/test_build_demo.py`

**Interfaces:**
- Consumes: Görev 3 `build_package`, `to_json`; mevcut `get_stellar_parameters`, `analyze_target`, `evaluate_exoplanet_signal`, `decide`, `generate_pdf_report`, `generate_astrophysics_report`.
- Produces:
  - `DEMO_TARGETS: list[dict]` — her öğe `{"slug", "query", "role", "expect": set[str]}` (status_code kümesi):
    `kepler-10` / "Kepler-10" / small_rocky / {known_planet};
    `kepler-7` / "Kepler-7" / hot_jupiter / {known_planet};
    `kepler-22` / "Kepler-22" / long_period / {known_planet};
    `koi-754` / "KIC 10848459" / eclipsing_binary / {false_positive, fp_suspect};
    `koi-1811` / "KIC 3966262" / background_source / {fp_suspect, false_positive};
    `k08030` / "KIC 10730250" / candidate / {candidate}.
  - `build_one(spec: dict, out_root: Path, run=_run_pipeline, with_llm: bool = True) -> dict` — paketi `out_root/<slug>/package.json`'a, PDF/TeX'i `note.pdf`/`note.tex` olarak yazar; `{"slug", "status_code", "expected": bool, "skipped": bool}` döner. `package.json` zaten varsa ve `--force` yoksa atlar (Gemini kotası iki kez harcanmaz).
  - `_run_pipeline(query) -> (transit, stellar, ml, verdict, pdf_path, tex_path)` — gerçek hat; `app.run_astrai_pipeline` ile aynı sıra, ama Gradio'ya dokunmadan.
  - LLM: `generate_astrophysics_report` herhangi bir istisna fırlatırsa paket `llm = null` ile yine yazılır ve uyarı basılır. `llm.lang` = `"tr"` (mevcut ajan Türkçe üretir; bkz. "Açık karar" aşağıda). `llm.model` ajanın kullandığı model adı ya da `null`.
  - `meta.code_commit` = `git rev-parse --short HEAD`; `meta.generated_at` ISO tarih.
  - `write_index(out_root)` → `demo/index.json`: `[{slug, target, mission, role, status_code, generated_at}]`.
  - CLI: `python -m scripts.build_demo [--only SLUG ...] [--force] [--no-llm]`; sonunda beklenmeyen statüleri listeler ve çıkış kodu 1 döner.

- [ ] **Step 1: Failing testleri yaz** (sahte `run` ile, ağsız; `tmp_path`):
  - `test_build_one_writes_package_and_files`: sahte `run` geçici bir PDF/TeX dosyası üretir → `package.json`, `note.pdf`, `note.tex` var; JSON `schema == 1`; `expected` doğru hesaplanır.
  - `test_build_one_is_resumable`: ikinci çağrıda `run` çağrılmaz (sayaç), `skipped is True`.
  - `test_llm_failure_still_writes_package`: LLM üretici istisna atar → `package["llm"] is None`.
  - `test_index_lists_all_built`: iki hedef sonrası `index.json` iki öğe, alanlar yukarıdaki gibi.
- [ ] **Step 2: Çalıştır** — `python -m pytest tests/test_build_demo.py -v` → FAIL.
- [ ] **Step 3: Betiği yaz;** LLM üretimi `build_one`'a parametre olarak enjekte edilebilir olsun (`llm_fn`), testler sahtesini verir. `.gitignore` istisnalarını ekle ve `git check-ignore demo/x/note.pdf` boş döndüğünü doğrula.
- [ ] **Step 4: Çalıştır** — PASS; tam takım yeşil.
- [ ] **Step 5: Commit** — `git commit -m "feat(demo): devam ettirilebilir demo paketi üretim betiği"`

---

### Görev 5: Ölçüt özeti (`demo/benchmark.json`)

**Files:**
- Copy: `benchmark/results/dev_r0.jsonl` → `benchmark/rapor/data/dev_r0.jsonl` (62 KB; tur 0, şu an yalnız git dışında)
- Create: `api/benchmark_summary.py`, `scripts/build_benchmark.py`
- Test: `tests/test_benchmark_summary.py`

**Interfaces:**
- Consumes: `benchmark.metrics.score`, `bootstrap_ci`, `period_match`, `_load_results`; `benchmark/targets.csv`.
- Produces: `build_summary(data_dir: Path, targets: pd.DataFrame, n_boot: int = 2000) -> dict`:
```
{headline: {run: "test_v2", n, metrics: {<CI_KEYS + alias_rate, ml_auc_physical, median_runtime_s>},
            ci: {<CI_KEYS>: [lo, hi]}, fp_caught_by_type, rel_err, confusion, note_codes: ["test_reused"]},
 first_look: {run: "test", metrics, ci},
 rounds: [{run, split, label_codes: [...], metrics}],   # dev_r0, dev_r2..dev_r5, test, test_v2 sırasıyla
 targets: [{kepid, koi, split, truth_class, status_code, period_days, koi_period, period_match, rp_earth, koi_prad,
            snr, centroid_method}],                     # dev_r5 + test_v2 = 200 satır
 provenance: {generated_at, code_commit}}
```
  `label_codes`: dev_r4 ve dev_r5 için `["dev_only_in_sample"]`. `status_code` Görev 1 `STATUS_CODES` ile. Hata veren satırlar `status_code: "error"`.
- `scripts/build_benchmark.py` yazar: `demo/benchmark.json`.

- [ ] **Step 1: Failing testleri yaz**:
  - `test_headline_matches_report`: gerçek `benchmark/rapor/data` ile `n_boot=2000` → `headline.metrics.period_match_rate == pytest.approx(0.929, abs=5e-4)`, `fp_caught_rate ≈ 0.725`, `ci.period_match_rate ≈ [0.857, 0.983]` (abs=5e-3) — `rapor.md` ile aynı sayılar.
  - `test_rounds_order_and_labels`: `[r["run"] for r in rounds] == ["dev_r0","dev_r2","dev_r3","dev_r4","dev_r5","test","test_v2"]`; dev_r4/dev_r5 etiketli, diğerleri değil.
  - `test_targets_table`: 200 satır, `status_code` değerleri izinli küme içinde, JSON `allow_nan=False` ile yazılabilir.
- [ ] **Step 2: Çalıştır** — FAIL.
- [ ] **Step 3: Yaz;** dosyayı kopyala; `python -m scripts.build_benchmark` ile `demo/benchmark.json`'u üret (< 200 KB).
- [ ] **Step 4: Çalıştır** — PASS; tam takım yeşil.
- [ ] **Step 5: Commit** — `git add benchmark/rapor/data/dev_r0.jsonl api scripts tests demo/benchmark.json && git commit -m "feat(api): önceden hesaplanmış ölçüt özeti"`

---

### Görev 6: FastAPI servisi (`api/main.py`)

**Files:**
- Create: `api/main.py`
- Modify: `requirements.txt` (`fastapi`, `uvicorn`)
- Test: `tests/test_api_main.py`

**Interfaces:**
- Consumes: `demo/index.json`, `demo/<slug>/package.json`, `demo/benchmark.json`.
- Produces: `create_app(demo_root: Path = Path("demo")) -> FastAPI`, modül düzeyinde `app = create_app()`.
  - `GET /api/health` → `{"ok": true, "mode": "demo"}`
  - `GET /api/targets` → `index.json` içeriği
  - `GET /api/targets/{slug}` → paket; bilinmeyen → 404 `{"detail": "unknown_target"}`
  - `GET /api/benchmark` → özet
  - `GET /api/targets/{slug}/files/{kind}` (`kind` ∈ {`pdf`,`tex`}) → `FileResponse`; slug `^[a-z0-9-]+$` dışında ya da dosya yok → 404. Dosya adı istemciden alınmaz.
  - Paketler ilk istekte okunur ve bellekte tutulur.

- [ ] **Step 1: Failing testleri yaz** (`TestClient`, `tmp_path` altında küçük sahte demo dizini):
  - `test_health`, `test_targets_list`, `test_target_package_roundtrip`, `test_unknown_target_404`,
  - `test_file_kind_whitelist`: `/files/exe` → 404; `/api/targets/..%2F..%2Fenv/files/pdf` → 404; geçerli pdf → 200 `application/pdf`.
  - `test_no_secret_in_any_response`: `monkeypatch.setenv("GEMINI_API_KEY", "sk-test-123")`; tüm uç noktaların gövdesinde `"sk-test-123"` yok.
- [ ] **Step 2: Çalıştır** — FAIL.
- [ ] **Step 3: Yaz.**
- [ ] **Step 4: Çalıştır** — PASS; tam takım yeşil; `python -m uvicorn api.main:app --port 8000` ile `curl http://127.0.0.1:8000/api/benchmark` 200.
- [ ] **Step 5: Commit** — `git commit -m "feat(api): demo paketlerini ve ölçüt özetini sunan FastAPI servisi"`

---

### Görev 7: Next.js iskeleti, tasarım dili, dil desteği, API istemcisi

**Files:**
- Create: `web/` (create-next-app: TypeScript, App Router, Tailwind, ESLint, `src/` yok), `web/components.json` (shadcn init), `web/lib/{types,api,format}.ts`, `web/lib/i18n/{index,en,tr}.ts`, `web/app/layout.tsx`, `web/app/(site)/layout.tsx`, `web/components/site-header.tsx`, `web/components/api-unavailable.tsx`, `web/vitest.config.ts`, `web/lib/*.test.ts`
- Modify: `.gitignore` (`web/node_modules/`, `web/.next/`)

**Interfaces:**
- Consumes: Görev 3 paket biçimi, Görev 5 özet biçimi, Görev 6 uç noktaları.
- Produces:
  - `web/lib/types.ts`: `Package`, `Check`, `StatusCode`, `BenchmarkSummary`, `DemoTarget` — Görev 3/5 biçimleriyle birebir.
  - `web/lib/api.ts`: `getTargets(): Promise<DemoTarget[]>`, `getPackage(slug): Promise<Package | null>` (404 → null), `getBenchmark(): Promise<BenchmarkSummary>`; ağ hatasında `ApiUnavailableError` fırlatır. Sunucu bileşenlerinden `http://127.0.0.1:8000` (ortam: `ASTRAI_API_URL`), tarayıcıdan `/api` (Next `rewrites`).
  - `web/lib/format.ts`: `formatValue(v: number|null, digits): string` (null → `t("common.notMeasured")` değil, `null` döner; metin bileşende), `formatWithError(v, err: [number,number]|null, digits): {value, plus, minus} | null`, `formatPct(rate, digits=1)`, `formatCI([lo,hi])`.
  - `web/lib/i18n`: `type Dict = typeof en`; `tr: Dict`; `getDict(lang: "en"|"tr")`; dil seçimi `lang` çerezi (varsayılan `en`), başlıktaki düğmeyle değişir; `<html lang>` buna göre.
  - Tasarım dili (`frontend-design` + `antislop` becerileri bu görevde yüklenir): nötr gri ölçek + tek vurgu rengi; durum renkleri yalnız `pass`/`fail`/`suspect`/`untested` için; sayılar `tabular-nums`; açık/koyu tema `next-themes`; yazı tipi `next/font` ile bir sans + bir mono (sayılar/kodlar). shadcn bileşenleri: button, badge, card, table, tabs, tooltip, collapsible, command, popover, separator, skeleton, dropdown-menu.
  - Başlatma: `web/package.json` → `"dev": "concurrently -n api,web \"python -m uvicorn api.main:app --port 8000 --app-dir ..\" \"next dev\""`, `"dev:web": "next dev"`, `"test": "vitest run"`, `"typecheck": "tsc --noEmit"`.
  - `ApiUnavailable` bileşeni: API'ye ulaşılamazsa "Python API is not running. Start it with: `npm run dev` in `web/`" (TR karşılığıyla).

- [ ] **Step 1: Failing Vitest testleri yaz**:
  - `i18n.test.ts`: `en` ve `tr` sözlüklerinin anahtar ağaçları aynı (özyinelemeli karşılaştırma); hiçbir değer boş değil; hiçbir değerde emoji yok (`/\p{Extended_Pictographic}/u`).
  - `format.test.ts`: `formatValue(null, 2) === null`; `formatValue(NaN, 2) === null`; `formatWithError(1.2345, [0.01, 0.02], 3)` → `{value:"1.235", minus:"0.010", plus:"0.020"}`; `formatPct(0.929) === "92.9%"`; `formatCI([0.857, 0.983]) === "85.7–98.3%"`.
  - `api.test.ts`: `fetch` sahtesiyle 404 → `getPackage` null; ağ hatası → `ApiUnavailableError`.
- [ ] **Step 2: Çalıştır** — `cd web && npm test` → FAIL.
- [ ] **Step 3: İskeleti kur ve modülleri yaz;** başlıkta: ürün adı "AstrAI", gezinme (Analysis / Benchmark / How it works), dil düğmesi, tema düğmesi, "Recorded demo" rozeti (`/api/health` mode=demo iken).
- [ ] **Step 4: Çalıştır** — `npm test`, `npm run typecheck`, `npm run build` geçer.
- [ ] **Step 5: Commit** — `git commit -m "feat(web): Next.js iskeleti, tasarım dili, dil desteği ve API istemcisi"`

---

### Görev 8: Hedef analizi sayfası — karar, testler, parametreler, yıldız, ML, dil modeli

**Files:**
- Create: `web/app/(site)/analysis/[slug]/page.tsx`, `web/app/(site)/page.tsx` (→ `/analysis/kepler-10`), `web/components/analysis/{target-picker,verdict-header,checks-list,params-table,star-card,ml-panel,llm-section,downloads}.tsx`, `web/lib/check-copy.ts`, testleri `web/components/analysis/*.test.tsx`

**Interfaces:**
- Consumes: Görev 7 `getPackage`, `getTargets`, `types`, `format`, `i18n`.
- Produces:
  - `TargetPicker` (shadcn `Command` + `Popover`): demo hedefleri, her satırda statü rozeti ve rol.
  - `VerdictHeader`: statü rozeti, tek cümle özet (statü + belirleyici test koduna göre i18n şablonu, ör. `fp_suspect` + `centroid` → "The transit signal comes from a source 4.3″ away from the target star."), temel sayılar hata paylarıyla (P, derinlik, Rp, SNR), "Recorded analysis · {date} · code {commit}" satırı. Belirleyici test: `effect` önceliği fp > suspect > cap içinde ilk `fail`.
  - `ChecksList`: her `Check` bir satır: ad, sonuç (pass/fail/untested/n.a.), ölçülen değer ve eşik birimiyle, bir cümlelik "why it matters" (`check-copy.ts`, EN+TR), etkisi ("rules out" / "raises suspicion" / "limits to candidate").
  - `ParamsTable`: değer ± hata; `null` → "not measured"; Güneş varsayımında Rp ve T_eq satırlarında uyarı işareti + tooltip.
  - `StarCard`: kaynak türü etiketi; `solar_fallback` ise görünür uyarı kutusu.
  - `MlPanel`: olasılık ve SHAP çubukları (yatay, sıfır ekseni; Tailwind div'leri), başlık altı "Advisory only — the rule-based checks decide the status."
  - `LlmSection`: `Collapsible`, varsayılan kapalı; `llm` null ise hiç render edilmez; "Language model summary — cannot change the status"; `llm.lang !== uiLang` ise dil etiketi.
  - `Downloads`: PDF / LaTeX bağlantıları (`/api/targets/{slug}/files/pdf|tex`), dosya yoksa gizli.
  - Bilinmeyen slug → `notFound()`; API kapalı → `ApiUnavailable`.
- **Kullanıcı gözden geçirme noktası:** `check-copy.ts`'deki "why it matters" cümleleri (10 test × EN+TR) ve `VerdictHeader` şablonları bilimsel iddia içerir; görev bitince kullanıcıya liste halinde gösterilir ve onay alınmadan Görev 11'e geçilmez.

- [ ] **Step 1: Failing bileşen testleri yaz** (Vitest + Testing Library, `web/test/fixtures/` altında üç fixture paketi: `known.json`, `fp-suspect-centroid.json`, `no-signal.json` — Görev 3 biçiminde elle yazılmış):
  - `verdict-header`: fp-suspect fixture'ında başlık metni "Suspected false positive" ve "4.3″" içerir; "confirmed" kelimesi hiçbir fixture'da görünmez.
  - `checks-list`: centroid satırı "fail", değer "4.3″", eşik "1.5″"; `untested` sonucu "Not tested" yazar, 0 değil.
  - `params-table`: `rp_rs.err` null → "Not measured"; `star.is_fallback` true → uyarı görünür.
  - `llm-section`: `llm` null → DOM'da yok.
  - `no-signal`: sayfa bileşeni yalnız karar + ışık eğrisi yer tutucusunu render eder; ML/parametre/test bölümleri yok; konsolda hata yok.
  - `check-copy`: her test kodu için `en` ve `tr` cümlesi var.
- [ ] **Step 2: Çalıştır** — `npm test` → FAIL.
- [ ] **Step 3: Bileşenleri yaz.** Sayfa düzeni (masaüstü): üstte seçici + karar başlığı tam genişlik; altında ışık eğrisi alanı (Görev 9 dolduracak, şimdilik `Skeleton`); sonra iki sütun: sol testler + parametreler, sağ yıldız + ML + indirmeler; en altta dil modeli bölümü.
- [ ] **Step 4: Çalıştır** — `npm test`, `npm run typecheck`, `npm run build`.
- [ ] **Step 5: Commit** — `git commit -m "feat(web): hedef analizi sayfası (karar, testler, parametreler, yıldız, ML)"`

---

### Görev 9: Işık eğrisi grafikleri (uPlot)

**Files:**
- Create: `web/components/charts/{uplot-chart,lightcurve-chart,folded-chart}.tsx`, `web/lib/chart-data.ts`, `web/lib/chart-data.test.ts`
- Modify: `web/app/(site)/analysis/[slug]/page.tsx` (Skeleton yerine grafikler)

**Interfaces:**
- Consumes: `Package.lightcurve`, `Package.folded`, `Package.params.period_days`.
- Produces:
  - `UPlotChart` — uPlot örneğini `ResizeObserver` ile boyutlandıran istemci bileşeni; tema değişince renkleri CSS değişkenlerinden yeniden okur.
  - `LightcurveChart` — kutulanmış seri + geçiş çevresi noktaları (aynı eksende, iki seri) + `transit_times` için dikey ince işaretler; sürükle-yakınlaştır, çift tık sıfırlama; eksenler "Time (BKJD)" / "Normalized flux".
  - `FoldedChart` — faz katlanmış veri (nokta) + model eğrisi (çizgi); x ekseni saat cinsinden ("Hours from mid-transit").
  - `chart-data.ts`: `mergeSeries(tBin, fBin, tTr, fTr): uPlot.AlignedData` (birleşik sıralı x, eksik değerler `null`), `toHours(tDays): number[]`.
- [ ] **Step 1: Failing testler** — `mergeSeries` çıktısında x kesin artan, iki y serisinin uzunluğu x ile aynı, her girdi noktası tam bir seride; `toHours([0.5]) == [12]`.
- [ ] **Step 2: Çalıştır** — FAIL.
- [ ] **Step 3: Yaz;** `uplot` paketini ekle. SİNYAL YOK paketinde yalnız `LightcurveChart` (işaretsiz), `FoldedChart` render edilmez.
- [ ] **Step 4: Çalıştır** — `npm test`, `typecheck`, `build`; tarayıcıda Kepler-10 (en büyük seri) için kaydırma/yakınlaştırma akıcı (ön izleme aracıyla elle kontrol).
- [ ] **Step 5: Commit** — `git commit -m "feat(web): etkileşimli ışık eğrisi ve faz katlanmış grafik"`

---

### Görev 10: Ölçüt sonuçları ve Nasıl çalışır sayfaları

**Files:**
- Create: `web/app/(site)/benchmark/page.tsx`, `web/components/benchmark/{kpi-grid,rounds-chart,period-accuracy-chart,targets-table,caveats}.tsx`, `web/app/(site)/how-it-works/page.tsx`, `web/components/pipeline-diagram.tsx`, testleri
- Modify: `web/lib/i18n/{en,tr}.ts`

**Interfaces:**
- Consumes: Görev 7 `getBenchmark`, `BenchmarkSummary`; Görev 9 `UPlotChart`.
- Produces:
  - `KpiGrid`: başlık = `headline` (test, ikinci bakış): tespit oranı, periyot eşleşmesi, FP yakalama, gezegene yanlış FP — her biri değer + "95% CI lo–hi"; altında küçük "first look" değerleri; NumberFlow yalnız ilk görünümde, hareket azaltma tercihine uyar.
  - `Caveats`: "test half used twice" ve "dev rounds 4–5 are in-sample" notları; ayrıntı için repodaki `docs/benchmark-writeup.md` dosya adı (yerel uygulamada açılacak bir URL yok).
  - `RoundsChart`: x = tur, y = periyot eşleşmesi / FP yakalama / gezegene yanlış FP; `dev_only_in_sample` turları farklı nokta biçimiyle ve açıklamalı.
  - `PeriodAccuracyChart`: `targets` içinden `period_days / koi_period` (log ölçek) dağılımı, 1×, 2×, 0.5× çizgileri.
  - `TargetsTable`: 200 satır; filtreler: bölüm (dev/test), gerçek sınıf, statü; sütunlar KOI, gerçek sınıf, statü rozeti, P (bulunan / katalog), eşleşme, Rp (bulunan / katalog), SNR, centroid yöntemi. Sanallaştırma gerekmez (200 satır).
  - Nasıl çalışır: altı adım (download → clean & flatten → BLS search → false-positive checks → MCMC fit → rule-based status; ML ve dil modeli yan dallarda "advisory") — HTML/CSS ile çizilmiş yatay şema, her adımın bir cümlesi ve kullandığı gerçek eşikler (`SNR ≥ 7.1`, odd-even `3σ`, fark görüntüsü `1.5″ & 5σ`, a/R* `< 1.5`, Rp `> 25 R⊕`, Kepler yılı `330–400 d`).
- [ ] **Step 1: Failing testler** — fixture özetiyle: `KpiGrid` başlık değeri test_v2'den ("92.9%"), dev_r5 değeri başlıkta yok; `Caveats` her iki notu içerir; `TargetsTable` "test" filtresiyle 100 satır; Nasıl çalışır'daki eşik sayıları `vetting.py`/`transit_analyzer.py` ile aynı (testte sabit liste).
- [ ] **Step 2: Çalıştır** — FAIL.
- [ ] **Step 3: Yaz.**
- [ ] **Step 4: Çalıştır** — `npm test`, `typecheck`, `build`.
- [ ] **Step 5: Commit** — `git commit -m "feat(web): ölçüt sonuçları ve nasıl çalışır sayfaları"`

---

### Görev 11: Demo paketlerini gerçek hatla üret

**Files:**
- Create (betik üretir): `demo/<slug>/{package.json,note.pdf,note.tex}` × 6, `demo/index.json`

**Interfaces:**
- Consumes: Görev 4 `scripts/build_demo.py`; `.env` içindeki Gemini anahtarı (kullanıcı onayladı: hedef başına bir rapor üretimi).

- [ ] **Step 1: Çalışma ağacı temiz ve son commit'te olduğunu doğrula** — `git status --short` boş (paketlere damgalanan `code_commit` gerçek bir commit olmalı).
- [ ] **Step 2: Arka planda çalıştır** — `PYTHONIOENCODING=utf-8 python -m scripts.build_demo > benchmark/results/build_demo.log 2>&1` (arka plan; hedef başına 1–3 dk, Kepler-22 daha uzun). Hata olursa aynı komut kaldığı yerden devam eder.
- [ ] **Step 3: Rolleri doğrula** — betiğin sonundaki tablo: her hedefin `status_code`'u `expect` kümesinde. Değilse **dur**: benzer bir hedef öner (dev tur 5 sonuçlarından; test yarısından değil), kullanıcıya söyle, `--only` ile yalnız onu üret.
- [ ] **Step 4: Boyutları doğrula** — `du -sh demo` < 15 MB, her `package.json` < 1.5 MB; `grep -rl "observations\|C:\\\\" demo/*/package.json` boş; `grep -r "$GEMINI_API_KEY" demo` boş (anahtar değeri kabukta okunarak, ekrana basılmadan).
- [ ] **Step 5: Commit** — `git add demo && git commit -m "data(demo): altı hedef için kayıtlı analiz paketleri"`

---

### Görev 12: Uçtan uca doğrulama, README

**Files:**
- Modify: `README.md`, `README.en.md` ("Web interface" bölümü + "Run locally" 3 adım + ekran görüntüleri)
- Create: `docs/images/web-analysis.png`, `docs/images/web-benchmark.png`, `docs/images/web-how-it-works.png`

- [ ] **Step 1: Tam doğrulama** — `python -m pytest -q` (önceki 220 + yeni testler yeşil); `cd web && npm test && npm run typecheck && npm run build`.
- [ ] **Step 2: Tarayıcı duman testi** — `npm run dev` (arka planda); yerleşik tarayıcıda: her altı hedef açılır, konsolda hata yok; EN↔TR geçişi her sayfada çalışır; koyu/açık tema; Python servisi durdurulunca `ApiUnavailable` görünür; `/analysis/yok` 404.
- [ ] **Step 3: Ekran görüntüleri** — 1440×900, açık tema: Kepler-22 analizi, KOI-1811 analizi (fark görüntüsü hikâyesi), ölçüt sayfası, nasıl çalışır. `antislop` kontrol listesiyle gözden geçir; sorun varsa düzelt ve yeniden al.
- [ ] **Step 4: README** — iki dilde: ne olduğu (iki cümle), ekran görüntüleri, "Run locally": `pip install -r requirements.txt`, `cd web && npm install`, `npm run dev` → `http://localhost:3000`; anahtar gerekmediği notu. Ekran kaydını kullanıcı alır (README'de yer tutucu yok).
- [ ] **Step 5: Commit** — `git commit -m "docs(readme): web arayüzü, ekran görüntüleri ve yerelde çalıştırma"`

---

## Açık karar (kullanıcıya plan teslimiyle soruluyor)

`astro_agent` ve PDF notu Türkçe üretiyor; arayüz varsayılanı İngilizce. Plandaki varsayılan: dil modeli metni ve PDF **olduğu gibi Türkçe** kalır, arayüzde "Turkish" etiketiyle gösterilir (Gemini çağrı sayısı değişmez). Alternatif: `generate_astrophysics_report`'a `language` parametresi eklenip demo için İngilizce üretmek (çekirdeğe küçük bir ekleme; çağrı sayısı aynı kalır, Türkçe metin olmaz) ya da iki dilde üretmek (çağrı sayısı iki katı). Seçime göre Görev 4 güncellenir.
