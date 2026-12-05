# AstrAI Kör Test Raporu (ayrılmış test yarısı, 100 hedef)

Test yarısı, ikinci bakış: kod 1b5b4d5 (A2 dahil), 2026-12-05. İlk bakış (kod 313fdca, A2 öncesi) karşılaştırma tablosunda; test yarısı iki kez kullanıldığı için ikinci bakış tamamen bağımsız bir ölçüm değildir.

## Ne ölçüldü

Kör değerlendirme: sistem, her hedefi katalogla eşleştirmeden yalnızca ışık eğrisinden
analiz eder; yıldız parametreleri TIC'ten gelir ve benchmark yıldızları ML eğitiminden
dışlanmıştır. Sonuçlar KOI kataloğundaki sınıflarla (CONFIRMED / FALSE POSITIVE)
karşılaştırılır. Sistem hiçbir gezegeni kesinleştirmez; çıktısı aday/şüphe düzeyindedir.
Yıldız parametreleri Güneş değerlerine düşen (TIC bulunamadı) hedef sayısı: 5 / 100.

## Başlıca metrikler

| Metrik | Değer |
|---|---|
| Hedef sayısı | 100 |
| Hata veren hedef | 0 |
| Tespit oranı (CONFIRMED) | %93.3 [%86.4, %98.5] |
| Periyot eşleşme oranı | %92.9 [%85.7, %98.3] |
| Alias (2x / 0.5x) oranı | %1.8 |
| Göreli yarıçap hatası, medyan [p16, p84] | +0.019 [-0.122, +0.184] (n=52) |
| Göreli derinlik hatası, medyan [p16, p84] | -0.006 [-0.027, +0.013] (n=52) |
| Göreli süre hatası, medyan [p16, p84] | +0.008 [-0.007, +0.041] (n=52) |
| Sahte pozitif yakalama oranı | %72.5 [%58.3, %85.7] |
| Gezegene yanlış SAHTE POZİTİF oranı | %5.0 [%0.0, %11.1] |
| Gezegene SAHTE POZİTİF ŞÜPHESİ oranı | %1.7 [%0.0, %5.4] |
| Sahte pozitiflerde SİNYAL YOK oranı | %12.5 [%2.8, %22.9] |
| ML AUC (fiziksel; yalnız tespit edilen hedefler, n=91) | 0.849 |
| ML AUC (eski; yalnız tespit edilen hedefler, n=91) | 0.900 |
| Medyan çalışma süresi (sn) | 150.3 |

Köşeli parantezler %95 güven aralığıdır (hedefler yerine koyularak 2000 kez yeniden örneklenmiş bootstrap).

Sahte pozitif yakalama (tür bazında): ss: %92.0, co: %57.9, nt: %66.7, ec: %66.7

Durma kuralı (periyot eşleşmesi >= %90, FP yakalama >= %70, gezegene yanlış FP <= %10): karşılandı.

## Karşılaştırma

| Metrik | Dev tur 0 | Dev tur 3 | Test ilk bakış | Bu rapor |
|---|---|---|---|---|
| Tespit oranı (CONFIRMED) | %88.3 | %88.3 | %93.3 | %93.3 |
| Periyot eşleşme oranı | %94.3 | %94.3 | %92.9 | %92.9 |
| Sahte pozitif yakalama oranı | %40.0 | %55.0 | %75.0 | %72.5 |
| Gezegene yanlış SAHTE POZİTİF oranı | %8.3 | %1.7 | %6.7 | %5.0 |
| Gezegene SAHTE POZİTİF ŞÜPHESİ oranı | %0.0 | %0.0 | %1.7 | %1.7 |

## Grafikler

![Periyot doğruluğu](period_accuracy.png)

![Yarıçap hatası](radius_error.png)

![Karışıklık matrisi](confusion.png)

![ROC (yalnız tespit edilen hedefler, n=91)](roc.png)

## Hatalar

### Yanlış periyot (CONFIRMED)

- `K02248.01`: periyot wrong (bulunan 0.76196 g, katalog 2.8181 g); aynı yıldızın başka KOI'sine kilitlendi (P=0.76196 g)
- `K02210.02`: periyot wrong (bulunan 2.8889 g, katalog 210.63 g); aynı yıldızın başka KOI'sine kilitlendi (P=2.8889 g)
- `K04441.01`: periyot double (bulunan 0.68368 g, katalog 0.34184 g)
- `K05706.01`: periyot wrong (bulunan 328.75 g, katalog 425.48 g)

### Gezegene SAHTE POZİTİF denmiş

- `K02368.01`: CONFIRMED hedef, durum SAHTE POZİTİF
- `K03032.01`: CONFIRMED hedef, durum SAHTE POZİTİF
- `K04441.01`: CONFIRMED hedef, durum SAHTE POZİTİF

### Gezegene SAHTE POZİTİF ŞÜPHESİ denmiş

- `K01439.01`: CONFIRMED hedef, durum SAHTE POZİTİF ŞÜPHESİ

### Tespit edilmeyen CONFIRMED

- `K00375.01`: tespit edilmedi (durum SİNYAL YOK)
- `K01989.01`: tespit edilmedi (durum SİNYAL YOK)
- `K04411.01`: tespit edilmedi (durum SİNYAL YOK)
- `K05856.01`: tespit edilmedi (durum SİNYAL YOK)

### Kaçırılan sahte pozitifler (aday sayılmış)

- `K01568.01`: sahte pozitif kaçırıldı (durum ADAY)
- `K01640.01`: sahte pozitif kaçırıldı (durum ADAY)
- `K02089.01`: sahte pozitif kaçırıldı (durum KUVVETLİ ADAY)
- `K02549.01`: sahte pozitif kaçırıldı (durum KUVVETLİ ADAY)
- `K06915.01`: sahte pozitif kaçırıldı (durum ADAY)
- `K08051.01`: sahte pozitif kaçırıldı (durum ADAY)

## Sınırlamalar

- Referans, KOI kataloğudur; katalog etiketleri de kusurlu olabilir.
- Hedef kümesi küçüktür; oranların güven aralıkları geniştir.
- Yarıçap hatası yalnızca periyodu doğru bulunan hedefler üzerinden hesaplanır.
- Hata veren hedefler tespit edilmemiş sayılır ve yukarıda ayrıca listelenir.
- Hedef, yıldız başına CANDIDATE KOI'ler elendikten sonra seçildi; bu yüzden hedef her zaman yıldızın en güçlü
  sinyali değildir (yanlış periyot kimi zaman aynı yıldızın başka KOI'sidir; yukarıda belirtilir).
- ML AUC ve ROC yalnız tespit edilen hedefler üzerindendir (tespit edilemeyenlerin ML puanı yoktur).
- Bu bir araştırma aracının ölçümüdür; sonuçlar gezegen kesinleştirmesi değildir.
