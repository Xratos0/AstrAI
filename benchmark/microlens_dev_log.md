# Mikromercek kör benchmark günlüğü

Test ve 2018 dış testi yalnızca `--final` ile koşar; her koşu aşağıya bir satır ekler.

## Tur 0 — başlangıç (dev)

Ağır geçiş: Colab, 15.000 olay (`benchmark/microlens_results/microlens_all.jsonl`, sürüm
kontrolü dışında); bölümler train 8918 / dev 2997 / test 3085, hatalı satır 0. Model yalnız
train bölümünün tam kesit özniteliklerinden eğitildi (XGBoost 400 ağaç, derinlik 5, izotonik
kalibrasyon). Eşikler başlangıç değerleri: `EVENT_DCHI2 = 50`, `VARIABLE_PROB = 0.5`,
`ANOMALY_PROB = 0.5`, `ANOMALY_MIN_RUN = 3`, `SHORT_TE_DAYS = 2`, `MIN_PEAK_COVERAGE = 0.3`,
`MIN_EVENT_POINTS = 5`.

Komut: `python -X utf8 -m astrai.microlens.bench.evaluate --rows benchmark/microlens_results/microlens_all.jsonl --split dev`
(git 712d02b).

| metrik | değer | %95 GA (grup bootstrap, 1560 grup) |
|---|---|---|
| anomaly_recall | 0.374 | [0.344, 0.404] |
| planetary_recall | 0.374 | [0.344, 0.404] |
| single_false_anomaly | 0.019 | [0.011, 0.027] |
| variable_catch | 0.934 | [0.917, 0.949] |
| early_anomaly_rate | 0.041 | [0.030, 0.052] |
| ECE | 0.006 | — |

n = 2997, hata 0, boş 0, medyan süre 1.79 s.

Karışıklık (gerçek → statü):
- planetary_anomaly (976): KISA OLAY ADAYI 382, ANOMALİ ADAYI 365, ARTEFAKT ŞÜPHESİ 124, TEK MERCEK 103, OLAY YOK 2
- single_lens (1054): ARTEFAKT ŞÜPHESİ 460, KISA OLAY ADAYI 292, TEK MERCEK 251, OLAY YOK 31, ANOMALİ ADAYI 20
- variable_or_artifact (967): DEĞİŞEN YILDIZ 903, OLAY YOK 63, ARTEFAKT ŞÜPHESİ 1

Durma kuralı: karşılanmadı (anomaly_recall 0.374 < 0.80; single_false_anomaly ve
variable_catch sınır içinde).

## Tur 1 — ardışık artık kapısı 3 → 2, anomali olasılık eşiği 0,5 → 0,6

**Değişiklik:** `vetting.py`'de `ANOMALY_MIN_RUN = 3 → 2`, `ANOMALY_PROB = 0.5 → 0.6`.
Kural sırası ve statüler değişmedi (kapsama / sezon kenarı / olay içi nokta kapısı anomaliden
önce gelmeye devam ediyor; run = 1, yani tek aykırı nokta, anomali olamaz).

**Gerekçe (dev, tam kesit):** Gezegensel olayların %86'sı p(gezegensel) ≥ 0,5 alıyor ama yalnız
%41'i `max_resid_run ≥ 3`; kural 4'ün run kapısı sınıflandırıcının doğru kararlarının yarısını
siliyordu. run ≥ 2 gezegenlerin %57'sini, tek merceklerin %18'ini geçiriyor. Tüm artefakt
kapılarıyla birlikte run ≥ 2 eğrisi: p ≥ 0,5'te recall 0,480 / tek mercek yanlış anomali 0,047
(GA üst sınırı 0,05'i aşacak), p ≥ 0,6'da 0,451 / 0,029. İzotonik kalibrasyon yalnız 64 farklı
olasılık değeri üretiyor; 0,5 ile 0,6 arasında bir basamak var, 0,6–0,65 aynı platoda. Eşik bu
platonun alt ucu (0,6) seçildi; tek tek değer denenmedi.

| metrik | değer | %95 GA (grup bootstrap, 1560 grup) |
|---|---|---|
| anomaly_recall | 0.451 | [0.420, 0.479] |
| planetary_recall | 0.451 | [0.420, 0.479] |
| single_false_anomaly | 0.029 | [0.019, 0.040] |
| variable_catch | 0.934 | [0.917, 0.949] |
| early_anomaly_rate | 0.058 | [0.046, 0.070] |
| ECE | 0.006 | — |

n = 2997, hata 0, boş 0.

Karışıklık (gerçek → statü):
- planetary_anomaly (976): ANOMALİ ADAYI 440, KISA OLAY ADAYI 343, ARTEFAKT ŞÜPHESİ 124, TEK MERCEK 67, OLAY YOK 2
- single_lens (1054): ARTEFAKT ŞÜPHESİ 460, KISA OLAY ADAYI 282, TEK MERCEK 250, OLAY YOK 31, ANOMALİ ADAYI 31
- variable_or_artifact (967): DEĞİŞEN YILDIZ 903, OLAY YOK 63, ARTEFAKT ŞÜPHESİ 1

Durma kuralı: karşılanmadı (anomaly_recall 0.451 < 0.80).
