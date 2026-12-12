# AstrAI D — Yaşanabilirlik Önceliklendirme Modülü — Uygulama Planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** NASA Exoplanet Archive'daki bilinen gezegenler için belirsizlikleri Monte Carlo ile yayarak P(HZ), P(kayalık), TSM/ESM ve JWST atmosfer durumunu hesaplayan; her gezegene T0–T4 öncelik seviyesi ve uyarı etiketleri veren, asla "yaşanabilir" demeyen bir modül kurmak.

**Architecture:** `astrai/habitability/` paketi. Akış: katalog çekme → split-normal örnekleme → fizik fonksiyonları (HZ, kompozisyon, TSM/ESM) → JWST sonuç dosyası birleştirme → seviye kuralları → Parquet + Markdown çıktı. Kararlar `astrai.core.verdict.Check` ile kaydedilir.

**Tech Stack:** Python 3.14, numpy, pandas, requests (mevcut), PyYAML, pytest. PyYAML yoksa `requirements.txt`'e eklenir; tek yeni bağımlılık budur.

**Spec:** `docs/superpowers/specs/2026-12-12-astrai-roman-genisleme-design.md` (§6)

## Global Constraints

- Bağımlılık: B planı tamamlanmış (`astrai.core.verdict`).
- Dal: `feat/yasanabilirlik`. **Asla push yapılmaz.**
- Monte Carlo örnek sayısı `N_SAMPLES = 4000`, `rng = np.random.default_rng(seed)`, varsayılan `seed = 0`. Aynı girdi + seed → birebir aynı çıktı.
- Eksik değer **asla dolgu sayıyla** doldurulmaz: ilgili olasılık `None` olur, gerekçeye "ölçülmedi" yazılır.
- Hata payı yoksa nokta değer kullanılır ve `no_uncertainty` etiketi eklenir.
- Yasaklı çıktı kelimeleri (seviye adları, gerekçeler, etiketler, Markdown raporu): `yaşanabilir`, `habitable`, `yaşam`, `life`, `onaylı`, `confirmed` (büyük/küçük harf duyarsız). İzinli ifade: "atmosfer karakterizasyonu önceliği".
- Fizik sabitleri tek yerde (`astrai/habitability/constants.py`). Her katsayının yanında kaynak yorumu.
- Her task sonunda `python -m pytest -q` (çevrimdışı) yeşil. Ağ testleri `@pytest.mark.live`.

## Review Focus

1. **Yalnızca M·sin(i) bilinen RV gezegeni** (yarıçap yok) → P(kayalık) kütle eşiğinden hesaplanır, `msini_only` etiketi eklenir. Kütle alt sınır olduğu için P(kayalık) en fazla bir üst tahmindir; gerekçede yazar. (Task D3 testi)
2. **Kopparapu aralığı dışındaki yıldız** (Teff < 2600 K ya da > 7200 K) → HZ yine hesaplanır, `hz_extrapolated` etiketi eklenir. (Task D3 testi)
3. **`pl_insol` yok ama `pl_orbsmax` ve `st_lum` var** → akı L/a²'den hesaplanır. `st_lum` de yoksa R²·(T/5772)⁴'ten. Hiçbiri yoksa P(HZ) = None → T1. (Task D3 testi)
4. **JWST YAML'ında katalogda bulunmayan gezegen adı** (yazım farkı: "TRAPPIST-1 b" / "TRAPPIST-1b") → adlar normalize edilerek eşleştirilir (boşluk, tire, büyük/küçük harf). Yine eşleşmezse yükleme `ValueError` ile durur, sessizce atlanmaz. (Task D5 testi)
5. **Negatif ya da sıfır alt hata** (`pl_radeerr2 = 0` ya da pozitif işaretli) → mutlak değer alınır. Sıfırsa o taraf nokta kabul edilir ve `no_uncertainty` etiketi eklenir. (Task D2 testi)

---

### Task D1: Katalog çekme

