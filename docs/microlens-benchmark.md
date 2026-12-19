# Mikromercek kör benchmark'ı (taslak)

Durum: taslak. Dev turları (Tur 0–3) tamamlandı; test bölümüne 1 kez bakıldı (bkz. bölüm 6).
2018 dış testi ölçülmedi. Ayrıntılı tur kayıtları ve yeniden üretim komutları:
`benchmark/microlens_dev_log.md`.

Sistem bir ön eleme aracıdır: her olaya altı statüden birini verir (OLAY YOK, DEĞİŞEN YILDIZ,
ARTEFAKT ŞÜPHESİ, TEK MERCEK, KISA OLAY ADAYI, ANOMALİ ADAYI). Statüler aday üretir; bir olayın
ya da gezegenin varlığını kanıtlamaz.

## 1. Kurulum

### Veri

| kaynak | Hugging Face deposu | revizyon |
|---|---|---|
| mikromercek olayları (simülasyon) | `RGES-PIT/MachineLearning` | `a338d5bab441b5caf551d2fea9469aadfdc81ec1` |
| yanlış pozitifler (değişen yıldız / artefakt eğrileri) | `RGES-PIT/FalsePositives` | `d0354dcc2f9ed498e6eb62341e894614fac286e1` |

Sınıflar (gerçek RGES-PIT etiketlerinden; `astrai/microlens/data/rgespit.py`):

- `single_lens`: `RMDC26_1S1L_ML`.
- `planetary_anomaly`: iki mercekli olaylar (`RMDC26_1S2L_ML`, `RMDC26_2S2L_ML`). Seçim izin
  listesi: kütle oranı `Planet_q` sonlu, `ObsGroup_0_chi2 > 160` (`ANOMALY_CHI2_MIN`), kaynak tek
  yıldız (`EXCLUDE_BINARY_SOURCE`).
- `variable_or_artifact`: FalsePositives deposunun tüm türleri (fl, cv_dn, ell, dsct, ecl, rrlyrae,
  lpv, t2cep, hb, cep).
- `binary_star`: veride yok. İkili yıldız ayrımı ölçülmedi.

Alt küme: sınıf başına 5000 ML olayı (row group kümeleriyle, tohum 0) ve 5000 yanlış pozitif
(nesne başına, tohum 0); toplam 15.000 olay. Önbellek depo dışında geçici bir dizinde tutuldu
(≈ 5,9 GB).

### Bölmeler

Grup düzeyinde, deterministik (`sha1(20261212:<grup>)`, oranlar 0,6 / 0,2 / 0,2). Grup anahtarı ML
olaylarında `ml-<rgespit_event_id // 50>`, yanlış pozitiflerde `fp-<ad>`. Hedef tablosu:
`benchmark/microlens_targets_v2.csv` (sha256
`0983c6cf203262c14f6b8f9f93cf8433b3bf324fc2e5c93d702c44ca455159d7`).

| sınıf | train | dev | test |
|---|---|---|---|
| planetary_anomaly | 3007 | 976 | 1017 |
| single_lens | 2901 | 1054 | 1045 |
| variable_or_artifact | 3010 | 967 | 1023 |
| toplam | 8918 | 2997 | 3085 |

### Kesitler

Her olay için dört kesit: `full` (tüm eğri) ve gerçek t0'a göre `m5` / `0` / `p5` (t0 − 5, t0,
t0 + 5 gün; o zamana kadarki veri). Gerçek t0 yalnız kesit zamanını seçer, fite ya da modele girmez.
Train bölümünde yalnız `full`; yanlış pozitiflerde (t0 yok) yalnız `full`. 20 noktadan az kesit boş.

### Hat

1. Ağır geçiş (`bench/runner.py`): PSPL fiti (kapalı biçimli fs/fb, fb ≥ 0), dayanıklı yeniden fit
   (soft_l1) ve öznitelik sürümü 2 (14 sürüm 1 alanı + pencereli artık χ², 1 saatlik kutu dizisi,
   Gauss tümsek Δχ², dayanıklı fit alanları). Satır başına tek JSONL satırı; model yok.
2. Ucuz geçiş (`bench/evaluate.py`): XGBoost (400 ağaç, derinlik 5) + sınıf başına izotonik
   kalibrasyon, yalnız train `full` kesitlerinden; statü kuralları (`vetting.py`); ölçütler
   (`bench/metrics.py`).

Son eşikler: `EVENT_DCHI2 = 50`, `VARIABLE_PROB = 0.5`, `ANOMALY_PROB = 0.68`,
`ANOMALY_MIN_RUN = 2`, `ANOMALY_MIN_BINNED_RUN = 3`, `SHORT_TE_DAYS = 2`,
`MIN_PEAK_COVERAGE = 0.3`, `MIN_EVENT_POINTS = 5`.

