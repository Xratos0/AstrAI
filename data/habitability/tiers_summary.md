# Atmosfer karakterizasyonu önceliği: özet

Katalog çekme tarihi: 2026-12-19T03:41:57+00:00

Bu seviyeler atmosfer karakterizasyonu önceliğidir; hiçbir gezegen için yüzey koşulu ya da biyolojik bir sonuç ifade etmez.

- Hata payı olmayan girdilerden (nokta değer; `no_uncertainty:<sütun>` etiketi) hesaplanan 0.00 ya da 1.00 olasılıklar bir basamak fonksiyonunun sonucudur; kesinlik anlamına gelmez.
- Arşivin kendi hesapladığı değerler ölçüm sayılmaz: hesaplanmış yarıçap (`rade_calculated`), sınır değerli yarıçap (`rade_limit`), üst/alt sınır kütle (`mass_upper_limit`, `mass_lower_limit`) ve kütle-yarıçap ilişkisinden gelen kütle (`mass_from_mr`) kullanılmaz.
- TSM ve ESM yalnızca geçiş yapan gezegenler için hesaplanır; geçiş yapmayanlar `non_transiting` etiketi taşır ve `jwst_observable` olamaz.

Toplam gezegen: 6488

## Seviye sayıları

| Seviye | Anlam | Sayı |
| --- | --- | --- |
| T0 | Elenmiş (yüksek güven) | 5525 |
| T1 | Yetersiz veri / belirsiz | 904 |
| T2 | İyimser HZ adayı, bileşim belirsiz | 38 |
| T3 | Kayalık HZ adayı | 18 |
| T4 | JWST atmosfer kısıtı mevcut | 3 |

## T3: Kayalık HZ adayı