**Files:**
- Create: `astrai/habitability/__init__.py`, `astrai/habitability/catalog.py`
- Test: `tests/habitability/__init__.py`, `tests/habitability/test_catalog.py`

**Interfaces:**
- Produces:
  - `COLUMNS = ["pl_name","hostname","pl_rade","pl_radeerr1","pl_radeerr2","pl_bmasse","pl_bmasseerr1","pl_bmasseerr2","pl_bmassprov","pl_orbper","pl_orbsmax","pl_orbsmaxerr1","pl_orbsmaxerr2","pl_insol","pl_insolerr1","pl_insolerr2","st_teff","st_tefferr1","st_tefferr2","st_rad","st_raderr1","st_raderr2","st_mass","st_masserr1","st_masserr2","st_lum","st_lumerr1","st_lumerr2","sy_dist","sy_jmag","sy_kmag","disc_facility"]`
  - `fetch_pscomppars(cache: Path = Path("data/habitability/pscomppars.csv"), refresh: bool = False) -> pd.DataFrame`: TAP sync, CSV. `refresh=False` ve dosya varsa önbellekten okur. Çekme tarihi `cache.with_suffix(".meta.json")` dosyasına yazılır.
  - `pl_bmassprov` değerleri (`"Mass"`, `"Msini"`, `"M-R relationship"` vb.) olduğu gibi korunur.

- [ ] **Step 1: Failing tests:** `test_reads_cache_without_network` (geçici CSV, `requests.get` çağrılırsa hata fırlatan sahte); `@pytest.mark.live test_fetch_has_columns` (gerçek çekme, `set(COLUMNS) <= set(df.columns)`, `len(df) > 5000`).
- [ ] **Step 2–4:** FAIL → uygula → PASS.
- [ ] **Step 5:** `.gitignore`'a `data/habitability/*.csv`. `git commit -m "feat(habitability): pscomppars çekme"`

### Task D2: Split-normal örnekleyici

**Files:**
- Create: `astrai/habitability/sampling.py`
- Test: `tests/habitability/test_sampling.py`

**Interfaces:**
- Produces:
  - `sample_split_normal(value: float | None, err_plus: float | None, err_minus: float | None, n: int, rng: np.random.Generator, positive: bool = True) -> tuple[np.ndarray | None, bool]`: `(örnekler, no_uncertainty)`. `value` None/NaN → `(None, False)`. Hatalar mutlak değere çevrilir. İki hata da yok ya da sıfır → `n` adet sabit değer ve `True`. Tek taraf yoksa diğer taraf simetrik kullanılır ve `True`. Örnekleme: olasılık σ₋/(σ₋+σ₊) ile alt yarı-normal, kalanı üst yarı-normal. `positive` ise ≤ 0 örnekler, ≤ 0 olmayan örnekler arasından yeniden çekilir (en fazla 10 tur, sonra `np.nextafter(0, 1)`).
  - `sample_planet(row: pd.Series, n: int = 4000, seed: int = 0) -> dict`: Anahtarlar `rade, mass, a, insol, teff, rstar, mstar, lum` (her biri dizi ya da None) ve `flags: set[str]`. `st_lum` log10(L/L☉) olarak gelir, örnekleme log uzayda yapılır, sonra 10^x alınır. Bu sütun `positive=False`.

- [ ] **Step 1: Failing tests:**
  - `test_symmetric_moments` (value=1, ±0.1, n=200k → ortalama 1±0.002, std 0.1±0.002).
  - `test_asymmetric_median` (value=1, +0.3/−0.1 → medyan ≈ 1 (±0.01); %84 − %50 ≈ 0.3 (±0.01); %50 − %16 ≈ 0.1 (±0.01)).
  - `test_missing_value_none`.
  - `test_zero_errors_flag` (→ sabit dizi + True).
  - `test_positive_truncation` (value=0.05, ±0.1 → tüm örnekler > 0).
  - `test_deterministic_seed`.
- [ ] **Step 2–5:** FAIL → uygula → PASS → `git commit -m "feat(habitability): split-normal Monte Carlo örnekleyici"`

