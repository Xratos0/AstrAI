# Geliştirme günlüğü

## Hız: başlangıç (Kepler-8, 2026-12-05 02:36)

- İndirme/arama süresi: 12.2 s
- Analiz süresi (normal mod, TPF yok): 285.9 s
- Sonuç: detected=True, period_days=3.5225

cProfile (analiz, kümülatif ilk 15):

```
10900481 function calls (10669250 primitive calls) in 285.890 seconds

   Ordered by: cumulative time
   List reduced from 3122 to 15 due to restriction <15>

   ncalls  tottime  percall  cumtime  percall filename:lineno(function)
        1    0.002    0.002  285.891  285.891 C:\Users\bugra\Desktop\Tum Projeler\AstrAI\transit_analyzer.py:719(analyze_segments)
        3    0.013    0.004  230.084   76.695 C:\Users\bugra\Desktop\Tum Projeler\AstrAI\transit_analyzer.py:428(search_transit)
      108    0.024    0.000  229.297    2.123 C:\Users\bugra\AppData\Local\Programs\Python\Python314\Lib\site-packages\astropy\timeseries\periodograms\bls\core.py:248(power)
      108  229.185    2.122  229.185    2.122 C:\Users\bugra\AppData\Local\Programs\Python\Python314\Lib\site-packages\astropy\timeseries\periodograms\bls\methods.py:54(bls_fast)
        1    0.001    0.001  213.459  213.459 C:\Users\bugra\Desktop\Tum Projeler\AstrAI\transit_analyzer.py:491(find_additional_signals)
       18    0.002    0.000  176.941    9.830 C:\Users\bugra\Desktop\Tum Projeler\AstrAI\transit_analyzer.py:362(_top_peaks)
       90    0.004    0.000   52.416    0.582 C:\Users\bugra\Desktop\Tum Projeler\AstrAI\transit_analyzer.py:408(_refine)
        1    0.008    0.008   49.577   49.577 C:\Users\bugra\Desktop\Tum Projeler\AstrAI\transit_analyzer.py:123(fit_transit)
    53507    1.419    0.000   48.031    0.001 C:\Users\bugra\Desktop\Tum Projeler\AstrAI\transit_analyzer.py:175(log_prob)
    53492    7.252    0.000   46.118    0.001 C:\Users\bugra\Desktop\Tum Projeler\AstrAI\transit_analyzer.py:166(model)
        1    0.001    0.001   45.128   45.128 C:\Users\bugra\AppData\Local\Programs\Python\Python314\Lib\site-packages\emcee\ensemble.py:426(run_mcmc)
     1501    0.095    0.000   45.127    0.030 C:\Users\bugra\AppData\Local\Programs\Python\Python314\Lib\site-packages\emcee\ensemble.py:258(sample)
     1500    0.255    0.000   44.875    0.030 C:\Users\bugra\AppData\Local\Programs\Python\Python314\Lib\site-packages\emcee\moves\red_blue.py:52(propose)
     3001    0.252    0.000   44.311    0.015 C:\Users\bugra\AppData\Local\Programs\Python\Python314\Lib\site-packages\emcee\ensemble.py:458(compute_log_prob)
    48032    0.143    0.000   43.947    0.001 C:\Users\bugra\AppData\Local\Programs\Python\Python314\Lib\site-packages\emcee\ensemble.py:638(__call__)
```

## Hız: son (Kepler-8, 2026-12-05 02:43)

- İndirme/arama süresi: 7.2 s
- Analiz süresi (normal mod, TPF yok): 132.0 s
- Sonuç: detected=True, period_days=3.5225

cProfile (analiz, kümülatif ilk 15):

```
11013527 function calls (10771442 primitive calls) in 131.967 seconds

   Ordered by: cumulative time
   List reduced from 3186 to 15 due to restriction <15>

   ncalls  tottime  percall  cumtime  percall filename:lineno(function)
      792    0.002    0.000  205.463    0.259 C:\Users\bugra\AppData\Local\Programs\Python\Python314\Lib\concurrent\futures\_base.py:632(result_iterator)
      684    0.004    0.000  205.456    0.300 C:\Users\bugra\AppData\Local\Programs\Python\Python314\Lib\concurrent\futures\_base.py:309(_result_or_cancel)
      684    0.008    0.000  205.441    0.300 C:\Users\bugra\AppData\Local\Programs\Python\Python314\Lib\concurrent\futures\_base.py:424(result)
  323/320    0.008    0.000  205.422    0.642 C:\Users\bugra\AppData\Local\Programs\Python\Python314\Lib\threading.py:337(wait)
      2/1    0.003    0.002  129.754  129.754 C:\Users\bugra\Desktop\Tum Projeler\AstrAI\transit_analyzer.py:769(analyze_segments)
      4/3    0.016    0.004   71.971   23.990 C:\Users\bugra\Desktop\Tum Projeler\AstrAI\transit_analyzer.py:477(search_transit)
  109/108    0.022    0.000   71.163    0.659 C:\Users\bugra\Desktop\Tum Projeler\AstrAI\transit_analyzer.py:391(_bls_power)
        1    0.003    0.003   65.738   65.738 C:\Users\bugra\Desktop\Tum Projeler\AstrAI\transit_analyzer.py:540(find_additional_signals)
    19/18    0.003    0.000   57.391    3.188 C:\Users\bugra\Desktop\Tum Projeler\AstrAI\transit_analyzer.py:412(_top_peaks)
        1    0.009    0.009   53.453   53.453 C:\Users\bugra\Desktop\Tum Projeler\AstrAI\transit_analyzer.py:125(fit_transit)
    53507    1.676    0.000   51.752    0.001 C:\Users\bugra\Desktop\Tum Projeler\AstrAI\transit_analyzer.py:177(log_prob)
    53492    7.772    0.000   49.557    0.001 C:\Users\bugra\Desktop\Tum Projeler\AstrAI\transit_analyzer.py:168(model)
        1    0.001    0.001   46.513   46.513 C:\Users\bugra\AppData\Local\Programs\Python\Python314\Lib\site-packages\emcee\ensemble.py:426(run_mcmc)
     1501    0.098    0.000   46.512    0.031 C:\Users\bugra\AppData\Local\Programs\Python\Python314\Lib\site-packages\emcee\ensemble.py:258(sample)
     1500    0.254    0.000   46.256    0.031 C:\Users\bugra\AppData\Local\Programs\Python\Python314\Lib\site-packages\emcee\moves\red_blue.py:52(propose)
```