### Komutlar

BLAS iş parçacığı 1 (`OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1`), `<önbellek>`
geçici dizin.

```
python -m astrai.microlens.bench.select --n-per-class 5000 --n-fp 5000 --cache-dir <önbellek> --out benchmark/microlens_targets_v2.csv
python -m astrai.microlens.bench.runner --targets benchmark/microlens_targets_v2.csv --split dev   --out benchmark/microlens_results/microlens_v2.jsonl --workers 6 --n-per-class 5000 --n-fp 5000 --cache-dir <önbellek>
python -m astrai.microlens.bench.runner --targets benchmark/microlens_targets_v2.csv --split train --out benchmark/microlens_results/microlens_v2.jsonl --workers 6 --n-per-class 5000 --n-fp 5000 --cache-dir <önbellek>
python -m astrai.microlens.bench.runner --targets benchmark/microlens_targets_v2.csv --split test  --out benchmark/microlens_results/microlens_v2.jsonl --workers 6 --n-per-class 5000 --n-fp 5000 --cache-dir <önbellek>
python -m astrai.microlens.bench.evaluate --rows benchmark/microlens_results/microlens_v2.jsonl --split dev --model-out models/microlens_xgb.joblib
```

Ağır geçiş yerel makinede koşuldu (2026-12-19, 6 işçi; dev 3972 s, train 7786 s, test 5377 s;
0 hatalı satır). Sürüm 1 ağır geçişi (`microlens_all.jsonl`, Tur 0–1) Colab'da koşuldu.

Planın `python -m astrai.microlens.classify --train` komutu yoktur. Tek olay CLI'sinin
(`python -m astrai.microlens.cli`) modeli `evaluate --split dev --model-out` ile üretilir; model
evaluate sırasında train satırlarından yeniden eğitilir.

### Sürümler

Python 3.14.7. `requirements-microlens.txt`'de sabit: xgboost 3.4.1, scikit-learn 1.9.1,
MulensModel 3.12.0, pyarrow 26.0.1, huggingface_hub 2.1.1. Kurulu ama sabitlenmemiş: numpy 2.5.3,
scipy 1.18.1, pandas 2.3.3. Öznitelik sürümü 2. Ağır geçiş
kodu `d4f5bef`; satır dosyası `da31272`'de izlenir.

## 2. Ölçütler

Hepsi `full` kesit statüsünden, hatasız ve boş olmayan satırlar üzerinde (`early_anomaly_rate`
hariç):

- `anomaly_recall`: gerçek sınıfı anomali (planetary_anomaly + binary_star) olan olaylardan
  ANOMALİ ADAYI alanların oranı. binary_star veride olmadığı için `anomaly_recall` =
  `planetary_recall`. Payda yalnız seçim izin listesindeki gezegensel olaylardır
  (`ObsGroup_0_chi2 > 160`, tek kaynak); tüm gezegensel olaylar üzerinden bir duyarlılık değildir.
- `single_false_anomaly`: single_lens olaylarından ANOMALİ ADAYI alanların oranı.
- `variable_catch`: variable_or_artifact olaylarından DEĞİŞEN YILDIZ alanların oranı.
- `early_anomaly_rate`: anomali olaylarından `0` kesitinde (gerçek t0'a kadarki veri) ANOMALİ
  ADAYI alanların oranı.
- ECE: kalibre olasılıkların en yüksek olasılık ECE'si (10 kutu).

Aralıklar: %95 grup bootstrap (2000 tekrar, bölme grubu yeniden örneklenir). Grup anahtarının
anlamı için bölüm 5.

Durma kuralı (plan): dev'de `anomaly_recall ≥ 0,80`, `single_false_anomaly ≤ 0,05`,
`variable_catch ≥ 0,90` birlikte; ya da 5 iyileştirme turu.

## 3. Dev sonuçları (Tur 0–3)

n = 2997 (dev), 1560 grup, hatalı satır 0. Tur 0–1 sürüm 1 öznitelikleri (`microlens_all.jsonl`),
Tur 2–3 sürüm 2 (`microlens_v2.jsonl`, train + dev satırları).

| tur | değişiklik | anomaly_recall | single_false_anomaly | variable_catch | early_anomaly_rate | ECE |
|---|---|---|---|---|---|---|
| 0 | başlangıç (p ≥ 0,5, run ≥ 3) | 0.374 [0.344, 0.404] | 0.019 [0.011, 0.027] | 0.934 [0.917, 0.949] | 0.041 [0.030, 0.052] | 0.006 |
| 1 | p ≥ 0,6, run ≥ 2 | 0.451 [0.420, 0.479] | 0.029 [0.019, 0.040] | 0.934 [0.917, 0.949] | 0.058 [0.046, 0.070] | 0.006 |
| 2 | öznitelik sürümü 2, binned ≥ 3 dalı (p ≥ 0,6) | 0.500 [0.471, 0.527] | 0.0446 [0.032, 0.058] | 0.934 [0.917, 0.949] | 0.069 [0.055, 0.083] | 0.013 |
| 3 | p ≥ 0,68 | 0.461 [0.432, 0.489] | 0.0266 [0.017, 0.037] | 0.934 [0.917, 0.949] | 0.057 [0.046, 0.070] | 0.013 |

Tur 3 eşiği aynı dev bölümündeki bir ızgaradan seçildi (kural: yanlış anomali %95 aralığının üst
sınırı < 0,05 iken en büyük anomaly_recall); Tur 3 sayıları bu seçim nedeniyle iyimser yönde
yanlıdır. Eşleşen yanlış alarm düzeyinde sürüm 2'nin sürüm 1'e kazancı ≈ 1–2 puan anomaly_recall
(Tur 1 0.451 / 0.029, Tur 3 0.461 / 0.027); fark aralıkların içinde.

Durma kuralı sağlanmadı (anomaly_recall 0,461 < 0,80). Tur 3'ten sonra durduruldu (5 turun 3'ü):
tam dev sürüm 2'de gezegensel–tek mercek sınıflandırıcı tavanı TPR@%5 FPR ham 0,613 / kalibre
0,578 (AUC 0,915 / 0,914); kural kapılarını (run ≥ 2 ya da binned ≥ 3) gezegensellerin %59,3'ü
geçiyor. Eşik değişikliği bu iki tavanın üstüne çıkamaz.