| Ad | P(HZ muhafazakâr) | P(kayalık) | TSM | ESM | Etiketler | Gerekçe |
| --- | --- | --- | --- | --- | --- | --- |
| GJ 1002 b | 1.00 | 1.00 | ölçülmedi | ölçülmedi | m_dwarf;msini_only;non_transiting;rade_calculated | P(HZ, muhafazakâr) = 1.00 ≥ 0.5 ve P(kayalık) = 1.00 ≥ 0.7 / yarıçap arşivde hesaplanmış değer (Calculated Value), ölçüm değil: kullanılmadı / geçiş yapmıyor (tran_flag ≠ 1): TSM ve ESM geçiş/örtülme geometrisi gerektirir, hesaplanmadı / yalnızca M·sin(i) biliniyor: kütle alt sınırdır, bu nedenle P(kayalık) bir üst tahmindir |
| GJ 1061 d | 1.00 | 1.00 | ölçülmedi | ölçülmedi | m_dwarf;msini_only;non_transiting;rade_calculated | P(HZ, muhafazakâr) = 1.00 ≥ 0.5 ve P(kayalık) = 1.00 ≥ 0.7 / yarıçap arşivde hesaplanmış değer (Calculated Value), ölçüm değil: kullanılmadı / geçiş yapmıyor (tran_flag ≠ 1): TSM ve ESM geçiş/örtülme geometrisi gerektirir, hesaplanmadı / yalnızca M·sin(i) biliniyor: kütle alt sınırdır, bu nedenle P(kayalık) bir üst tahmindir |
| Kepler-442 b | 0.78 | 0.99 | ölçülmedi | 0.0 | mass_from_mr;tsm_no_mass | P(HZ, muhafazakâr) = 0.78 ≥ 0.5 ve P(kayalık) = 0.99 ≥ 0.7 / kütle arşivde kütle-yarıçap ilişkisinden hesaplanmış (M-R relationship), ölçüm değil: P(kayalık) ve TSM'de kullanılmadı |
| Wolf 1069 b | 1.00 | 1.00 | ölçülmedi | ölçülmedi | m_dwarf;msini_only;non_transiting;rade_calculated | P(HZ, muhafazakâr) = 1.00 ≥ 0.5 ve P(kayalık) = 1.00 ≥ 0.7 / yarıçap arşivde hesaplanmış değer (Calculated Value), ölçüm değil: kullanılmadı / geçiş yapmıyor (tran_flag ≠ 1): TSM ve ESM geçiş/örtülme geometrisi gerektirir, hesaplanmadı / yalnızca M·sin(i) biliniyor: kütle alt sınırdır, bu nedenle P(kayalık) bir üst tahmindir |
| Teegarden's Star c | 1.00 | 1.00 | ölçülmedi | ölçülmedi | m_dwarf;msini_only;non_transiting;rade_calculated | P(HZ, muhafazakâr) = 1.00 ≥ 0.5 ve P(kayalık) = 1.00 ≥ 0.7 / yarıçap arşivde hesaplanmış değer (Calculated Value), ölçüm değil: kullanılmadı / geçiş yapmıyor (tran_flag ≠ 1): TSM ve ESM geçiş/örtülme geometrisi gerektirir, hesaplanmadı / yalnızca M·sin(i) biliniyor: kütle alt sınırdır, bu nedenle P(kayalık) bir üst tahmindir |
| Proxima Cen b | 1.00 | 1.00 | ölçülmedi | ölçülmedi | m_dwarf;msini_only;non_transiting;rade_calculated | P(HZ, muhafazakâr) = 1.00 ≥ 0.5 ve P(kayalık) = 1.00 ≥ 0.7 / yarıçap arşivde hesaplanmış değer (Calculated Value), ölçüm değil: kullanılmadı / geçiş yapmıyor (tran_flag ≠ 1): TSM ve ESM geçiş/örtülme geometrisi gerektirir, hesaplanmadı / yalnızca M·sin(i) biliniyor: kütle alt sınırdır, bu nedenle P(kayalık) bir üst tahmindir |
| Kepler-1649 c | 0.96 | 1.00 | ölçülmedi | 0.1 | m_dwarf;mass_from_mr;tsm_no_mass | P(HZ, muhafazakâr) = 0.96 ≥ 0.5 ve P(kayalık) = 1.00 ≥ 0.7 / kütle arşivde kütle-yarıçap ilişkisinden hesaplanmış (M-R relationship), ölçüm değil: P(kayalık) ve TSM'de kullanılmadı |
| TOI-715 b | 0.94 | 0.78 | ölçülmedi | 0.1 | m_dwarf;mass_from_mr;tsm_no_mass | P(HZ, muhafazakâr) = 0.94 ≥ 0.5 ve P(kayalık) = 0.78 ≥ 0.7 / kütle arşivde kütle-yarıçap ilişkisinden hesaplanmış (M-R relationship), ölçüm değil: P(kayalık) ve TSM'de kullanılmadı |
| GJ 1002 c | 0.94 | 1.00 | ölçülmedi | ölçülmedi | m_dwarf;msini_only;non_transiting;rade_calculated | P(HZ, muhafazakâr) = 0.94 ≥ 0.5 ve P(kayalık) = 1.00 ≥ 0.7 / yarıçap arşivde hesaplanmış değer (Calculated Value), ölçüm değil: kullanılmadı / geçiş yapmıyor (tran_flag ≠ 1): TSM ve ESM geçiş/örtülme geometrisi gerektirir, hesaplanmadı / yalnızca M·sin(i) biliniyor: kütle alt sınırdır, bu nedenle P(kayalık) bir üst tahmindir |
| Kepler-186 f | 0.63 | 1.00 | ölçülmedi | 0.0 | m_dwarf;mass_from_mr;tsm_no_mass | P(HZ, muhafazakâr) = 0.63 ≥ 0.5 ve P(kayalık) = 1.00 ≥ 0.7 / kütle arşivde kütle-yarıçap ilişkisinden hesaplanmış (M-R relationship), ölçüm değil: P(kayalık) ve TSM'de kullanılmadı |
| Kepler-1229 b | 1.00 | 0.97 | ölçülmedi | 0.0 | m_dwarf;mass_from_mr;tsm_no_mass | P(HZ, muhafazakâr) = 1.00 ≥ 0.5 ve P(kayalık) = 0.97 ≥ 0.7 / kütle arşivde kütle-yarıçap ilişkisinden hesaplanmış (M-R relationship), ölçüm değil: P(kayalık) ve TSM'de kullanılmadı |
| GJ 3378 b | 0.59 | 0.96 | ölçülmedi | ölçülmedi | m_dwarf;msini_only;non_transiting;rade_calculated | P(HZ, muhafazakâr) = 0.59 ≥ 0.5 ve P(kayalık) = 0.96 ≥ 0.7 / yarıçap arşivde hesaplanmış değer (Calculated Value), ölçüm değil: kullanılmadı / geçiş yapmıyor (tran_flag ≠ 1): TSM ve ESM geçiş/örtülme geometrisi gerektirir, hesaplanmadı / yalnızca M·sin(i) biliniyor: kütle alt sınırdır, bu nedenle P(kayalık) bir üst tahmindir |
| Kepler-62 f | 1.00 | 1.00 | ölçülmedi | 0.0 | mass_upper_limit;no_uncertainty:pl_insol;tsm_no_mass | P(HZ, muhafazakâr) = 1.00 ≥ 0.5 ve P(kayalık) = 1.00 ≥ 0.7 / kütle arşivde üst sınır, ölçüm değil: P(kayalık) ve TSM'de kullanılmadı |
| TRAPPIST-1 e | 1.00 | 1.00 | 20.2 | 0.2 | hz_extrapolated;jwst_observable;m_dwarf | P(HZ, muhafazakâr) = 1.00 ≥ 0.5 ve P(kayalık) = 1.00 ≥ 0.7 / yıldız sıcaklığı Kopparapu aralığı (2600–7200 K) dışında: HZ aralık dışına ekstrapolasyonla hesaplandı |
| TRAPPIST-1 f | 1.00 | 0.99 | 17.2 | 0.1 | hz_extrapolated;jwst_observable;m_dwarf | P(HZ, muhafazakâr) = 1.00 ≥ 0.5 ve P(kayalık) = 0.99 ≥ 0.7 / yıldız sıcaklığı Kopparapu aralığı (2600–7200 K) dışında: HZ aralık dışına ekstrapolasyonla hesaplandı |
| TRAPPIST-1 g | 1.00 | 0.91 | 15.4 | 0.0 | hz_extrapolated;jwst_observable;m_dwarf | P(HZ, muhafazakâr) = 1.00 ≥ 0.5 ve P(kayalık) = 0.91 ≥ 0.7 / yıldız sıcaklığı Kopparapu aralığı (2600–7200 K) dışında: HZ aralık dışına ekstrapolasyonla hesaplandı |
| TOI-700 d | 0.82 | 1.00 | ölçülmedi | 0.1 | m_dwarf;mass_from_mr;tsm_no_mass | P(HZ, muhafazakâr) = 0.82 ≥ 0.5 ve P(kayalık) = 1.00 ≥ 0.7 / kütle arşivde kütle-yarıçap ilişkisinden hesaplanmış (M-R relationship), ölçüm değil: P(kayalık) ve TSM'de kullanılmadı |
| LP 890-9 c | 0.69 | 1.00 | ölçülmedi | 0.2 | m_dwarf;mass_upper_limit;tsm_no_mass | P(HZ, muhafazakâr) = 0.69 ≥ 0.5 ve P(kayalık) = 1.00 ≥ 0.7 / kütle arşivde üst sınır, ölçüm değil: P(kayalık) ve TSM'de kullanılmadı |