## Tur 0: başlangıç ölçümü (dev yarısı, 100 hedef)

Kaynak: `benchmark/results/dev_r0.jsonl` (100 satır, 0 hata). Komut:
`python -m benchmark.metrics --results benchmark/results/dev_r0.jsonl`.

Kod sürümleri: satır 1–72 `001293b`, satır 73–100 `fe757fe` ile hesaplandı. `fe757fe` yalnızca
`fit_transit` içinde katalog a/R* < 1 veya > 5000 olan yıldızlarda ya da yoğun katlanmış (>5000 geçiş içi
nokta) veride MCMC'nin sonsuz döngüye girmesini/yavaşlamasını düzeltti; tespit/vetting mantığı aynı, dolayısıyla
iki parça karşılaştırılabilir kabul edildi (düzeltme yalnızca o yıldızların çalışma süresini etkiler).
Önbellek boyutu: 87 MB (`du -sh benchmark/cache`, sınır 300 MB altında).

| Ölçüt | Değer |
|---|---|
| n / n_error | 100 / 0 |
| detection_rate_confirmed | 0.883 (53/60) |
| detection_rate_fp | 0.825 (33/40) |
| period_match_rate | 0.943 (50/53) |
| alias_rate | 0.019 (1/53) |
| rel_err.depth (medyan, p16, p84, n) | -0.004, -0.033, +0.013, 50 |
| rel_err.rp_rs | +0.005, -0.038, +0.055, 50 |
| rel_err.rp_earth | +0.038, -0.051, +0.250, 50 |
| rel_err.duration | +0.012, -0.019, +0.051, 50 |
| b_abs_err_median | 0.232 |
| fp_caught_rate | 0.400 (16/40) |
| fp_caught_by_type.ss | 0.688 (11/16) |
| fp_caught_by_type.co | 0.350 (7/20) |
| fp_caught_by_type.nt | 0.273 (3/11) |
| fp_caught_by_type.ec | 0.286 (2/7) |
| fp_no_signal_rate | 0.175 (7/40) |
| planet_false_fp_rate | 0.083 (5/60) |
| planet_suspect_rate | 0.000 |
| fallback_star_rate | 0.010 (1/100) |
| ml_auc_physical | 0.846 |
| ml_auc_legacy | 0.872 |
| extra_koi_recovery_rate | 0.423 |
| median_runtime_s | 77.2 |
| **stop_rule_met** | **false** (period_match 0.943 tamam, planet_false_fp 0.083 tamam, fp_caught 0.40 < 0.70) |

Karışıklık matrisi (satır: katalog, sütun: bizim status):

| | KUVVETLİ ADAY | ADAY | SAHTE POZİTİF | SAHTE POZİTİF ŞÜPHESİ | SİNYAL YOK |
|---|---|---|---|---|---|
| CONFIRMED (60) | 34 | 14 | 5 | 0 | 7 |
| FALSE POSITIVE (40) | 7 | 10 | 13 | 3 | 7 |

Not: FP türleri örtüşür (bir FP birden çok bayrak taşıyabilir), bu yüzden tür bazlı paydalar 40'ı aşar.

### Hata sınıfları

**A. Gezegen, periyot yanlış/alias (3 hedef; double 0, half 1, wrong 2).**
- K01695.01 (KIC 6803855): half. Bulunan 35.726 g, katalog 71.452 g (oran 0.49999). Tek-çift testi `HALF_PERIOD`
  verdi, yani sistem yarı periyodu fark etti ama sonucu düzeltmedi. Derinlik 112 ppm, katalog 217 ppm
  (yarı periyotta çift/tek geçiş karışımı derinliği düşürür). Statü ADAY (SAHTE POZİTİF değil).
- K02760.01 (KIC 7877978): wrong, oran 0.333 (katalog 56.57 g, bulunan 18.86 g = P/3). Yıldız `star_is_fallback=True`
  (veri yok, varsayılan yıldız); derinlik 223 vs 688 ppm. Alt-harmonik (P/3) seçildi; testler hepsi OK.
