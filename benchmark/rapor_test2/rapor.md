# AstrAI Benchmark Raporu: test2

test2 (temiz küme), tek bakış, kod 299c4b2

## Ne ölçüldü

Kör değerlendirme: sistem, her hedefi katalogla eşleştirmeden yalnızca ışık eğrisinden
analiz eder; yıldız parametreleri TIC'ten gelir ve benchmark yıldızları ML eğitiminden
dışlanmıştır. Sonuçlar KOI kataloğundaki sınıflarla (CONFIRMED / FALSE POSITIVE)
karşılaştırılır. Sistem hiçbir gezegeni kesinleştirmez; çıktısı aday/şüphe düzeyindedir.
Yıldız parametreleri Güneş değerlerine düşen (TIC bulunamadı) hedef sayısı: 10 / 200.

## Başlıca metrikler

| Metrik | Değer |
|---|---|
| Hedef sayısı | 200 |
| Hata veren hedef | 0 |
| Tespit oranı (CONFIRMED) | %98.3 [%95.7, %100.0] |
| Periyot eşleşme oranı | %95.8 [%91.6, %99.1] |
| Alias (2x / 0.5x) oranı | %0.0 |
| Göreli yarıçap hatası, medyan [p16, p84] | +0.043 [-0.138, +0.254] (n=113) |
| Göreli derinlik hatası, medyan [p16, p84] | -0.003 [-0.036, +0.009] (n=113) |
| Göreli süre hatası, medyan [p16, p84] | +0.009 [-0.036, +0.042] (n=113) |
| Sahte pozitif yakalama oranı | %70.0 [%59.5, %79.8] |
| Gezegene yanlış SAHTE POZİTİF oranı | %3.3 [%0.8, %6.8] |
| Gezegene SAHTE POZİTİF ŞÜPHESİ oranı | %2.5 [%0.0, %5.6] |
| Sahte pozitiflerde SİNYAL YOK oranı | %3.8 [%0.0, %8.5] |
| ML AUC (fiziksel; yalnız tespit edilen hedefler, n=195) | 0.878 |
| ML AUC (eski; yalnız tespit edilen hedefler, n=195) | 0.899 |
| Medyan çalışma süresi (sn) | 143.7 |

Köşeli parantezler %95 güven aralığıdır (hedefler yerine koyularak 2000 kez yeniden örneklenmiş bootstrap).

Sahte pozitif yakalama (tür bazında): ss: %82.1, co: %50.0, nt: %69.0, ec: %52.9

Durma kuralı (periyot eşleşmesi >= %90, FP yakalama >= %70, gezegene yanlış FP <= %10): karşılandı.

## Grafikler

![Periyot doğruluğu](period_accuracy.png)

![Yarıçap hatası](radius_error.png)

![Karışıklık matrisi](confusion.png)

![ROC (yalnız tespit edilen hedefler, n=195)](roc.png)

## Hatalar

### Yanlış periyot (CONFIRMED)

- `K00490.02`: periyot wrong (bulunan 4.3932 g, katalog 1071.2 g); aynı yıldızın başka KOI'sine kilitlendi (P=4.3932 g)
- `K02423.01`: periyot wrong (bulunan 0.45462 g, katalog 45.126 g)
- `K03936.02`: periyot wrong (bulunan 141.61 g, katalog 13.027 g); aynı yıldızın başka KOI'sine kilitlendi (P=141.61 g)
- `K04160.01`: periyot wrong (bulunan 345.12 g, katalog 3.032 g)
- `K05447.02`: periyot wrong (bulunan 7.2542 g, katalog 3.8759 g)

### Gezegene SAHTE POZİTİF denmiş

- `K01450.01`: CONFIRMED hedef, durum SAHTE POZİTİF
- `K02423.01`: CONFIRMED hedef, durum SAHTE POZİTİF
- `K03794.01`: CONFIRMED hedef, durum SAHTE POZİTİF
- `K04160.01`: CONFIRMED hedef, durum SAHTE POZİTİF

### Gezegene SAHTE POZİTİF ŞÜPHESİ denmiş

- `K00351.01`: CONFIRMED hedef, durum SAHTE POZİTİF ŞÜPHESİ
- `K00722.01`: CONFIRMED hedef, durum SAHTE POZİTİF ŞÜPHESİ
- `K03975.01`: CONFIRMED hedef, durum SAHTE POZİTİF ŞÜPHESİ

### Tespit edilmeyen CONFIRMED

- `K01274.01`: tespit edilmedi (durum SİNYAL YOK)
- `K04491.01`: tespit edilmedi (durum SİNYAL YOK)

### Kaçırılan sahte pozitifler (aday sayılmış)

- `K00995.01`: sahte pozitif kaçırıldı (durum KUVVETLİ ADAY)
- `K02265.01`: sahte pozitif kaçırıldı (durum ADAY)
- `K02283.01`: sahte pozitif kaçırıldı (durum KUVVETLİ ADAY)
- `K02396.01`: sahte pozitif kaçırıldı (durum ADAY)
- `K02446.01`: sahte pozitif kaçırıldı (durum ADAY)
- `K02642.01`: sahte pozitif kaçırıldı (durum KUVVETLİ ADAY)
- `K02975.01`: sahte pozitif kaçırıldı (durum KUVVETLİ ADAY)
- `K03608.01`: sahte pozitif kaçırıldı (durum ADAY)
- `K04023.01`: sahte pozitif kaçırıldı (durum KUVVETLİ ADAY)
- `K04191.01`: sahte pozitif kaçırıldı (durum ADAY)
- `K04476.01`: sahte pozitif kaçırıldı (durum ADAY)
- `K04988.01`: sahte pozitif kaçırıldı (durum ADAY)
- `K05055.01`: sahte pozitif kaçırıldı (durum ADAY)
- `K04825.01`: sahte pozitif kaçırıldı (durum ADAY)
- `K05419.01`: sahte pozitif kaçırıldı (durum ADAY)
- `K06280.01`: sahte pozitif kaçırıldı (durum ADAY)
- `K06755.01`: sahte pozitif kaçırıldı (durum KUVVETLİ ADAY)
- `K07725.01`: sahte pozitif kaçırıldı (durum ADAY)
- `K07860.01`: sahte pozitif kaçırıldı (durum ADAY)
- `K07761.01`: sahte pozitif kaçırıldı (durum ADAY)
- `K08073.01`: sahte pozitif kaçırıldı (durum ADAY)

## Sınırlamalar

- Referans, KOI kataloğudur; katalog etiketleri de kusurlu olabilir.
- Hedef kümesi küçüktür; oranların güven aralıkları geniştir.
- Yarıçap hatası yalnızca periyodu doğru bulunan hedefler üzerinden hesaplanır.
- Hata veren hedefler tespit edilmemiş sayılır ve yukarıda ayrıca listelenir.
- Hedef, yıldız başına CANDIDATE KOI'ler elendikten sonra seçildi; bu yüzden hedef her zaman yıldızın en güçlü
  sinyali değildir (yanlış periyot kimi zaman aynı yıldızın başka KOI'sidir; yukarıda belirtilir).
- ML AUC ve ROC yalnız tespit edilen hedefler üzerindendir (tespit edilemeyenlerin ML puanı yoktur).
- Bu bir araştırma aracının ölçümüdür; sonuçlar gezegen kesinleştirmesi değildir.