### Task D3: Fizik fonksiyonları (HZ, kompozisyon, akı)

**Files:**
- Create: `astrai/habitability/constants.py`, `astrai/habitability/physics.py`
- Test: `tests/habitability/test_physics.py`

**Interfaces:**
- Produces (`constants.py`):
  - `KOPPARAPU_2014` (1 M⊕; S_eff = S☉ + aT + bT² + cT³ + dT⁴, T = Teff − 5780):
    - `recent_venus = (1.776, 2.136e-4, 2.533e-8, -1.332e-11, -3.097e-15)`
    - `runaway_greenhouse = (1.107, 1.332e-4, 1.580e-8, -8.308e-12, -1.931e-15)`
    - `maximum_greenhouse = (0.356, 6.171e-5, 1.698e-9, -3.198e-12, -5.575e-16)`
    - `early_mars = (0.320, 5.547e-5, 1.526e-9, -2.874e-12, -5.011e-16)`
    
    Yorumda: "Kopparapu et al. 2014, ApJL 787 L29, Tablo 1; uygulamadan önce makaledeki tabloyla doğrula". Geçerlilik `TEFF_RANGE = (2600.0, 7200.0)`.
  - `R_SUN_AU = 0.00465047`, `TEFF_SUN = 5772.0`, `RADIUS_ROCKY_ONLY = 1.6`, `RADIUS_SUBNEPTUNE_MAX = 2.5`, `MASS_ROCKY_ONLY = 3.0` (M⊕, HWC muhafazakâr eşiği).
- Produces (`physics.py`, hepsi vektörel):
  - `seff(teff: np.ndarray, boundary: str) -> np.ndarray`.
  - `insolation(insol, a, lum, rstar, teff) -> tuple[np.ndarray | None, str]`: Öncelik `insol` > `lum/a²` > `rstar²(teff/5772)⁴/a²`. İkinci değer kullanılan yöntemin adı.
  - `p_in_hz(S: np.ndarray, teff: np.ndarray, kind: str) -> float`: `kind="conservative"`: runaway ≤ … ≤ maximum. `kind="optimistic"`: recent_venus ≤ … ≤ early_mars. Sonuç S_eff_outer ≤ S ≤ S_eff_inner olan örnek oranı.
  - `rocky_radius_limit(mass: np.ndarray) -> np.ndarray` = `1.07 * mass ** (1/3.7)` (Zeng vd. 2016, CMF = 0, saf silikat üst sınırı).
  - `p_rocky(rade, mass, mass_is_msini: bool) -> tuple[float | None, set[str]]`:
    - ikisi de var → P(rade ≤ rocky_radius_limit(mass))
    - yalnız rade → P(rade ≤ 1.6)
    - yalnız mass → P(mass ≤ 3.0); `mass_is_msini` ise `msini_only` etiketi
    - hiçbiri → None
  - `p_subneptune_zone(rade) -> float | None` = P(1.6 < rade ≤ 2.5).
  - `teq(teff, rstar, a, albedo=0.0) -> np.ndarray` = teff·√(rstar·R_SUN_AU/(2a))·(1 − albedo)^(1/4).

- [ ] **Step 1: Failing tests:**
  - `test_seff_sun` (`seff(5780, "runaway_greenhouse") == 1.107`, `seff(5780, "maximum_greenhouse") == 0.356`).
  - `test_earth_in_conservative_hz` (S=1, Teff=5772 nokta dizisi → `p_in_hz == 1.0`).
  - `test_venus_outside_conservative_inside_optimistic` (S=1.91 → conservative 0, optimistic 0; S=1.5 → conservative 0, optimistic 1).
  - `test_insolation_fallback_order` (her yöntem dalı için beklenen ad).
  - `test_rocky_limit_earth` (`rocky_radius_limit(1.0) == 1.07`).
  - `test_p_rocky_branches` (dört dal + `msini_only`).
  - `test_teq_earth` (Teff=5772, R=1, a=1 → 278 ± 2 K).