- K03876.01 (KIC 3440118): wrong, oran 0.238 (katalog 19.578 g, bulunan 4.660 g, tam tamsayı oranı değil).
  Derinlik 252 vs 433 ppm. Muhtemelen başka bir sinyal/sistematik veya gerçek periyodun kesirli alias'ı.
- Teşhis: üçünde de bulunan periyot katalogdan küçük (P/2, P/3, ~P/4.2); ortak neden BLS en güçlü tepeyi
  kısa periyotta seçiyor ve bunu uzun periyot geçişlerine karşı sınamıyor. Üç hedef de SAHTE POZİTİF değil.

**B. Gezegen kaçırıldı (SİNYAL YOK): 7/60 (hepsi `detected=False`).**
Örnekler: K00087.01, K05581.01, K04015.01, K02482.01, K02525.01, K07016.01, K04506.01.
- Katalog periyotları: 289.9, 374.9, 133.3, 45.1, 57.3, 384.8, 5.6 gün; katalog SNR 57.4, 21.9, 20.6, 14.1, 15.7, 12.3, 11.9.
  Altısı P > 45 g (uzun periyot), biri kısa (K04506, 5.6 g, derinlik 210 ppm, süre 2.9 sa, katalog SNR 11.9).
- **K00087.01 (Kepler-22 b, KIC 10593626):** P = 289.86 g, katalog SNR 57.4, derinlik 529 ppm, süre 7.6 sa.
  JSONL'de `detected=false`, `snr=220.4` (reddedilen en iyi adayın BLS SNR değeri, eşik 7.1'in çok üstünde),
  yani sorun SNR değil. `search_transit` içindeki tespit kapısı `snr>=7.1 ve n_transits>=MIN_TRANSITS_LONG(3)
  ve depth>0 ve ses_mes<=0.8` (transit_analyzer.py:581). P > `SHORT_BAND_MAX_PERIOD` olduğundan en az 3 geçiş
  gerekir; Kepler ~1460 gün baz çizgisinde 290 g periyot en çok ~5 geçiş verir ve boşluklar/segment normalizasyonu
  ile gözlenen geçiş sayısı 3'ün altına düşebilir ya da bir tek geçiş toplam sinyalin %80'inden fazlasını taşıyıp
  tek-olay vetosuna (`MAX_SES_TO_MES`) takılır. Hangisi olduğu JSONL'den ayırt edilemez (n_transits ve ses_mes
  kaydedilmiyor); kesin teşhis için K00087 tek hedef olarak ayrıca çalıştırılmalı. Yine de SNR çok yüksek
  olduğu için ilk hipotez: az geçiş sayısı veya tek-olay vetosu, SNR eksikliği değil.