## T4: JWST atmosfer kısıtı mevcut

| Ad | P(HZ muhafazakâr) | P(kayalık) | TSM | ESM | Etiketler | Gerekçe |
| --- | --- | --- | --- | --- | --- | --- |
| K2-18 b | 0.17 | 0.03 | 35.3 | 0.3 | m_dwarf;possible_subneptune | CH₄ ~4σ; CO₂ ve DMS için sağlam kanıt yok (bağımsız yeniden analizler) / atmosfer karakterizasyonu önceliği: sonuç mevcut |
| LTT 1445 A b | 0.00 | 0.70 | 36.6 | 7.3 | jwst_observable;m_dwarf | pCO₂ < 0,6 mbar, yüzey basıncı ≲ 0,1 bar / atmosfer karakterizasyonu önceliği: sonuç mevcut |
| GJ 3929 b | 0.00 | 0.92 | 14.5 | 4.5 | jwst_observable;m_dwarf | Tam veri seti çıplak kayayla uyumlu; yalnızca kalın CO₂ atmosferi (termal evirme yok) >3σ dışlanıyor / atmosfer karakterizasyonu önceliği: sonuç mevcut |

## Kaynağı doğrulanmamış JWST kayıtları

Bu kayıtlar ayrıca listelenir ve T4 seviyesini belirlemez.

- TRAPPIST-1 b: Referans uyuşmuyor: arXiv:2508.12865 'An empirical determination of the Cosmic Shoreline' (Meni-Gallardo ve Pallé) makalesi; TRAPPIST-1 b faz eğrisi değil. Doğru kaynak bulunmadı.
- TRAPPIST-1 c: Referans uyuşmuyor: arXiv:2606.07511 özeti GJ 3929 b makalesidir; TRAPPIST-1 c anılmıyor. Doğru kaynak bulunmadı.
