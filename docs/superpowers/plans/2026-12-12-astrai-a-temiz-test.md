# AstrAI A — v1 Dondurma ve Temiz Test Kümesi (test2) — Uygulama Planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Mevcut Kepler hattını `v1.0-kepler` olarak etiketlemek ve hiç bakılmamış 200 yeni KOI'den oluşan `test2` kümesinde **tek bakışlık**, temiz bir ölçüm almak.

**Architecture:** `benchmark/select_targets.py` dışlama listesi, farklı seed ve tek bölüm adı kazanır. `train_classifier.py` iki hedef dosyasının yıldızlarını eğitimden dışlar. `benchmark/runner.py` `--split test2` kabul eder. Sonuç `benchmark/rapor/data/test2.jsonl` olarak saklanır ve README'ye ayrı sütun olarak eklenir.

**Tech Stack:** Mevcut ortam (Python 3.14, lightkurve, xgboost, pandas, pytest). Yeni bağımlılık yok.

**Spec:** `docs/superpowers/specs/2026-12-12-astrai-roman-genisleme-design.md` (§7)

## Global Constraints

- Dal: `feat/temiz-test2`. **Asla push yapılmaz.**
- `test2` hedefleri `benchmark/targets.csv`'deki **hiçbir kepid** ile örtüşmez.
- `test2` seed'i: `20261212`. Kompozisyon: 120 CONFIRMED + 80 FALSE POSITIVE, mevcut tabakalama kuralları (`PERIOD_EDGES`, `MIN_PER_FP_FLAG = 20`).
- ML modeli `targets.csv` ∪ `targets_test2.csv` yıldızları dışlanarak yeniden eğitilir. **Bu, test2 koşusundan önce yapılır.**
- `test2` koşusu başladıktan sonra karar kodu, eşikler ve model **değiştirilmez**. Koşu bir kez yapılır. Hata veren hedefler `--resume` ile yeniden denenebilir, ama sonuç görüldükten sonra kod değişmez.
- Her task sonunda `python -m pytest` (çevrimdışı) yeşil.
- Kalıcı disk < 1 GB (test2 önbelleklenmez: `cache_dir=None`).

## Review Focus