- Yedi satırın hepsinde kayıtlı `snr` >= 7.1 (reddedilen en iyi adayın değeri), yani hiçbiri SNR yüzünden elenmedi;
  eleme n_transits / ses_mes / depth kapılarından birinde oldu (hangisi JSONL'de kayıtlı değil). K05581 ve K07016
  P > 370 g, K04015 P = 133 g. Uzun periyotta kapıların sert olması bir hipotezdir, kanıtlanmadı.


**C. Gezegen SAHTE POZİTİF etiketli: 5/60 (0.083).**
K00139.01, K00302.01, K03398.02, K05475.01 (odd_even=`EB`, secondary=OK); K02517.01 (secondary=`SECONDARY`, odd_even=OK).
- Hepsinde periyot tam doğru (match), centroid TEMİZ. Dolayısıyla suçlu centroid değil: dört vaka tek-çift testi
  (`EB`), bir vaka ikincil tutulma testi. Yüksek SNR'li gezegenlerde (BLS SNR 337, 195, 40, 43, 25) derinlik
  farkı istatistiksel olarak "anlamlı" çıkıyor; sistematik/yıldız lekesi/TTV ya da çok yüksek SNR'de küçük
  gerçek tek-çift farkı yanlış alarm veriyor. Bu 5'in 2'sinde ayrıca rp_earth hatası %30'u aşıyor
  (K00302.01 -%31, K03398.02 -%60); nedeni bu analizde ayıştırılmadı.
- Not: tek-çift ve ikincil testlerin eşiği SNR'ye göre ölçeklenmiyor; mutlak/oransal minimum fark gerekebilir.

**D. Kaçan FP'ler: 24/40 (7 SİNYAL YOK + 17 tespit edilip FP olarak işaretlenmeyen).**
Tespit edilmeyenler "yakalanmadı" sayılıyor ama aslında yanlış alarm yok (7 `SİNYAL YOK`: 5'i co, 2'si nt/ec/diğer).
Tespit edilip yakalanmayan 17'de periyot katalogla uyumu: 8 match, 8 wrong, 1 double.

| tür | toplam | yakalanan | kaçan | kaçanın durumu | kaçanda periyot | kaçanda test sonucu |
|---|---|---|---|---|---|---|
| ss | 16 | 11 | 5 | ADAY 3, KUVVETLİ ADAY 2 | match 3, double 1, wrong 1 | odd_even/secondary OK (4), UNTESTED (1), centroid hep TEMİZ |
| co | 20 | 7 | 13 | KUVVETLİ ADAY 6, SİNYAL YOK 5, ADAY 2 | match 6, none 5, double 1, wrong 1 | 8 tespitin 8'inde centroid TEMİZ, odd_even OK, secondary OK |
| nt | 11 | 3 | 8 | ADAY 6, SİNYAL YOK 2 | wrong 6, none 2 | 6 tespitin 6'sında tüm testler OK |
| ec | 7 | 2 | 5 | ADAY 2, SİNYAL YOK 2, KUVVETLİ ADAY 1 | match 2, none 2, wrong 1 | 3 tespitin 3'ünde tüm testler OK |

Örnekler: ss: K03242.01, K06241.01, K01918.01; co: K01143.01, K02731.01, K03099.01; nt: K04511.01, K05646.01, K06184.01;
ec: K01354.01, K08004.01.
Teşhisler:
- **Centroid testi 86 tespitin hiçbirinde tetiklenmedi** (CONFIRMED 53 + FP 33 = 86, hepsi `TEMİZ`). Kepler eşiği
  `CENTROID_ARCSEC_LIMIT["Kepler"]=0.40"` ve `sigma>=3`; gözlenen en büyük kayma 0.081" (K01811.01, 18.5σ,
  co bayraklı FP) ve 0.049" (K03879.01, 32.6σ, co). Ortanca kayma: co-bayraklı FP 0.004", CONFIRMED 0.001"
  (sinyal var ama 0.4" eşiğinin 100 kat altında). Yani centroid verisi ayrım yapıyor ama eşik hiç ulaşılmıyor;
  FP co için en büyük kayıp budur. sigma>=10 olan 6 satırdan 2'si CONFIRMED (K01871.01, K03762.01), bu yüzden
  yalnızca sigma ile eşik koymak yetmez; arcsec ve sigma birlikte, katalog kayma ölçeğine göre ayarlanmalı.
- nt (not transit-like): kaçan 8'in 6'sında bulduğumuz periyot katalogdan farklı (wrong), yani farklı bir
  sinyal/sistematik yakalıyoruz ve onu vetting'e sokuyoruz; testler OK çıkınca ADAY kalıyor. nt için "katalog periyotla
  eşleşmeme" bir sinyal kalitesi göstergesi, ama gerçek kullanıcıda katalog periyodu bilinmeyeceği için işe yaramaz.
  Genel çözüm: transit şekli testi (V şekli, tutarsız geçiş derinlikleri, tek geçişe dayanan sinyal).
- ec: ikincil tutulma testi OK verdiği için kaçıyor (3 tespitte secondary=OK). Olası neden: ikincil sığ/yok
  veya tutulma bindirilmiş; `ec` bayrağı ayrıca geçiş faz çakışmasını (centroid/ikincil) içerir.
- ss: yakalanan 11'in 8'i odd_even=EB; kaçanlarda testler OK (K01918.01: ss+co, 70 SNR; K06241.01: P=731 g
  testler UNTESTED, yeterli çift/tek geçiş yok).
- Hiç ss/co/nt/ec bayrağı olmayan FP: K02590.01 (KUVVETLİ ADAY, periyot wrong); tür bazı dışında kalıyor.
- Not: FP 'wrong' periyotlar katalog periyodu olmayan yanlış bir tepeyi izliyor; yani katalogla periyot
  karşılaştırması FP'ler için anlamlı bir "doğru periyot" ölçüsü değil.

**E. Büyük (|bağıl hata| > %30) yarıçap/süre hataları (periyot eşleşen 50 gezegen içinde).**
- Derinlik ve Rp/R* hiçbirinde > %30 değil (0/50). Süre: 1/50 (K04371.01, +%34).
- Rp (Dünya yarıçapı): 8/50: K03398.02 (-%60), K02744.01 (-%44), K01822.01 (-%35), K00302.01 (-%31),
  K02356.01 (+%119), K04371.01 (+%83), K02145.01 (+%48), K03791.01 (+%40). Hiçbiri `star_is_fallback`.
- Teşhis (hipotez): derinlik ve Rp/R* iyi (medyan %0.5, 0/50 > %30) iken rp_earth bozuk olduğundan fark büyük
  olasılıkla kullandığımız yıldız yarıçapı ile katalog yarıçapı arasındadır, fotometriden değil. Yıldız yarıçapları
  henüz karşılaştırılmadı. SNR ile ilişki yok: düşük (K04371: 19.6) ve yüksek (K03791: 228) SNR'li hedefler
  karışık. Ayrıca b_abs_err medyanı 0.23: etki parametresi b katalogdan ~0.23 farklı, bu da süre/derinlik
  hatalarında ikincil katkı olabilir.

**F. impact_b_err.** Tespit edilen 86 satırda impact_b_err sıfır veya eksik olan 0 satır (periyot eşleşen 50
gezegende de 0). Yani hata çubukları üretiliyor (MCMC çalışıyor); b için dejenere bir "0" sorunu yok.

**G. ML.**
- KIC 10666592 (K00002.01, HAT-P-7 b) dev içinde: CONFIRMED, ADAY; ml_prob_physical = 17.4, ml_prob_legacy = 45.6.
  Gerçek bir gezegen için fiziksel modelin olasılığı çok düşük; bu hedef bilinen bir ML sorun örneği.
- AUC: physical 0.846 < legacy 0.872. Ortanca olasılık: CONFIRMED 83.6 (physical) / 93.0 (legacy), FP 3.6 / 2.2.
  Yani fiziksel modelin ayrımı legacy'den biraz kötü (aynı veri üzerinde); legacy kısmen eğitim kümesiyle örtüşüyor
  olabilir, bu yüzden ikisi arasındaki 0.026 farkı tek başına karar için yeterli değil (n=86).

### Tur 1 adayları (etkilenen hedef sayısına göre)

1. **Centroid eşiği ve vetting'in FP türlerine duyarlılığı** (co 13, nt 8, ec 5, ss 5 kaçan; hepsi vetting OK).
   En çok hedefi etkileyen sınıf (17 tespit edilip kaçan FP). Genel çözüm: Kepler centroid sınırını 0.4"
   yerine ölçülen dağılıma göre ayarla (örn. sigma ve arcsec birlikte, medyan kayma + MAD), tek-çift/ikincil testi
   derinlik sigma'sı yanında oransal fark ile birleştir. Eşik ayarı önce dev'de, sonra test'te doğrulanmalı.
2. **Sahte (FP) sinyaller: nt ve "yanlış periyot" ADAY'ları** (6 nt wrong + diğer wrong'lar, 8 FP). Genel çözüm:
   geçiş şekli testi (V/U şekli oranı, geçişler arası derinlik tutarlılığı, tek-olay payı) ve düşük SNR/düşük
   sinyal-gürültü tutarlılığında ADAY yerine ŞÜPHE.
