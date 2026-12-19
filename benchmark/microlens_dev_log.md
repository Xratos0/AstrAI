# Mikromercek kör benchmark günlüğü

Test ve 2018 dış testi yalnızca `--final` ile koşar; her koşu aşağıya bir satır ekler.

Durma kuralı (plan, değişmez): dev'de `anomaly_recall ≥ 0,80`, `single_false_anomaly ≤ 0,05` ve
`variable_catch ≥ 0,90` birlikte; ya da 5 iyileştirme turu.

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

**Gerekçe (dev, tam kesit; kayıtlı modelle):** Gezegensel olayların %86,2'si p(gezegensel) ≥ 0,5
alıyor ama yalnız %41,2'si `max_resid_run ≥ 3`; kural 4'ün run kapısı sınıflandırıcının doğru
kararlarının yarısını siliyordu. run ≥ 2 gezegenlerin %57,0'ını, tek merceklerin %18,0'ını
geçiriyor (run ≥ 3: %2,2; tek merceklerde p ≥ 0,5: %22,8). Gerçek `decide_microlens` hattıyla
(tüm artefakt kapıları dahil), %95 grup bootstrap aralıklarıyla:

| eşik çifti | anomaly_recall | single_false_anomaly |
|---|---|---|
| p ≥ 0,5, run ≥ 3 (Tur 0) | 0.374 [0.344, 0.404] | 0.019 [0.011, 0.027] |
| p ≥ 0,5, run ≥ 2 | 0.480 [0.451, 0.507] | 0.047 [0.035, 0.061] |
| p ≥ 0,6, run ≥ 2 (Tur 1) | 0.451 [0.420, 0.479] | 0.029 [0.019, 0.040] |

p ≥ 0,5'te single_false_anomaly'nin GA üst sınırı 0,061 > 0,05; bu yüzden eşik 0,6'ya
çekildi. İzotonik kalibrasyon kaba basamaklı (gezegensel + tek mercekte 61 farklı değer,
durma tablosu). 0,5 ile 0,6 arasındaki ve 0,6'nın üstündeki eşikler kayıtlı bir betikle
ölçülmedi; yalnız bu üç çift ölçüldü.

Yeniden üretim (paylar ve tablo; yalnız train → dev; JSONL'nin tüm satırları ayrıştırılır ama
test satırlarının etiketleri ve öznitelikleri kullanılmaz):
`python -X utf8 -m benchmark.microlens_dev_explore --rows benchmark/microlens_results/microlens_all.jsonl`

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

## Tur 1 sonrası durma kararı (tur 2–5 yapılmadı)

Kalan ucuz değişikliklerin hiçbiri anomaly_recall ≥ 0,80'e yaklaşamaz; iki bağımsız tavan var:

1. **Sınıflandırıcı ayrımı.** Dev tam kesitte gezegensel–tek mercek ROC'u (aşağıdaki tablo;
   TPR@x = yanlış pozitif oranı ≤ x iken en yüksek doğru pozitif oranı, tüm tek mercekler
   üzerinden, kural kapıları uygulanmadan). Kayıtlı model: AUC 0,904; kalibre olasılıkla TPR@5%
   0,514 (izotonik basamaklar: gezegensel + tek mercekte 61 farklı değer), ham booster skoruyla
   0,575. Denenen varyantların hiçbiri 0,59'u geçmiyor (ağaç sayısı/derinlik 800×4, 300×6;
   saklı fit/özniteliklerden türetilen 5 alan: `at_bound`, tE alt/üst sınır bayrakları,
   run/olay noktası oranı, pencere χ²/χ²_dof; 5 kat çapraz kat OOF izotonik). Kalibre TPR@5%'te
   en iyi varyant kayıtlı modelden en çok 0,07 yüksek; kural kapılarından önce bile 0,80'in çok
   altında kaldığı için hiçbiri uygulanmadı.