1. **KOI havuzunda dışlamadan sonra yetersiz FP bayrağı** (ör. `co` için < 20) → `select_targets` `ValueError` fırlatır ve hangi bayrağın eksik olduğunu yazar, sessizce az seçmez. (Task A2 testi)
2. **Aynı yıldızın farklı KOI'si eski kümede** → yıldız (kepid) düzeyinde dışlanır, KOI düzeyinde değil. (Task A2 testi)
3. **`--split test2` ile eski `targets.csv` verilirse** (içinde test2 satırı yok) → runner 0 hedef bulduğunu söyleyip sıfırdan farklı kodla çıkar. (Task A3 testi)
4. **Yeniden eğitimden sonra eski dev/test sonuçlarını yeniden puanlama** → README'de eski sütunların eski modelle üretildiği not edilir; eski JSONL'ler silinmez. (Task A4)
5. **Koşu yarıda kesilirse** (Ctrl+C) → mevcut `_prune_results` davranışı korunur. Kalan hedeflerden devam eder, yırtık satır kalmaz. (Mevcut test; Task A3'te yeniden çalıştırılır)

---

### Task A1: v1 etiketi

**Files:** yok (git işlemi)

- [ ] **Step 1:** `python -m pytest -q` → yeşil (etiketlenen durum test geçen durum olmalı).
- [ ] **Step 2:** `git tag -a v1.0-kepler -m "Kepler kör ölçüt: test_v2 (iki bakış), dev_r5"` (push yok).
- [ ] **Step 3:** `git checkout -b feat/temiz-test2`

### Task A2: Dışlamalı ve tek bölümlü hedef seçimi

**Files:**
- Modify: `benchmark/select_targets.py`
- Test: `tests/test_benchmark_select.py`

**Interfaces:**
- Produces:
  - `select_targets(koi: pd.DataFrame, n_confirmed: int = 120, n_fp: int = 80, seed: int = 42, exclude_kepids: frozenset[int] = frozenset(), single_split: str | None = None) -> pd.DataFrame`. `exclude_kepids` uygunluk havuzundan **yıldız düzeyinde** çıkarılır (`best` hesaplanmadan önce). `single_split` verilirse tüm satırların `split` değeri o olur ve `_assign_split` çağrılmaz.
  - `_pick_fp` bayrak kotası dolmazsa `ValueError(f"Yetersiz FP havuzu: {flag} için {have}/{MIN_PER_FP_FLAG}")`.
  - CLI: `python -m benchmark.select_targets --seed 20261212 --exclude benchmark/targets.csv --single-split test2 --out benchmark/targets_test2.csv`. Argüman verilmezse bugünkü davranış ve çıktı yolu.

- [ ] **Step 1: Failing tests**
  - `test_exclude_kepids_removes_whole_star`: Sahte KOI tablosu, aynı kepid'de iki KOI. `exclude_kepids={kepid}` ile sonuçta o kepid yok.
  - `test_single_split_labels_all_rows`: `single_split="test2"` → `set(t["split"]) == {"test2"}`.
  - `test_insufficient_fp_flag_raises`: `co` bayraklı FP sayısı 19 → `pytest.raises(ValueError, match="co")`.
  - `test_default_call_unchanged`: Eski imzayla (`seed=42`) sahte tabloda çıktı, değişiklik öncesi kodun çıktısıyla aynı. Önce eski kodla bir sabit üret, testte karşılaştır.
- [ ] **Step 2:** `python -m pytest tests/test_benchmark_select.py -q` → yeni testler FAIL.
- [ ] **Step 3:** Parametreleri, hata mesajını ve CLI'yi ekle.
- [ ] **Step 4:** → PASS. `python -m pytest -q` yeşil.
- [ ] **Step 5 (ağ):** CLI'yi çalıştır, `benchmark/targets_test2.csv` üret. Doğrula: 200 satır, 120/80, `targets.csv` ile kepid kesişimi boş:
  `python -c "import pandas as pd;a=pd.read_csv('benchmark/targets.csv');b=pd.read_csv('benchmark/targets_test2.csv');print(len(b), b.koi_disposition.value_counts().to_dict(), len(set(a.kepid)&set(b.kepid)))"` → `200 {'CONFIRMED': 120, 'FALSE POSITIVE': 80} 0`
- [ ] **Step 6:** `git add benchmark/select_targets.py tests/test_benchmark_select.py benchmark/targets_test2.csv && git commit -m "feat(benchmark): dışlamalı test2 hedef seçimi"`

### Task A3: Eğitimden çift dışlama ve `--split test2`

**Files:**
- Modify: `train_classifier.py` (`main`), `benchmark/runner.py` (`main` choices, boş küme davranışı)
- Test: `tests/test_train_classifier.py`, `tests/test_benchmark_runner.py`

**Interfaces:**
- Produces:
  - `train_classifier.excluded_kepids(paths: list[Path]) -> set[int]`: Var olan dosyaların `kepid` birleşimi. Olmayan dosya sessizce atlanmaz, `FileNotFoundError`.
  - `main()` `[benchmark/targets.csv, benchmark/targets_test2.csv]` ile çağırır. `ml_training.json`'a `"excluded_kepids": 400` ve `"excluded_sources": [...]` yazılır.
  - `runner.main`: `--split` choices `["dev", "test", "test2"]`. `run_benchmark` filtre sonrası 0 hedefte `SystemExit("Bu bölümde hedef yok: <split> (<targets_csv>)")`.

- [ ] **Step 1: Failing tests**
  - `test_excluded_kepids_union` (iki geçici CSV → birleşim).
  - `test_excluded_kepids_missing_file_raises`.
  - `test_runner_empty_split_exits` (`targets.csv` benzeri geçici dosya, `split="test2"` → `pytest.raises(SystemExit)`).
- [ ] **Step 2:** → FAIL.
- [ ] **Step 3:** Uygula.
- [ ] **Step 4:** → PASS. `python -m pytest -q` yeşil.
- [ ] **Step 5 (ağ):** `python train_classifier.py`. `benchmark/ml_training.json`'da `excluded_kepids == 400` ve fiziksel `auc_test` 0,95–0,98 aralığında olmalı (eski 0,9676). Aralık dışıysa dur ve raporla.
- [ ] **Step 6:** `git commit -am "feat(ml): test2 yıldızlarını eğitimden dışla; runner test2 bölümü"`

### Task A4: Tek bakışlık test2 koşusu ve rapor

**Files:**
- Create: `benchmark/rapor/data/test2.jsonl`, `benchmark/rapor_test2/` (report çıktısı)
- Modify: `README.md` (Ölçüt Sonuçları tablosu), `README.en.md`, `docs/benchmark-writeup.md` (yeni §5b)

- [ ] **Step 1:** Koşu öncesi commit hash'ini not et: `git rev-parse --short HEAD`.
- [ ] **Step 2 (ağ, uzun):** `python -m benchmark.runner --split test2 --targets benchmark/targets_test2.csv --out benchmark/rapor/data/test2.jsonl --workers 4`. Hatalı satır varsa aynı komutla yeniden çalıştır (kod değiştirmeden).
- [ ] **Step 3:** `python -m benchmark.metrics --results benchmark/rapor/data/test2.jsonl` ve bootstrap CI (README'deki tek satırlık komut, `targets_test2.csv` ile). Çıktıyı kaydet.
- [ ] **Step 4:** `python -m benchmark.report --results benchmark/rapor/data/test2.jsonl --out benchmark/rapor_test2`
- [ ] **Step 5:** README tablosuna **"Test2 (temiz, tek bakış, kod `<hash>`)"** sütunu ekle. Altına iki not yaz: (a) test2 öncesi ML yeniden eğitildi, eski sütunlar eski modelle üretildi; (b) durma kuralı karşılandı mı, karşılanmadı mı (sonuç ne olursa olsun yazılır). Writeup'a aynı içerikle §5b ekle, İngilizce README'yi güncelle.
- [ ] **Step 6:** `python -m pytest -q` yeşil. `git add -A benchmark/rapor/data/test2.jsonl benchmark/rapor_test2 README.md README.en.md docs/benchmark-writeup.md && git commit -m "docs(benchmark): test2 temiz ölçüm sonuçları"`