3. **Yörünge yıldızın içinde: katalog a/R* < 1 + k olan sinyali FP kanıtı say** (KIC 8179190'da görüldü; yörünge
   yıldız yarıçapı içinde kalıyor, fiziksel olarak imkansız). Genel çözüm: MCMC sonrası a/R* ve yıldız
   yoğunluğu önselinden türetilen a/R* ile 1 + k (örn. k=0.2) kıyasla, altındaysa "FİZİKSEL OLARAK İMKANSIZ" bayrağı
   ve sahte pozitif kanıtı. Etkisi bu 100 hedefte ölçülmedi (a/R* JSONL'de kayıtlı değil); önce a/R*'ı çıktıya ekle.
4. **Uzun periyot gezegen kaçışı** (7 SİNYAL YOK, 6'sı P > 45 g): MIN_TRANSITS_LONG ve MAX_SES_TO_MES eşiklerini
   uzun periyotta esnet, ya da çok-geçişli tek-olay vetosunu yalnızca SNR'si düşük adaylara uygula. Önce
   K00087 ve K05581'de hangi kapının tetiklendiğini (n_transits, ses_mes) logla.
5. **Gezegen SAHTE POZİTİF (5)**: tek-çift/ikincil testini SNR ile ölçekle (mutlak fark < %x ise geç).
6. **Periyot alias (3)**: yarı/üçte bir periyot seçilince uzun periyot adayını test et; `HALF_PERIOD`
   sonucunu otomatik olarak uzun periyoda uygula (K01695.01'de tek-çift zaten HALF_PERIOD dedi).
7. **Rp hatası > %30 (8)**: yıldız yarıçapı kaynağını ve rp_earth hesabını katalogla karşılaştır (bu bir yıldız
   parametresi sorunu, derinlik doğru).

## Tur 1: fark görüntüsü centroid testi (dev, 100 hedef, `dev_r1.jsonl`, commit 376ba97)

**Teşhis.** Tur 0'da centroid testi 86 tespitte hiç tetiklenmedi. Işık eğrisi centroid sütunları kalabalık
alanlarda gerçek gezegenlerde de büyük kayma gösteriyor (onaylılarda ortanca ima edilen ofset 10", co-FP'lerde 60",
ağır örtüşme), ayrıca çeyrekler arası 90° dönüş işaretli ortalamayı sıfırlıyordu. Işık eğrisi centroid'i çıkmaz yol.

**Değişiklik.** Kepler DV yöntemi (Bryson ve ark. 2013): her yönelim mevsiminden bir çeyreğin TPF'si (4 çeyrek),
geçiş dışı − geçiş içi fark görüntüsü; 5×5 pencere SNR kapısı (≥ 5); fark görüntüsü ve geçiş dışı görüntünün ağırlık
merkezleri aynı pencerede; ofset > 1.5" ve z > 5 → centroid ŞÜPHELİ → SAHTE POZİTİF ŞÜPHESİ. TPF dosyaları ölçülüp
silinir; önbellekte yalnızca ham ofset/z saklanır.

**Yolda düzeltilen yanlış.** İlk tasarım (tüm pozitif piksellerin ağırlık merkezi, katalog konumuna göre) pul
merkezine sapıyordu; merkez dışı hedeflerde saf gürültü ve hedefteki sığ gezegenler ŞÜPHELİ oluyordu (inceleme
yakaladı). Bu tasarımdan çıkan "~26/40 FP" çevrimdışı tahmini bir artefakttı. Doğru yöntem kaydedilmiş fark
görüntüleri üzerinde seçildi: 0 onaylı işaretli, gürültü denemelerinde 0 yanlış alarm. 8 çeyrek (4 yerine) ve
WCS'e göre tepe konumu denendi: kazanç yok / onaylıları işaretliyor — eklenmedi.

| Metrik | Tur 0 | Tur 1 |
|---|---|---|
| period_match_rate | 0.943 | 0.943 |
| fp_caught_rate | 0.400 | 0.425 |
| fp_caught co / ss / nt / ec | 0.35 / 0.69 / 0.27 / 0.29 | 0.40 / 0.75 / 0.27 / 0.29 |
| planet_false_fp_rate | 0.083 | 0.083 |
| planet_suspect_rate | 0.000 | 0.000 |
| detection_rate_confirmed | 0.883 | 0.883 |
| ml_auc_physical | 0.846 | 0.836 |
| stop_rule_met | false | false |

Centroid ŞÜPHELİ: 2 tespit, ikisi de FP (K01811.01, K03879.01). Fark görüntüsü 29 tespitte ölçülebildi, 57'de
pencere SNR'ı yetersiz (sığ sinyal) → ışık eğrisi sonucu korunur. Kazanç küçük ama doğru: gezegenler suçlanmıyor.

Ayrıca: paralel çalıştırıcı (`--workers`), paralel indirmedeki lightkurve stdout yarışı düzeltildi (tur 0'daki
~137 gereksiz yeniden indirme; KIC 8255887 17/17 segment 39 s → 15 s), dev yıldızda MCMC sonsuz döngüsü (fe757fe).

## Tur 2: KOI kataloğunda doğrulanmış şüphe kuralları (`dev_r2.jsonl`)

**Teşhis (dev_r1'in yeni alanlarıyla, çevrimdışı).** Tespit edilip kaçan 16 FP'nin 4'ü P = 340–376 g (Kepler'in
yörünge yılı 372.5 g), 2'sinde uydurulan a/R* ≈ 1.0–1.2 (yörünge yıldız yüzeyini sıyırıyor), 1'i 27 R⊕.

**Aşırı uyumu önlemek için bağımsız doğrulama.** Kurallar dev'e göre değil, ölçüt yıldızları hariç tüm KOI
kataloğunda (2597 onaylı / 4755 FP) sınandı:

| Kural | Bölgedeki sinyallerin FP oranı | Kaybedilen onaylı gezegen |
|---|---|---|
| 330 < P < 400 g (yalnız Kepler) | 0.98 (228/232) | 0.2 % (4/2597) |
| Yarıçap > 25 R⊕ (önce 30) | 0.99 (1756/1767) | 0.4 % (11/2597) |
| a/R* < 1.5 (katalog `koi_dor`) | 0.998 (454/455) | 0.04 % (1/2597) |

a/R* kuralı için kanıt: kümülatif tabloda `koi_dor` (a/R*) sütunu var (ölçüt yıldızları hariç 7094 KOI'de dolu).
`koi_dor < 1.5` bölgesi 455 KOI = 454 FP + 1 onaylı; `koi_dor < 2.0` bölgesi 748 KOI = 742 FP + 6 onaylı. Fiziksel gerekçe:
gezegen gelgitle parçalanır, en kısa periyotlu gezegenlerde a/R* ≈ 2–3. Uyarı: `koi_dor` NASA'nın kendi uydurmasıdır,
bizim yoğunluk önselli MCMC tahmincimiz değildir; bu sayı eşiği doğrular, tahmincimizi değil.

Üçü de SAHTE POZİTİF ŞÜPHESİ üretir (tam SAHTE POZİTİF değil). Yalnızca karar kuralları değiştiği için tur 2,
tur 1'in ölçümlerine `python -m benchmark.rescore` ile uygulanarak birebir puanlandı (tutarlılık testi:
`tests/test_benchmark_rescore.py`, rescore = vetting.decide).

| Metrik | Tur 1 | Tur 2 |
|---|---|---|
| fp_caught_rate | 0.425 | **0.600** |
| fp_caught co / ss / nt / ec | 0.40 / 0.75 / 0.27 / 0.29 | 0.45 / 0.81 / 0.82 / 0.29 |
| planet_false_fp_rate | 0.083 | 0.083 |
| planet_suspect_rate | 0.000 | 0.000 |
| period_match_rate | 0.943 | 0.943 |
| stop_rule_met | false | false |

## Durum: kullanıcı kararı "kısa yol" (2026-12-05)

Tur 2'den sonra iyileştirme durduruldu; test yarısına geçildi. Durma kuralının FP hedefi (≥ 0.70) karşılanmadı
(0.60). Kalan açıklar ve sonraki adaylar: 7 FP hiç tespit edilmiyor (tavan 33/40); ec (efemeris eşleşmesi) ve co
türleri için daha hassas fark görüntüsü (PRF uydurma, tüm çeyrekler); uzun periyotlu gezegen kaçışı (K00087.01
Kepler-22 b dahil 7); gezegenlere tek-çift/ikincil yanlış alarmı (5) için geçiş başına derinlik saçılmasıyla hata.

## Test yarısı (tek koşu, `test.jsonl`, commit 313fdca kodu)

100 hedef, 0 hata, 6 paralel süreç; indirmede 1 yeniden deneme (tur 0'da ~137). Önbellek yok (indir → ölç → sil).
Tespit (onaylı) 0.933, periyot 0.929, FP yakalama **0.750** (ss 0.92, co 0.58, nt 0.78, ec 0.67), gezegene
yanlış SAHTE POZİTİF 0.067, gezegene ŞÜPHE 0.017 (K01439.01: P = 394.6 g, Kepler yörünge yılı bandı — katalogda
öngörülen %0.2'lik kaybın örneği), stop_rule_met **true**. Dev ile test FP yakalaması arasındaki fark (0.60 / 0.75)
40'ar FP'lik örneklemde ~±0.07 belirsizlik içinde büyük ölçüde örneklem farkıdır. Rapor: `benchmark/rapor/rapor.md`; ham sonuçlar `benchmark/rapor/data/test.jsonl` ve `dev_r2.jsonl` (commit'li kopya).

Disk denetimi (2026-12-05): benchmark/cache 87 MB, benchmark/results < 1 MB, ~/.cache/lightkurve 488 MB
(uygulamanın ve canlı testlerin paylaşılan lightkurve önbelleği) — toplam < 1 GB. Kontrolcünün çevrimdışı prototip betiklerinden kalan geçici artıklar (245 MB) 2026-12-05'te
bulunup silindi; dal kodu artık dosya bırakmaz. Canlı test takımı (0fc8b3f sonrası): 5 geçti, 1 xfail
(Kepler-22, beklenen), 9 dk 12 sn.

## Tur 3 (son inceleme sonrası, A2): tek-çift testinde geçiş başına hata tabanı (`dev_r3.jsonl`, commit 1b5b4d5)

**Teşhis.** Tur 2'de 5 onaylı gezegen SAHTE POZİTİF idi; 4'ü tek-çift testinden (K00139.01, K00302.01, K03398.02,
K05475.01). Test hatayı yalnız beyaz gürültüden hesaplıyordu; yüksek SNR'de lekeler/TTV/kırmızı gürültü geçişten geçişe
derinliği oynatır.

**Değişiklik.** Hata = max(beyaz gürültü hatası, epok derinliklerinin standart hatası) (her iki paritede ≥ 3 epok varsa).
3σ eşiği değişmedi. Bilinen sınır: sentetik denemede (40 tohum) yeni σ'nın RMS'i ~1.4 (beklenen 1) — hata tabanı
gerçek saçılmayı biraz küçük tahmin ediyor.

| Metrik | Tur 2 | Tur 3 |
|---|---|---|
| planet_false_fp_rate | 0.083 [0.017, 0.159] | **0.017 [0.000, 0.055]** |
| fp_caught_rate | 0.600 [0.444, 0.750] | 0.550 [0.386, 0.711] |
| fp_caught ss / co / nt / ec | 0.81 / 0.45 / 0.82 / 0.29 | 0.69 / 0.35 / 0.82 / 0.14 |
| period_match_rate | 0.943 | 0.943 |
| detection_rate_confirmed | 0.883 | 0.883 |
| stop_rule_met | false | false |

Değişen statüler: 4 onaylı gezegen SAHTE POZİTİF → aday (yukarıdaki dört). FP tarafında K01041.01 ve K03894.01 kaçtı
(ADAY/KUVVETLİ ADAY); K03573.01, K04196.01, K06663.01, K07328.01 SAHTE POZİTİF → ŞÜPHESİ (yine yakalanmış sayılır).
Değerlendirme: gezegenlere yanlış alarm 5 → 1, karşılığında 2 FP kaybı. Güven aralıkları örtüşüyor.

## Test yarısı, ikinci bakış (`test_v2.jsonl`, kod 1b5b4d5, kullanıcı kararı)

A2 ve son inceleme düzeltmelerinden sonra test yarısı kullanıcı kararıyla bir kez daha çalıştırıldı (6 süreç, 0 hata,
0 indirme yeniden denemesi). İlk bakışa göre: FP yakalama 0.750 → 0.725 [0.58, 0.86], gezegene yanlış SAHTE POZİTİF
0.067 → 0.050 [0.00, 0.11], periyot 0.929 (aynı), tespit 0.933 (aynı), yarıçap medyan hatası +3.0% → +1.9%;
stop_rule_met true. Değişen statüler: K03683.01 (onaylı) SAHTE POZİTİF → KUVVETLİ ADAY; K08051.01 (FP) SAHTE POZİTİF →
ADAY; 4 FP SAHTE POZİTİF → ŞÜPHESİ (yakalanmış sayılır); 2 onaylı ADAY → KUVVETLİ ADAY. Test yarısı iki kez
kullanıldığı için bu ikinci bakış bağımsız bir ölçüm değildir; ilk bakış `benchmark/rapor/data/test.jsonl`'de korunuyor.

## Tur 4: fiziksel geçiş süresi sınırı (Kepler-22 b) (`dev_r4.jsonl`, commit 3482ec2)

**Teşhis (önbellekten adım adım arama).** Kepler-22 b'nin 4 geçişi (~430 ppm, 7.6 sa) veride temiz. Ama t ≈ 571–575,
1581, 622, 1136, 1310–1324 civarında 1–3 gün süren, 300–1200 ppm derinliğinde tekil sistematikler BLS'i ele
geçiriyordu (P = 503–735 g, süre 26–38 sa adaylar); tekil olay vetosu 4 turda yalnızca birer olay maskeledi ve 4. turda
P = 18.1 g adayının "en güçlü olayı" olarak **gerçek** bir geçişi (t = 423.6) maskeledi.

**Değişiklik.** Yıldız parametresi varken (Güneş varsayımı değilse) `max_event_duration` = 1.5 × aranan en uzun
periyottaki merkezi geçiş süresi (Kepler-22: 23.2 sa). `long_event_mask`: saatlik bloklarda her merkez × kutu süresi
için düşüş anlamlılığı; en anlamlıdan başlayarak çakışmayan olaylar seçilir; en iyi uyan kutusu sınırdan uzun olan
olay aramadan çıkarılır. Gerçek geçişe en iyi kendi süresindeki kutu uyar (Kepler-22'nin 4 geçişi: 6–8 sa → korunur).
Sentetik testler: sınır olmadan yanlış P = 649.6 g, sınırla 290 g; dev yıldızda 30+ saatlik gerçek geçiş maskelenmez.

| Metrik | Tur 3 | Tur 4 |
|---|---|---|
| detection_rate_confirmed | 0.883 [0.80, 0.96] | **0.950 [0.89, 1.00]** |
| period_match_rate | 0.943 | 0.930 |
| fp_caught_rate | 0.550 | 0.550 |
| planet_false_fp_rate | 0.017 | 0.017 |
| planet_suspect_rate | 0.000 | 0.017 |
| stop_rule_met | false | false |

Değişen statüler: K00087.01 (Kepler-22 b) SİNYAL YOK → ADAY, P = 289.860 (katalog 289.864); K02482.01 → KUVVETLİ ADAY,
P = 45.090; K04015.01 → KUVVETLİ ADAY, P = 133.302; K07016.01 → SAHTE POZİTİF ŞÜPHESİ, P = 394.77 (katalog 384.85:
yanlış periyot, Kepler yörünge yılı kuralına takıldı); K05969.01 (FP) SİNYAL YOK → ADAY (yanlış P; FP yakalama oranı
değişmez çünkü SİNYAL YOK zaten yakalanmış sayılmıyordu). Diğer 95 hedefin statüsü ve periyodu değişmedi.
Hâlâ kaçan onaylılar: K02525.01 (57.3 g), K04506.01 (5.6 g), K05581.01 (374.9 g).
Canlı test: Kepler-22 artık BİLİNEN GEZEGEN (xfail kaldırıldı; 1 passed, 3 dk 59 sn). Test yarısı bu değişiklik için
yeniden çalıştırılmadı (üçüncü bakış olurdu).

## Tur 5: tespit sınırındaki gezegenler (`dev_r5.jsonl`, commit 260bb46)

**Teşhis (önbellekten adım adım).** K04506.01 (P = 5.6 g, katalog SNR 11.9): kısa periyot bandı hız için ilk 400 günde
aranıyor; sinyal orada eşiğin altında, 4 yılın tamamında üstünde (sentetik: 400 gün SNR 5.7, tam veri 9.0).
K02525.01 (57.3 g) ve K05581.01 (374.9 g, 3 geçiş): çok sayıda kısa, derin tekil olay (K02525'te %1.5 derinliğe kadar)
4 turluk vetoyu tüketiyordu.

**Değişiklik.** `SINGLE_EVENT_VETO_ROUNDS` 4 → 10. Ana aramada hiçbir şey bulunamazsa kısa periyot bandı verinin
tamamında yeniden aranır (`full_baseline_fallback`; ek sinyal aramasında kapalı — orada her yıldızda boş biter). Tam veride
kısa bandı **her zaman** aramak denendi ve reddedildi: K02525.01'de sahte bir 14.3 g "tespit" üretti.

| Metrik | Tur 4 | Tur 5 |
|---|---|---|
| detection_rate_confirmed | 0.950 [0.89, 1.00] | **1.000** (60/60) |
| period_match_rate | 0.930 | 0.933 |
| fp_caught_rate | 0.550 [0.39, 0.71] | 0.550 [0.40, 0.70] |
| fp_no_signal_rate | 0.150 | 0.025 |
| planet_false_fp_rate | 0.017 | 0.017 |
| planet_suspect_rate | 0.017 | 0.033 |
| median_runtime_s | 138 | 139 |
| stop_rule_met | false | false |

Değişen statüler: K02525.01 → KUVVETLİ ADAY (P = 57.2935), K04506.01 → KUVVETLİ ADAY (P = 5.6047), K05581.01 →
SAHTE POZİTİF ŞÜPHESİ (P = 374.877, doğru periyot ama Kepler yörünge yılı bandında). 5 FP SİNYAL YOK → ADAY
(K03215.01 ve K07790.01 katalog periyodunda; K07637.01 P/2; K07675.01 ve K08030.01 yanlış periyot). Diğer 92 hedef
değişmedi. **Uyarı:** tur 4–5 değişiklikleri dev'deki 7 kaçağa bakılarak geliştirildi ve test yarısında ölçülmedi;
dev'deki %100 iyimser, örneklem içi bir sayıdır.