2. **Ardışık artık kapısı.** Dev gezegensel olayların 418/976'sı (%43) `max_resid_run = 1`.
   Tek aykırı nokta (kozmik ışın) kuralı run = 1'de anomaliyi yasaklıyor; run ≥ 2 kapısıyla
   recall olasılık eşiğinden önce 556/976 ≈ 0,57'de tavan yapıyor. Zirve kapsaması < 0,3 olan
   78 gezegen (2'si zaten olay kapısında OLAY YOK; olay kapısını geçen 76) de Review Focus #1
   gereği anomali olamaz.

Yeniden üretim (yalnız train → dev; test satırlarının etiketleri ve öznitelikleri kullanılmaz; ~30 s):
`python -X utf8 -m benchmark.microlens_dev_explore --rows benchmark/microlens_results/microlens_all.jsonl`

| varyant | AUC ham | TPR@3% ham | TPR@5% ham | AUC kalibre | TPR@3% kalibre | TPR@5% kalibre | farklı kalibre değer |
|---|---|---|---|---|---|---|---|
| kayıtlı model (classify.train) | 0.906 | 0.537 | 0.575 | 0.904 | 0.514 | 0.514 | 61 |
| 400×5 (taban) | 0.906 | 0.536 | 0.589 | 0.905 | 0.526 | 0.572 | 85 |
| 800×4 | 0.904 | 0.532 | 0.577 | 0.904 | 0.532 | 0.556 | 103 |
| 300×6 | 0.908 | 0.533 | 0.585 | 0.908 | 0.531 | 0.580 | 114 |
| +5 türetilmiş alan | 0.906 | 0.531 | 0.574 | 0.904 | 0.533 | 0.546 | 94 |
| 400×5, 5 kat OOF izotonik | 0.907 | 0.531 | 0.583 | 0.906 | 0.493 | 0.550 | 133 |

"400×5 (taban)" kayıtlı modelle aynı ayarları kullanır ama iş parçacığı sayısı (4 / 1) ve
kalibrasyon ayrımının etiket kodlaması farklı olduğu için birebir aynı model değildir; fark
ağaç ve kalibrasyon ayrımının rastlantısallığı ölçüsündedir. Kök neden paragrafındaki
`at_bound` / tE sınırı oranlarını da betik yazdırır.

Kök neden fit tarafında: PSPL fiti kısa sıçramalara kilitleniyor (dev'de `at_bound` — u0 ya da
tE sınırda — gezegenlerin %19'u, tek merceklerin %27'si; yalnız tE sınırda %12 / %12, çoğu
tE = 0,05 gün alt sınırı); gezegen sapması artıkta görünmüyor. Bu ancak yeni bir
ağır geçişle (ör. sapma bölgesi maskelenmiş ikinci fit ya da yeni artık öznitelikleri) çözülür.
Test bölümü skorlanmadı; test satırlarının etiketleri ve öznitelikleri kullanılmadı.

## Tur 2 — yerel ön deneme (go/no-go)

**Bu bir durma kuralı ölçümü değildir.** Yerel, sınırlı bir altkümede sürüm 1 ve sürüm 2
özniteliklerinin karşılaştırmasıdır; Tur 2'nin dev ölçümü yeni ağır geçişten
(`microlens_v2.jsonl`; yerel makinede koşuldu, bkz. sonraki bölüm) sonra tam dev bölümünde yapıldı. **Test bölümüne dokunulmadı:** hedef
tablosundaki test satırları her şeyden önce atıldı; test olayları hiçbir hesaba katılmadı (önbellek
akışı tüm olayları çözer, ama örneklenmemiş her olay ilk adımda atlanır; test olaylarının etiketi
ya da özniteliği hiçbir hesapta kullanılmadı). Eşikler ayarlanmadı (`ANOMALY_PROB = 0.6`,
`ANOMALY_MIN_RUN = 2`, `ANOMALY_MIN_BINNED_RUN = 3` başlangıç değeri).

**Değişiklik (kod):** dayanıklı PSPL yeniden fiti (`fit_pspl_robust`, soft_l1, f_scale 2σ) ve
öznitelik sürümü 2: sürüm 1'in 14 alanı aynen, ek olarak `exc_chi2_1h/3h/12h` (olay bölgesinde
1 sa / 3 sa / 12 sa pencerede Σr² − n en büyüğü), `binned_run_1h` (1 saatlik kutularda
z = ortalama(r)·√n, |z| > 3 aynı işaretli ardışık kutu dizisi, dört kutu fazının en büyüğü),
`bump_dchi2` (Gauss tümsek/çukur eklemenin Δχ² kazancı), `robust_log_tE`, `robust_at_bound`,
`dchi2_std_vs_robust`. Kural 4: olasılık ≥ 0,6 ve (`max_resid_run ≥ 2` ya da
`binned_run_1h ≥ 3`); alan yoksa (sürüm 1 satırı) ikinci dal kapalı.