## 4. Kesit ve eğitim ayrıntıları

- Erken kesitler gerçek `t0lens1`'e göre alınır. İki mercekli olaylarda bu, birincil merceğin en
  yakın geçiş zamanıdır; zirve ya da anomali zamanı değildir.
- Model ve eşikler yalnız `full` kesit öznitelikleriyle eğitildi ve ayarlandı; erken kesitler
  aynı modelle değerlendirilir.
- Yanlış pozitiflerde erken kesit yoktur.
- C3 incelemesinde (1500/sınıf önbelleği) 94 olayın gerçek t0'ı veri aralığının dışında bulundu;
  bu olaylarda erken kesitler boş ya da statü ARTEFAKT ŞÜPHESİ. 5000/sınıf kümesinde bu sayı
  ölçülmedi.

## 5. Bilinen sınırlar

- **Ölçüt popülasyonu.** `anomaly_recall` yalnız `ObsGroup_0_chi2 > 160`, tek kaynaklı iki
  mercekli olaylar üzerindedir. İkili yıldız olayı yoktur; ikili yıldız ayrımı ölçülmedi.
- **`variable_catch` kısmen veri kaynağını ayırır.** Yanlış pozitif eğrileri RGES-PIT
  eğrilerinden sistematik olarak farklıdır:

  | | FP eğrileri | RGES-PIT eğrileri |
  |---|---|---|
  | medyan parlaklık | ~17 mag | ~22 mag |
  | hata çubuğu | 0,001–0,004 mag | 0,007–0,16 mag |
  | zaman aralığı | 982 gün | 1717 gün |
  | eğri başına nokta | ~54k | ~49,5k |

  Hata çubuğuyla ölçeklenen (`chi2_dof`, `peak_snr`, `delta_chi2_per_dof`) ve nokta yoğunluğuna
  bağlı (`exc_chi2_*`, `bump_dchi2`, `n_event_points`) öznitelikler kaynağı öğrenebilir.
  `variable_catch`'in ne kadarının kaynak farkından geldiği ölçülmedi.
- **`MIN_EVENT_POINTS = 5` hiç ayarlanmadı.** Tur 0–3'te dev'deki 1054 tek mercek olayının 460'ı
  ARTEFAKT ŞÜPHESİ statüsü aldı.
- **`max_resid_run` tüm bant üzerinden hesaplanır.** Gauss gürültüsünde ~46,5k noktalık bir eğride
  run ≥ 2 olasılığı eğri başına ≈ %16; dev'de tek merceklerin %18,0'ı run ≥ 2. Run ≥ 2 kapısı tek
  mercekler için gürültü tabanına yakındır; run sezon boşluklarının üzerinden de sayılır.