- [ ] **Step 2:** → FAIL.
- [ ] **Step 3:** Uygula. Kopparapu katsayılarını makale tablosuyla karşılaştır (elle ya da güvenilir bir ikincil kaynakla). Bir fark varsa makaledekini kullan ve testi güncelle.
- [ ] **Step 4–5:** → PASS → `git commit -m "feat(habitability): HZ, kompozisyon ve akı fizik fonksiyonları"`

### Task D4: Gözlenebilirlik metrikleri (TSM, ESM)

**Files:**
- Create: `astrai/habitability/observability.py`
- Test: `tests/habitability/test_observability.py`

**Interfaces:**
- Produces:
  - `TSM_SCALE = [(1.5, 0.190), (2.75, 1.26), (4.0, 1.28), (10.0, 1.15)]` (yarıçap üst sınırı, ölçek; Kempton vd. 2018 Tablo 1).
  - `TSM_THRESHOLD = [(1.5, 10.0), (10.0, 90.0)]` (yarıçap < 1,5 için 10, 1,5–10 için 90).
  - `tsm(rade, mass, teq, rstar, jmag) -> float | None` = ölçek·rade³·teq/(mass·rstar²)·10^(−jmag/5). Birimler: rade, mass Dünya; rstar Güneş; teq K, `physics.teq(albedo=0)` ile (Kempton'un tam dağılım, sıfır albedo tanımı). Medyan girdilerle hesaplanır. Kütle yoksa None ve `tsm_no_mass` etiketi (kütle-yarıçap ilişkisiyle tahmin **yapılmaz**).
  - `esm(rade, rstar, teq, teff, kmag) -> float | None` = 4.29e6·B(7.5 µm, 1.10·teq)/B(7.5 µm, teff)·(rade·R⊕/(rstar·R☉))²·10^(−kmag/5). B, Planck fonksiyonu.
  - `jwst_observable(rade, tsm_value, esm_value) -> bool`: TSM eşiği aşılıyorsa ya da (rade < 1.5 ve ESM ≥ 7.5) ise True.

- [ ] **Step 1: Failing tests:**
  - `test_tsm_scale_bins` (rade = 1.0, 2.0, 3.0, 5.0 için doğru ölçek).
  - `test_tsm_no_mass_none`.
  - `test_esm_positive_finite`.
  - `test_jwst_observable_threshold` (küçük gezegende TSM = 11 → True, 9 → False).
  - `test_tsm_reference_value`: TRAPPIST-1 b yayımlanmış parametreleriyle (testte sabit: rade = 1.116, mass = 1.374, rstar = 0.1192, teff = 2566, a = 0.01154 AU, J = 11.354) hesaplanan TSM'yi **bir kez** hesapla ve yaz, sonra test o değeri sabitlesin (`rel=1e-6`). Ayrıca literatürle kabaca tutarlı olduğunu kontrol et: 10 < TSM < 60. Değilse dur ve raporla.
- [ ] **Step 2–5:** FAIL → uygula → PASS → `git commit -m "feat(habitability): TSM ve ESM"`

### Task D5: JWST atmosfer sonuçları dosyası

**Files:**
- Create: `data/jwst_atmosphere_results.yaml`, `astrai/habitability/jwst.py`
- Test: `tests/habitability/test_jwst.py`

**Interfaces:**
- Produces:
  - YAML şeması (liste): `planet: str`, `program: str`, `result: one of [no_thick_atmosphere, atmosphere_detected, inconclusive]`, `constraint: str` (Türkçe kısa; ne dışlandı ya da ne tespit edildi), `refs: list[str]` (arXiv ID ya da DOI), `checked: str` (YYYY-MM-DD).
  - İlk kayıtlar (her biri `checked: 2026-12-12`, ve dosya başında "Kaynakları kullanmadan önce makalelerden doğrula" yorumu):
    - `GJ 3929 b` — Rocky Worlds DDT — `no_thick_atmosphere` — "Büyük ihtimalle çıplak kaya; ince atmosfer tamamen dışlanmadı" — `arXiv:2606.07511`
    - `LTT 1445 A b` — Rocky Worlds DDT — `no_thick_atmosphere` — "pCO₂ < 0,6 mbar, yüzey basıncı ≲ 0,1 bar" — `arXiv:2611.17300`
    - `TRAPPIST-1 b` — termal faz eğrisi — `no_thick_atmosphere` — "Termal faz eğrisi neredeyse havasız bir yüzeyle uyumlu" — `arXiv:2508.12865`
    - `TRAPPIST-1 c` — `no_thick_atmosphere` — "Çıplak kaya ya da yalnızca ince CO₂/O₂ atmosferi" — `arXiv:2606.07511`
    - `K2-18 b` — `atmosphere_detected` — "CH₄ ~4σ; CO₂ ve DMS için sağlam kanıt yok (bağımsız yeniden analizler)" — `arXiv:2501.18477`
  - `normalize_name(s: str) -> str`: küçük harf, boşluk/tire/alt çizgi kaldırılmış.
  - `load_jwst(path: Path, catalog_names: Iterable[str]) -> dict[str, dict]`: Normalize adla katalog adına eşler. Eşleşmeyen kayıt → `ValueError(f"Katalogda yok: {planet}")`. Bilinmeyen `result` değeri → `ValueError`.

- [ ] **Step 1: Failing tests:** `test_normalize` ("TRAPPIST-1 b" == "trappist1b"); `test_unmatched_raises`; `test_bad_result_raises`; `test_seed_file_loads` (gerçek YAML + bu beş adı içeren sahte katalog listesi).
- [ ] **Step 2–5:** FAIL → uygula → PASS → `git commit -m "feat(habitability): JWST atmosfer sonuçları dosyası"`

### Task D6: Seviye kuralları

**Files:**
- Create: `astrai/habitability/tiers.py`
- Test: `tests/habitability/test_tiers.py`

**Interfaces:**
- Consumes: D2–D5 çıktıları, `astrai.core.verdict.Check, CheckResult, Effect`.
- Produces:
  - `class Tier(Enum)` (`code`, `tr`):
    - `T0=("T0","Elenmiş (yüksek güven)")`
    - `T1=("T1","Yetersiz veri / belirsiz")`
    - `T2=("T2","İyimser HZ adayı, bileşim belirsiz")`
    - `T3=("T3","Kayalık HZ adayı")`
    - `T4=("T4","JWST atmosfer kısıtı mevcut")`
  - `@dataclass class PlanetAssessment`: `pl_name: str; tier: Tier; p_hz_cons: float | None; p_hz_opt: float | None; p_rocky: float | None; p_subneptune: float | None; tsm: float | None; esm: float | None; jwst_observable: bool; jwst: dict | None; flags: set[str]; reasons: list[str]; checks: list[Check]`.
  - `assess(row: pd.Series, jwst: dict | None, n: int = 4000, seed: int = 0) -> PlanetAssessment`. Kural sırası (ilk eşleşen kazanır):
    1. `jwst` kaydı var → T4 (gerekçe: `constraint` metni + "atmosfer karakterizasyonu önceliği: sonuç mevcut")
    2. P(HZ_opt) None **ya da** (p_rocky None **ve** p_subneptune None) → T1 ("ölçülmedi: ...")
    3. P(rade ≤ 2.5) < 0.05 (rade varsa) **ya da** P(HZ_opt) < 0.05 → T0
    4. P(HZ_cons) ≥ 0.5 **ve** p_rocky ≥ 0.7 → T3
    5. P(HZ_opt) ≥ 0.5 **ve** P(rade ≤ 2.5) ≥ 0.5 (rade yoksa p_rocky ≥ 0.5) → T2
    6. aksi halde T1 ("belirsiz")
  - Etiketler:
    - `m_dwarf` (medyan Teff < 3900)
    - `msini_only`
    - `no_uncertainty`
    - `hz_extrapolated`
    - `possible_subneptune` (p_subneptune ≥ 0.3)
    - `jwst_observable`
    - `tsm_no_mass`
    - `insol_from_lum` / `insol_from_teff` (D3'teki yöntem adı)
  - `FORBIDDEN = ("yaşanabilir", "habitable", "yaşam", "life", "onaylı", "confirmed")`. `assess` dönmeden önce `tier.tr`, `reasons` ve `flags` içinde bunları büyük/küçük harf duyarsız arar, bulursa `AssertionError`.

- [ ] **Step 1: Failing tests** (sabit satırlarla, ağ yok):
  - `test_earth_twin_T3` (rade = 1.0 ± 0.05, mass = 1.0 ± 0.1, insol = 1.0 ± 0.05, Teff = 5772 → T3).
  - `test_hot_jupiter_T0` (rade = 12, insol = 500 → T0).
  - `test_missing_insol_inputs_T1` (insol, a ve lum hepsi NaN → T1, gerekçede "ölçülmedi").
  - `test_optimistic_subneptune_T2` (rade = 2.2 ± 0.2, insol = 0.9, Teff = 3500 → T2, `m_dwarf` ve `possible_subneptune` etiketli).
  - `test_k2_18b_design_case` (K2-18 b benzeri: rade = 2.6, mass = 8.6, insol = 1.0, Teff = 3500 + jwst kaydı → T4; tüm metinlerde yasaklı kelime yok).
  - `test_jwst_entry_overrides` (Dünya ikizi + jwst kaydı → T4).
  - `test_deterministic`.
- [ ] **Step 2–5:** FAIL → uygula → PASS → `git commit -m "feat(habitability): T0–T4 seviye kuralları"`

### Task D7: Çalıştırıcı, çıktılar ve dokümantasyon

**Files:**
- Create: `astrai/habitability/run.py`
- Modify: `README.md` (yeni "Atmosfer karakterizasyonu önceliği (deneysel)" bölümü), `README.en.md`
- Test: `tests/habitability/test_run.py`

**Interfaces:**
- Produces:
  - `python -m astrai.habitability.run [--refresh] [--seed 0] [--out data/habitability]`:
    - `tiers.parquet`: `PlanetAssessment` alanları. `flags` noktalı virgülle birleşik metin, `checks` JSON metni.
    - `tiers_summary.md`: Seviye sayıları; T3 ve T4 tabloları (ad, P(HZ_cons), P(kayalık), TSM, ESM, etiketler, gerekçe); katalog çekme tarihi; uyarı paragrafı ("Bu seviyeler atmosfer karakterizasyonu önceliğidir; hiçbir gezegen için yüzey koşulu ya da biyolojik bir sonuç ifade etmez.").
  - `run_all(df: pd.DataFrame, jwst: dict, seed: int = 0) -> pd.DataFrame`.

- [ ] **Step 1: Failing tests:** `test_run_all_small` (5 satırlık sabit DataFrame → 5 satır, `tier` kolonu geçerli kodlar); `test_summary_has_no_forbidden_words` (üretilen Markdown'da `FORBIDDEN` kelimelerinin hiçbiri yok, uyarı paragrafı **hariç tutulmadan**. Uyarı metni de yasaklı kelime içermeyecek biçimde yazılmıştır).
- [ ] **Step 2–4:** FAIL → uygula → PASS.
- [ ] **Step 5 (ağ):** `python -m astrai.habitability.run --refresh`. Kontrol: toplam satır > 5000; T3 sayısı 5–60 aralığında (PHL HWC muhafazakâr listesi 29 gezegen; büyük sapma bir hataya işaret eder, dur ve raporla); beş JWST kaydının hepsi T4.
- [ ] **Step 6:** README bölümü: yöntem (Kopparapu 2014, Zeng 2016, Kempton 2018), seviye tanımları, ne yapmadığı, yeniden üretim komutu, JWST YAML'ının elle güncellendiği. `git commit -m "feat(habitability): çalıştırıcı, çıktılar ve README"`