**Veri:** yerel önbellek (sınıf başına 1500 ML + 1500 yanlış pozitif) ve
`benchmark/microlens_targets.csv` (aynı grup karması bölmesi). Tohum 0 ile sınıf başına 400
train; dev'de sınıf başına 300 hedeflendi ama yerelde daha az olduğu için gezegensel ve tek
mercekte dev'in tamamı alındı: train 400 / 400 / 400, dev 260 gezegensel / 279 tek mercek /
300 değişen (2039 olay), yalnız tam kesit. Sürüm 1 alanları sürüm 2'nin birebir alt kümesi
(2039/2039 eşit); bu yüzden tek hesapla iki sürüm karşılaştırıldı. Sınıflandırıcı her sürüm için
ayrı eğitildi (`classify.train`, aynı ayarlar).

Komut: `python -X utf8 -m benchmark.microlens_tur2_gonogo --workers 4` (4 işçi, BLAS iş
parçacığı 1). Duvar süresi 1920 s (32 dk; öznitelik hesabı 1917 s).

Gezegensel–tek mercek ayrımı (dev; TPR@x = yanlış pozitif oranı ≤ x iken en yüksek doğru
pozitif oranı, kural kapıları uygulanmadan):

| sürüm | AUC ham | TPR@3% ham | TPR@5% ham | AUC kalibre | TPR@3% kalibre | TPR@5% kalibre |
|---|---|---|---|---|---|---|
| v1 | 0.890 | 0.458 | 0.515 | 0.886 | 0.435 | 0.477 |
| v2 | 0.896 | 0.515 | 0.569 | 0.891 | 0.485 | 0.569 |

Mevcut eşiklerle `decide_microlens` (dev, tam kesit):

| sürüm, kural 4 kapısı | anomaly_recall | single_false_anomaly | variable_catch |
|---|---|---|---|
| v1, run ≥ 2 | 0.481 | 0.043 | 0.920 |
| v2, run ≥ 2 | 0.481 | 0.043 | 0.920 |
| v2, run ≥ 2 ya da binned ≥ 3 | 0.508 | 0.043 | 0.920 |

v1 ve v2'nin "run ≥ 2" satırlarının aynı çıkması rastlantı: 839 dev olayının 10'unda statü
farklı, değişimler oranlarda birbirini götürüyor. Olasılık kapısından önce: dev gezegenlerin
%57,3'ü run ≥ 2, %38,1'i binned ≥ 3, %60,0'ı ikisinden biri; tek merceklerde %18,6 / %1,8 /
%18,6 (binned dal tek mercekte yeni olay eklemiyor).

Süre (tam kesit, işçi başına tek iş parçacığı, 4 işçi eş zamanlı; medyan / ortalama): sürüm 1
1,80 / 1,95 s, sürüm 2 3,21 / 3,66 s, fark 1,33 / 1,71 s (neredeyse tamamı dayanıklı fit).
Dört kesitli dev olaylarında (tek süreç, 12 olay) oran ≈ 2,5.

Okuma: sürüm 2 kalibre TPR@5%'i yerel altkümede 0,477 → 0,569 (+0,09), binned dal anomaly_recall'u
0,481 → 0,508 yaptı, tek mercek yanlış anomali değişmedi. Örneklem küçük (260 / 279), aralık
verilmedi; bu yön göstergesidir. Tavan hâlâ 0,80'in çok altında (kapı tavanı %60). Karar yeni
ağır geçişe (yerelde koşuldu) ve tam dev ölçümüne bırakıldı; test bölümüne bakılmadı.

## Tur 2 — öznitelik sürümü 2 (dayanıklı fit, pencereli artıklar, binned kapı), yeni ağır geçiş

**Değişiklik:** dayanıklı PSPL yeniden fiti, pencereli artık öznitelikleri ve binned anomali kapısı
(kural 4: olasılık ≥ 0,6 ve `max_resid_run ≥ 2` ya da `binned_run_1h ≥ 3`). Kod: `10f88a5`,
`d989d48`, `d4f5bef`; ayrıntı ve go/no-go kararı yukarıdaki "Tur 2 — yerel ön deneme" bölümünde.
Eşikler değişmedi: `ANOMALY_PROB = 0.6`, `ANOMALY_MIN_RUN = 2`, `ANOMALY_MIN_BINNED_RUN = 3`.