- **Bölme grubu row group değildir.** `ml-<id // 50>` 50 kimlikli bir bloktur; üst kaynak dosyada
  bir row group aynı kalandan (mod 16), aralarında 16 fark olan ~21 kimlik taşır. Grup başına
  ortalama 3,50 olay (5000/sınıf tablo, 2860 grup); train + dev'deki 2269 ML grubunun hiçbiri
  karışık sınıflı değil. Grup bootstrap aralığı olay düzeyindeki aralığa yakındır ve örnekleme
  kümelerini (row group) yeniden örneklemez. Test bakışında row group vekiline göre ek bir aralık
  raporlanır (`bench/rowgroups.py`, `evaluate --rowgroup-map`). Aynı row group'tan olayların
  bölümler arasında paylaşılmasının bir sızıntı yaratıp yaratmadığı ölçülmedi.
- **Önbellek anahtarı seçim sabitlerini içermez.** `ANOMALY_CHI2_MIN` ya da diğer seçim kuralları
  değişirse yeni bir önbellek dizini gerekir.
- **2018 dış testi** (microlensing-source.org veri yarışması): ölçülmedi.

## 6. Test (tek bakış)

Test bölümüne 1 kez bakıldı. Bakıştan önce test satırlarının etiketleri ve öznitelikleri hiçbir
eğitim, eşik seçimi ya da analizde kullanılmadı; eşikler dev'de sabitlendi (`ANOMALY_PROB = 0.68`,
`ANOMALY_MIN_RUN = 2`, `ANOMALY_MIN_BINNED_RUN = 3`).

Bakış kaydı (`benchmark/microlens_dev_log.md` son satır): 2026-12-19 08:37:59Z, git `369e7a5`,
çalışma ağacı temiz, öznitelik sürümü 2, n_train = 8918, n_test = 3085.
Satır dosyası `benchmark/microlens_results/microlens_v2.jsonl` sha256
`15d253523cca94a0ae2d8e43b1e5455fb89c75e93532b79003fe8a646f030265`; hedef tablosu
`benchmark/microlens_targets_v2.csv` sha256
`0983c6cf203262c14f6b8f9f93cf8433b3bf324fc2e5c93d702c44ca455159d7`. Ölçülen çıktılar:
`benchmark/microlens_results/microlens_v2_test_score.json` ve `microlens_v2_dev_score.json`.

Test: n = 3085, hatalı satır 0, boş satır 0; sınıf dağılımı planetary_anomaly 1017, single_lens
1045, variable_or_artifact 1023. Grup bootstrap: 1614 grup. Row group vekili (`rowgroup_ci`):
1696 küme, 2062 olay eşlendi, 1023 olay yedek anahtarla (grup anahtarı) kümelendi. Medyan
çalışma süresi 8,19 s/olay (dev: 6,20 s).

| ölçüt | dev (n = 2997) | test (n = 3085), %95 grup aralığı | test, %95 row group vekil aralığı |
|---|---|---|---|
| anomaly_recall (= planetary_recall) | 0.461 [0.432, 0.489] | 0.425 [0.398, 0.453] | [0.395, 0.454] |
| single_false_anomaly | 0.027 [0.017, 0.037] | 0.024 [0.015, 0.033] | [0.016, 0.033] |
| variable_catch | 0.934 [0.917, 0.949] | 0.939 [0.925, 0.953] | [0.924, 0.953] |
| early_anomaly_rate | 0.057 [0.046, 0.070] | 0.073 [0.057, 0.089] | [0.057, 0.090] |
| ECE | 0.013 | 0.011 | — |

Karışıklık matrisi (test, `full` kesit; satır = gerçek sınıf, sütun = statü):

| gerçek sınıf | ANOMALİ ADAYI | KISA OLAY ADAYI | ARTEFAKT ŞÜPHESİ | TEK MERCEK | OLAY YOK | DEĞİŞEN YILDIZ |
|---|---|---|---|---|---|---|
| planetary_anomaly (1017) | 432 | 355 | 158 | 69 | 2 | 1 |
| single_lens (1045) | 25 | 291 | 412 | 276 | 41 | 0 |
| variable_or_artifact (1023) | 0 | 0 | 0 | 1 | 61 | 961 |

Durma kuralı (`anomaly_recall ≥ 0,80`, `single_false_anomaly ≤ 0,05`, `variable_catch ≥ 0,90`
birlikte): sağlanmadı. `single_false_anomaly` (0,024) ve `variable_catch` (0,939) eşiği geçti;
`anomaly_recall` 0,425, eşik 0,80'in altında.

Test–dev farkı: `anomaly_recall` dev'de 0,461, test'te 0,425 (≈ 3,6 puan düşük). Tur 3 eşiği
dev'de seçildiği için dev sayıları iyimser yönde yanlıdır (bölüm 3); fark bu seçimle tutarlıdır.
İki aralık (dev [0,432, 0,489], test [0,398, 0,453]) kısmen örtüşür.

Test bölümüne bakış sayısı: 1. 2018 dış testi: ölçülmedi. Bölüm 5'teki sınırların hepsi test
sayıları için de geçerlidir.