**Ağır geçiş:** yerel makinede (Colab yalnız sürüm 1 geçişini, `microlens_all.jsonl`, koştu),
Colab koşusuyla aynı 15.000 olay kimliği ve aynı bölmelerle çalıştırıldı; 0 hata, dayanıklı
yeniden fit olay kesitlerinin %100'ünde kullanıldı. Test satırları ne eğitimde, ne eşik seçiminde,
ne de skorlamada kullanıldı. Ölçüm 11.915 satırlık train + dev kopyası üzerinde yapıldı.

Komutlar (2026-12-19, yerel saat; 6 işçi, BLAS iş parçacığı 1: `OMP_NUM_THREADS=1
OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1`; `<önbellek>` depo dışında geçici bir dizin, sınıf
başına 5000 ML + 5000 yanlış pozitif, ≈ 5,9 GB, RGES-PIT revizyonları `rgespit.REVISION` /
`REVISION_FP`):

```
python -m astrai.microlens.bench.runner --targets benchmark/microlens_targets_v2.csv --split dev   --out benchmark/microlens_results/microlens_v2.jsonl --workers 6 --n-per-class 5000 --n-fp 5000 --cache-dir <önbellek>
python -m astrai.microlens.bench.runner --targets benchmark/microlens_targets_v2.csv --split train --out benchmark/microlens_results/microlens_v2.jsonl --workers 6 --n-per-class 5000 --n-fp 5000 --cache-dir <önbellek>
python -m astrai.microlens.bench.runner --targets benchmark/microlens_targets_v2.csv --split test  --out benchmark/microlens_results/microlens_v2.jsonl --workers 6 --n-per-class 5000 --n-fp 5000 --cache-dir <önbellek>
```

| bölüm | başlangıç | bitiş | satır | süre |
|---|---|---|---|---|
| dev | 01:53:25 | 02:59:41 | 2997 | 3972 s |
| train | 02:59:41 | 05:09:30 | 8918 | 7786 s |
| test (yalnız öznitelik; skorlanmadı) | 05:11:28 | 06:41:08 | 3085 | 5377 s |

Koşular kod `d4f5bef` ile başladı; geçiş süresince ağır geçiş modüllerine (fit, features, runner,
cadence, schema, rgespit) dokunulmadı. Koşuda hedef tablosu geçici dizindeki bir dosyadan okundu;
izlenen `benchmark/microlens_targets_v2.csv` onun bayt bayt kopyasıdır (sha256
`0983c6cf203262c14f6b8f9f93cf8433b3bf324fc2e5c93d702c44ca455159d7`, train 8918 / dev 2997 /
test 3085). Aynı önbellekten
`python -m astrai.microlens.bench.select --n-per-class 5000 --n-fp 5000 --cache-dir <önbellek> --out <dosya>`
aynı sha256'lı tabloyu üretir (2026-12-19'da karşılaştırıldı). Satır dosyası `da31272`'de
izlenir. Kurulu sürümler `requirements-microlens.txt`'de sabit (xgboost 3.4.1, scikit-learn 1.9.1;
model evaluate sırasında yeniden eğitilir).

Komut: `python -X utf8 -m astrai.microlens.bench.evaluate --rows <train+dev satırları> --split dev`
(`<train+dev satırları>`: `microlens_v2.jsonl` içinde test bölümü koşusundan önce yazılmış ilk
11.915 satır = tüm train + dev satırları; ya da dosyadan `split` ∈ {train, dev} süzülerek elde edilir.
`--split dev` tam dosyada da yalnız train satırlarıyla eğitir ve yalnız dev satırlarını skorlar.)

**Dev ölçümü (n = 2997, 1560 grup, %95 grup bootstrap aralığı):**

| ölçüt | değer | %95 aralık |
|---|---|---|
| anomaly_recall | 0.500 | [0.471, 0.527] |
| single_false_anomaly | 0.0446 | [0.032, 0.058] |
| variable_catch | 0.934 | [0.917, 0.949] |
| early_anomaly_rate | 0.069 | [0.055, 0.083] |
| ECE | 0.013 | — |

Karışıklık özeti (gezegensel): 488 ANOMALİ ADAYI, 315 KISA OLAY ADAYI, 124 ARTEFAKT ŞÜPHESİ,
47 TEK MERCEK, 2 OLAY YOK. Tek mercek: 47 yanlış ANOMALİ ADAYI, 460 ARTEFAKT ŞÜPHESİ, 266 KISA OLAY
ADAYI, 250 TEK MERCEK, 31 OLAY YOK.

Okuma: Tur 1'e (0.451 / 0.029) göre anomaly_recall yükseldi ama tek mercek yanlış anomali oranı da
yükseldi (0.045, aralığın üst sınırı 0.058 > 0.05). Durma kuralı sağlanmadı (anomaly_recall
0.500 < 0.80). Test bölümüne bakılmadı.

## Tur 3 — anomali olasılık eşiği (ANOMALY_PROB 0,6 → 0,68)

**Değişiklik:** `vetting.ANOMALY_PROB` 0,6 → 0,68. `ANOMALY_MIN_RUN = 2` ve
`ANOMALY_MIN_BINNED_RUN = 3` aynı kaldı. Yalnız dev kullanıldı (test bölümüne bakılmadı); eğitim
Tur 2 ile aynı (train, tohum 0).

**Gerekçe:** (Eşik 0,68, Tur 3 sayılarını da veren aynı dev kümesindeki bir ızgaradan seçildi; bu yüzden Tur 3 sayıları hafif iyimserdir. Yansız değer tek test bakışından gelecek.) Tur 2'de tek mercek yanlış anomali oranının %95 aralığının üst sınırı 0,058 idi
(hedef < 0,05). Eşik tablosu (`python -X utf8 -m benchmark.microlens_dev_explore --rows <train+dev v2
satırları> --tur3-table`; MIN_RUN 2, dev, grup bootstrap %95 aralığı):

| ANOMALY_PROB | MIN_BINNED_RUN | anomaly_recall [%95 GA] | single_false_anomaly [%95 GA] |
|---|---|---|---|
| 0.6 | 2 | 0.507 [0.479, 0.535] | 0.047 [0.035, 0.061] |
| 0.6 | 3 | 0.500 [0.471, 0.527] | 0.045 [0.032, 0.058] |
| 0.64 | 2 | 0.492 [0.463, 0.520] | 0.044 [0.032, 0.057] |
| 0.64 | 3 | 0.486 [0.457, 0.513] | 0.042 [0.030, 0.054] |
| 0.66 | 2 | 0.491 [0.462, 0.519] | 0.044 [0.032, 0.057] |
| 0.66 | 3 | 0.485 [0.455, 0.513] | 0.042 [0.030, 0.054] |
| 0.68 | 2 | 0.466 [0.438, 0.493] | 0.027 [0.017, 0.037] |
| 0.68 | 3 | 0.461 [0.432, 0.489] | 0.027 [0.017, 0.037] |
| 0.7 | 2 | 0.431 [0.402, 0.461] | 0.009 [0.004, 0.016] |
| 0.7 | 3 | 0.427 [0.398, 0.456] | 0.009 [0.004, 0.016] |

Kural: yanlış anomali aralığının üst sınırını 0,05'in altında tutan en büyük anomaly_recall.
0,60 ve 0,64–0,66 satırlarında üst sınır 0,054–0,058 (kural dışı); 0,68'de 0,037 (uygun); 0,70'te
üst sınır 0,016 ama anomaly_recall 0,427'ye düşer. Seçim: 0,68. MIN_BINNED_RUN = 3 korundu:
2'ye indirmek 0,68'de recall'a ≈ +0,005 katar, yanlış anomaliyi değiştirmez; fark aralıklar içinde.

**Tur 3 dev ölçümü (n = 2997, 1560 grup, %95 grup bootstrap):**

| ölçüt | değer | %95 aralık |
|---|---|---|
| anomaly_recall | 0.461 | [0.432, 0.489] |
| single_false_anomaly | 0.0266 | [0.017, 0.037] |
| variable_catch | 0.934 | [0.917, 0.949] |
| early_anomaly_rate | 0.057 | [0.046, 0.070] |
| ECE | 0.013 | — |

Karışıklık özeti: gezegensel 450 ANOMALİ ADAYI, 351 KISA OLAY ADAYI, 124 ARTEFAKT ŞÜPHESİ,
49 TEK MERCEK, 2 OLAY YOK; tek mercek 28 yanlış ANOMALİ ADAYI, 460 ARTEFAKT ŞÜPHESİ, 284 KISA OLAY
ADAYI, 251 TEK MERCEK, 31 OLAY YOK; değişen 903 DEĞİŞEN YILDIZ.

**Okuma:** eşleşen yanlış alarm düzeyinde sürüm 2 öznitelikleri sürüm 1'e göre yalnızca
≈ 1–2 puan anomaly_recall kazandırıyor (Tur 1: 0.451 / 0.029; Tur 3: 0.461 / 0.027). Bu fark
aralıkların (±0,03) içinde; belirgin bir iyileşme olarak okunmamalı.

**Durma kuralı** (`anomaly_recall ≥ 0,80`, `single_false_anomaly ≤ 0,05`, `variable_catch ≥ 0,90`,
birlikte) sağlanmadı: anomaly_recall 0,461 < 0,80; single_false_anomaly 0,027 ve variable_catch
0,934 sınır içinde. Tur 3'ün çalışma noktası ölçütü (yanlış anomali %95 aralığının üst sınırı
< 0,05) durma kuralından ayrı ve ondan sıkı bir dev kuralıdır.

## Tur 3 sonrası durma kararı (tur 4–5 yapılmadı)

**Durma kuralı sağlanmadı:** dev anomaly_recall 0,461 [0,432, 0,489]; hedef 0,80. Tur 4–5
yapılmadı, çünkü eşik ve kapı ayarlarıyla ulaşılabilecek tavan hedefin çok altında:

- Sınıflandırıcı tavanı (tam dev, sürüm 2, 976 gezegensel / 1054 tek mercek; komut:
  `python -X utf8 -m benchmark.microlens_dev_explore --rows <train+dev satırları> --tur3-table`):
  AUC 0,915 (ham) / 0,914 (kalibre); yanlış pozitif %5'te doğru pozitif oranı (TPR@5%) ham 0,613,
  kalibre 0,578; %3'te 0,562 / 0,560. Karşılaştırma, Tur 1 bölümündeki tam dev v1 ölçümü: AUC 0,904,
  TPR@5% ham 0,575, kalibre 0,514. Yani sürüm 2 tavanı yükseltti (kalibre +0,06) ama 0,80'in çok
  altında. Eşik oynatmak bu eğri üzerinde yer değiştirmektir, eğriyi yükseltmez.
- Kural kapıları (tam dev, sürüm 2, olasılık kapısından önce; aynı komut): gezegensellerin %59,3'ü
  (run ≥ 2: %57,0; binned ≥ 3: %37,5) ve tek merceklerin %18,0'ı run ≥ 2 ya da binned ≥ 3
  koşulunu geçiyor; kapı tavanı bu nedenle ≈ 0,59. (Yerel go/no-go altkümesi, 260/279, tam dev
  değil: %60,0 / %18,6; tam dev ile tutarlı.)
- Sonraki adım için gereken (kapsam dışı): ikili mercek / kostik modelleri ile fit tabanlı
  özellikler ve ışık eğrisi üzerinde dizi modelleri (ör. 1B evrişimli ya da dönüştürücü). Bunlar
  bu görevin kapsamında değil.

**Test bölümüne bakılmadı; tek bakış kullanıcıyla birlikte yapılacak.** Son dev durumu:
`ANOMALY_PROB = 0.68`, `ANOMALY_MIN_RUN = 2`, `ANOMALY_MIN_BINNED_RUN = 3`; anomaly_recall 0,461,
single_false_anomaly 0,027, variable_catch 0,934, ECE 0,013.
- 2026-12-19 08:37:59Z split=test git=369e7a5 tree=clean feat_version=2 n_train=8918 n_test=3085 rows=benchmark/microlens_results/microlens_v2.jsonl:sha256=15d253523cca94a0ae2d8e43b1e5455fb89c75e93532b79003fe8a646f030265 targets=benchmark/microlens_targets_v2.csv:sha256=0983c6cf203262c14f6b8f9f93cf8433b3bf324fc2e5c93d702c44ca455159d7
