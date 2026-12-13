# RGES-PIT veri şeması (mikromercek modülü)

Bu belge Task C3 Step 1 keşfinin sonucudur. Tüm kolon adları, sayılar ve
birimler aşağıdaki sabit revizyonların Parquet footer'larından, `README.md`
dosyalarından ve indirilen metadata tablolarından okunmuştur. Spec'te ya da
planda varsayılmış kolon adı yoktur. Kod karşılığı:
`astrai/microlens/data/rgespit.py`.

## Depolar ve sabit revizyonlar

| Depo | Sabit | Commit hash | Tarih (UTC) | Erişim |
| :--- | :--- | :--- | :--- | :--- |
| `RGES-PIT/MachineLearning` | `REVISION` | `a338d5bab441b5caf551d2fea9469aadfdc81ec1` | 2026-08-18 23:12 | açık, gated değil, token gerekmez |
| `RGES-PIT/FalsePositives` | `REVISION_FP` | `d0354dcc2f9ed498e6eb62341e894614fac286e1` | 2026-10-19 02:27 | açık, gated değil, token gerekmez |

Her iki hash de keşif anındaki en son commit'tir. Tüm okumalar bu hash'leri
geçirir (`hf_hub_download(..., revision=...)`,
`HfFileSystem` yolu `datasets/<repo>@<hash>/<dosya>`).

## RGES-PIT/MachineLearning

Lisans CC0-1.0. Simülatör gulls, yıldız popülasyonları synthpop.

| Dosya | Boyut | Satır | Row group |
| :--- | ---: | ---: | ---: |
| `RMDC26_ML_Data_obs.parquet` | 174.24 GB | 18,706,319,239 | 17,845 |
| `RMDC26_ML_Data_meta.parquet` | 149.2 MB | 377,999 | 1 |
| `RMDC26_ML_Data_epoch.parquet` | 4.1 MB | 98,974 | 1 |

README bu revizyonda eskimiştir. 372,655 metadata satırı ve 18.44 milyar
gözlem yazar. Footer'daki gerçek değerler yukarıdadır.

### Gözlem tablosu (`_obs`)

| Kolon | Tip | Birim / anlam | Adaptör |
| :--- | :--- | :--- | :--- |
| `event_id` | int64 | olay kimliği (meta ile FK) | okunur |
| `epoch_id` | int64 | epoch kimliği (epoch ile FK) | okunur |
| `filt` | string | `F087`, `F146`, `F213` | okunur → `band` |
| `flux_uJy` | double | ölçülen akı, μJy | okunur → `mag` |
| `flux_err_uJy` | double | akı hatası, μJy | okunur → `mag_err` |
| `true_flux_uJy` | double | gürültüsüz gerçek akı, μJy | **asla okunmaz** (yer gerçeği, dosyanın ~%45'i) |
| `saturation_flag` | int64 | 0 = doymamış, 1 = doymuş | okunur, 1 olanlar atılır |

Footer'da `saturation_flag` int64'tür (README "float64" der).

**Fiziksel düzen (footer istatistikleriyle doğrulandı):** Dosya 16 "geçiş"ten
oluşur. Geçiş p, `(event_id − 3000) mod 16` kalanı aynı olan olayları
`event_id` sırasıyla tutar. Geçiş içinde row group'ların `event_id` aralıkları
sıralıdır, yalnızca sınırda bir olay iki komşu row group'a bölünebilir
(17,829 sınır). Bir row group ~1,048,576 satır, ~21 olay, sıkıştırılmış
~10 MB'tır. Gerekli altı kolon (true_flux hariç) row group başına ~5.3 MB.
377,999 metadata kimliğinin hepsi, kalan kuralıyla tam olarak bir geçişe
düşer. Adaptör bu yüzden bir olay için yalnızca o geçişte aralığı onu kapsayan
row group(lar)ı okur (`locate_row_groups`).

Olay başına ~49,488 gözlem vardır. Örnek olay 92284: F146 46,488, F087 1,501,
F213 1,499 nokta.

### Epoch tablosu (`_epoch`)

| Kolon | Tip | Birim |
| :--- | :--- | :--- |
| `epoch_id` | int64 | PK |
| `bjd` | double | Barycentric Julian Date, tam JD (2461447.76 – 2463164.50) |
| `obs_x`, `obs_y`, `obs_z` | double | gözlemevi konumu, AU, Güneş Sistemi barimerkezine göre |

### Metadata tablosu (`_meta`)

79 kolon. Adaptörün kullandıkları:

| Kolon | Tip | Anlam | İç şemadaki yeri |
| :--- | :--- | :--- | :--- |
| `name` | string | `RMDC26_XXXXXX` | `MLLightCurve.event_id`, `MLLabel.event_id` |
| `event_id` | int64 | obs ile birleştirme anahtarı | birleştirme |
| `sim_label` | string | simülasyon kategorisi (etiket) | `MLLabel.cls` (aşağıdaki eşleme) |
| `t0lens1` | double | birincil merceğin en yakın geçiş zamanı, tam JD (BJD) | `MLLabel.t0` (− 2450000) |
| `u0lens1` | double | etki parametresi, θE biriminde | `MLLabel.u0` |
| `tE_helio` | double | Einstein süresi, gün, barimerkezli çerçeve | `MLLabel.tE` |
| `rho` | double | kaynak yarıçapı / θE | `MLLabel.rho` |
| `Planet_q` | double | gezegen/yıldız kütle oranı (tek mercekte NaN) | `MLLabel.q` |
| `Planet_s` | double | izdüşüm ayrımı, θE biriminde (tek mercekte NaN) | `MLLabel.s` |
| `ObsGroup_0_chi2` | double | iki mercekte χ²(PSPL fit) − χ²(gerçek); tek mercekte χ²(düz) − χ²(gerçek) | `lc.meta["sim"]["obsgroup0_chi2"]` ve seçim filtresi |
| `is_out_of_season` | bool | t0lens1 sezon boşluğunda mı | `lc.meta["sim"]["is_out_of_season"]` |
| `Source_Is_Binary` | double | 2S2L'de 0/1/2 (1S1L ve 1S2L'de NaN) | seçim filtresi |
| `final_weight` | double | popülasyon ağırlığı | `lc.meta["sim"]["final_weight"]` |

Diğer kolonlar (README ile aynı adlar): `SubRun`, `Field`, `EventID`,
`tE_ref`, `alpha`, `piE`, `piEE`, `piEN`, `piEll`, `piErp`, `rE`, `thetaE`,
`ra_deg`, `dec_deg`, `galactic_l`, `galactic_b`, `murel_helio_alpha`,
`murel_helio_delta`, `murel_helio_l`, `murel_helio_b` (son dördü README'de
yok), `fs_*`, `fs2_*`, `Lens_*`, `Source_*`, `Source2_*` (F087/F146/F213 ve
fiziksel parametreler), `Source_q`, `Source_combined_logP`,
`Source_total_mass`, `Planet_mass`, `Planet_period`, `Planet_semimajoraxis`,
`Planet_orbphase`, `Planet_inclination`, `extinction_F087/F146/F213`.

`lc.meta["sim"]` simülasyon gerçeğidir. Yalnızca değerlendirme ve alt küme
analizi içindir, öznitelik ya da fit girdisi olarak kullanılmaz.

Olay kimlikleri ardışıktır (adım çoğunlukla 1). Alan (`Field`, 129 değer)
ve alt koşu (`SubRun`) kimlik boyunca karışıktır, komşu kimlikler aynı alandan
gelmez.

## Birimler ve dönüşümler

**Zaman.** İç birim gün, HJD − 2450000. Veri BJD verir.
`t = bjd − 2450000`, `MLLabel.t0 = t0lens1 − 2450000`. BJD (TDB, barimerkez)
ile HJD (heliosentrik) arasındaki fark bu hedef için bir dakikanın altındadır,
sınıflandırma ölçeğinde ihmal edilir ve düzeltme yapılmaz.

**Parlaklık.** İç birim kadir. Akı μJy olduğundan AB sistemiyle çevrilir:

```
mag     = 23.9 − 2.5 · log10(flux_uJy)          (AB: 3631 Jy ↔ 0 mag)
mag_err = (2.5 / ln 10) · flux_err_uJy / flux_uJy ≈ 1.0857 · flux_err_uJy / flux_uJy
```

`flux_uJy ≤ 0` olan noktaların kadiri tanımsızdır ve atılır. `saturation_flag
== 1` olan noktalar da atılır. Atılan sayılar `lc.meta["n_dropped_nonpositive"]`
ve `lc.meta["n_dropped_saturated"]` içine yazılır.

Sıfır noktası kontrolü: olay 92284'te taban akının medyanı ile metadata'daki
`Source_<band> + 2.5·log10(fs_<band>)` karşılaştırıldığında örtük sıfır
noktası F146 23.43, F087 23.62, F213 23.43 çıkar, AB'nin 23.9'u değil. Yani
metadata'daki `Source_*`/`Lens_*` kadirleri AB değildir (büyük olasılıkla
Vega tabanlı). Adaptör akıyı fiziksel tanımı belli olan AB'ye çevirir. Bu
yüzden `mag` ile metadata kadirleri arasında banda bağlı sabit bir fark
(~0.3–0.5 mag) beklenir.

**Bant adları.** `F087`, `F146`, `F213` olduğu gibi `band` alanına yazılır.

## Etiketler → MLClass

`sim_label` değer kümesi (377,999 satırın tamamından):

| `sim_label` | Olay | Mercek | `Planet_q` aralığı | `ObsGroup_0_chi2 > 160` |
| :--- | ---: | :--- | :--- | ---: |
| `RMDC26_1S1L_ML` | 299,466 | 1 | NaN | – |
| `RMDC26_1S2L_ML` | 35,647 | 2 (yıldız + gezegen) | 1.04e-7 – 0.02997, NaN yok | 27,452 |
| `RMDC26_2S2L_ML` | 42,886 | 2 (yıldız + gezegen), kaynak ikili olabilir | 1.00e-7 – 0.02981, NaN yok | 33,891 |

Eşleme fizikle yapılır, `class_from_lens(n_lenses, q, is_variable=False)`:

| `sim_label` | `N_LENSES` | Sınıf |
| :--- | :---: | :--- |
| `RMDC26_1S1L_ML` | 1 | `SINGLE_LENS` |
| `RMDC26_1S2L_ML` | 2 | `class_from_lens(2, Planet_q)` → bu revizyonda hep `PLANETARY_ANOMALY` |
| `RMDC26_2S2L_ML` | 2 | `class_from_lens(2, Planet_q)` → bu revizyonda hep `PLANETARY_ANOMALY` |
| başka bir değer | – | `to_internal` `ValueError("Bilinmeyen etiket: ...")` fırlatır |

Gerekçe:

- Mercek sayısı simülasyon adından gelir (`xSyL`: x kaynak, y mercek).
- İki mercekli olaylarda sınıfı `Planet_q` belirler. Bu revizyonda en büyük
  q 0.02997'dir, `PLANET_Q_MAX = 0.03`'ün altında. Bu yüzden **veri setinde
  `BINARY_STAR` (q ≥ 0.03) olay yoktur.** Sonraki bir revizyonda q ≥ 0.03
  gelirse aynı kod onu `BINARY_STAR` yapar.
- İkili kaynak (2S2L, `Source_Is_Binary ≠ 0`) ikili mercek değildir.
  `BINARY_STAR` olarak etiketlenmez.
- İki mercekli bir olayda `Planet_q` NaN ise `to_internal` `ValueError`
  fırlatır, sessizce `BINARY_STAR` demez. Bu revizyonda böyle satır sayısı 0.
- `VARIABLE_OR_ARTIFACT` yalnızca `RGES-PIT/FalsePositives` deposundan gelir.

## `load_subset` seçim izin listesi

`load_subset` metadata'dan seçim yaparken yalnızca şu olayları aday sayar
(`select_events`). Kurallar sırayla uygulanır, sayılar bir önceki kuraldan
sonra ek olarak dışarıda kalanlardır.

| Kural | Ek olarak dışarıda kalan (bu revizyon) | Neden |
| :--- | ---: | :--- |
| `sim_label` `LABEL_MAP`'te olmalı | 0 | bilinmeyen sınıf seçime girmez |
| İki mercekte `Planet_q` sonlu olmalı | 0 | q'suz olay sınıflanamaz |
| İki mercekte `ObsGroup_0_chi2 > 160` | 8,195 (1S2L) + 8,995 (2S2L) = 17,190 | README'ye göre 160 altında ışık eğrisinde anomali görünmez. Bunları `PLANETARY_ANOMALY` saymak etiket gürültüsü olur |
| 2S2L'de `Source_Is_Binary == 0` | 11,338 (=1) + 9,084 (=2) = 20,422 | ikili kaynakta χ² farkı gezegenden değil kaynaktan gelebilir. Etiket saflığı için dışarıda |

Kalan adaylar: `SINGLE_LENS` 299,466, `PLANETARY_ANOMALY` 27,452 (1S2L) +
13,469 (2S2L) = 40,921, `BINARY_STAR` 0.

Bilerek tutulanlar:

- `is_out_of_season == True` olaylar (1S1L'de 94,949). Zirvesi gözlenmemiş
  olaylar Review Focus 1 için gereklidir.
- 1S1L'de `ObsGroup_0_chi2 < 60` olan 871 olay (466'sında ≤ 0). README'deki
  "χ²_düz − χ²_gerçek > 60" kesimiyle çelişen ama veri setinde bulunan zayıf
  olaylardır.

Seçim: her sınıf için kimlikler sıralanır,
`np.random.default_rng(seed).choice(..., replace=False)` ile
`min(n_per_class, aday sayısı)` olay alınır.

Uyarı (sonraki task'lar için): README'ye göre iki mercekli simülasyonlarda
gulls koordinat dönüşümü (`croin`) yüzünden `t0lens1`/`u0lens1` ışık
eğrisindeki zirveyi göstermeyebilir, anomali sezon içinde olsa bile.
Değerlendirmede gerçek t0 ile kesit zamanı seçen kod bunu hesaba katmalıdır.

## RGES-PIT/FalsePositives

Değişen yıldız ve parlama kirleticileri. OGLE ve UKIRT verisinden Gaussian
süreçle yeniden örneklenmiş, Roman filtrelerine çevrilmiş ve kadirleri
15–24 aralığına kaydırılmış eğriler (parlamalar TESS'ten).

| Dosya | Boyut | `vartype` (meta) | Meta satırı |
| :--- | ---: | :--- | ---: |
| `fl.parquet` | 1158.6 MB | `fl` | 1,150 |
| `cv.parquet` | 1240.7 MB | `cv_dn` | 1,100 |
| `ell.parquet` | 1225.0 MB | `ell` | 1,000 |
| `dsct.parquet` | 1224.8 MB | `dsct` | 1,000 |
| `ecl.parquet` | 1235.2 MB | `ecl` | 1,000 |
| `rrlyr.parquet` | 1224.6 MB | `rrlyrae` | 991 |
| `lpv.parquet` | 1233.7 MB | `lpv` | 991 |
| `t2cep.parquet` | 123.6 MB | `t2cep` | 100 |
| `hb.parquet` | 112.8 MB | `hb` | 93 |
| `cep.parquet` | 29.5 MB | `cep` | 24 |
| `meta.parquet` | 0.16 MB | – | 7,449 |

`vartype` ile dosya adı her zaman aynı değildir (`cv_dn` → `cv.parquet`,
`rrlyrae` → `rrlyr.parquet`). Eşleme `FP_FILES` sabitindedir. Haritada olmayan
`vartype` `ValueError("Bilinmeyen etiket: ...")` fırlatır.

`meta.parquet` kolonları: `name` (string), `filename` (üreticinin yerel FITS
yolu, kullanılmaz), `vartype` (string).

Eğri dosyalarının kolonları (hepsinde aynı):

| Kolon | Tip | Birim | İç şema |
| :--- | :--- | :--- | :--- |
| `name` | string | nesne adı, meta ile anahtar | `event_id` |
| `JD` | double | Julian Date, tam JD (2461631.5 – 2462613.5). Zaman standardı belirtilmemiş | `t = JD − 2450000` |
| `mag` | double | kadir (fotometrik sistem belirtilmemiş) | `mag` |
| `mag_error` | double | kadir | `mag_err` |
| `filter` | string | `F087`, `F146`, `F213` (ECL'de F213 yok) | `band` |

Eğri başına ~54,108 nokta. `cep`, `hb`, `cv` ve benzerlerinde her row group
tek bir nesnedir. `fl`'de bir row group ~19 nesne taşır. Row group'lar `name`
min/max istatistiğiyle seçilir.

FP zamanı düz JD olarak gelir. HJD'ye çevrilmez (bulge yönünde fark en çok
~±8 dk, sınıflandırma için ihmal edilir). FP kadirlerinin sistemi belirtilmemiştir.
ML tarafındaki AB kadirleriyle aynı sistemde olduğu doğrulanamaz (bkz. Riskler).

Tüm FP eğrileri `VARIABLE_OR_ARTIFACT` olur. `MLLabel`'da t0/u0/tE/q/s/rho
`None`, `source = "rgespit-fp:<vartype>"`.

FP README ECL'de F213 olmadığını yazar. Örneklenen
`OGLE-BLG-ECL-034529` eğrisinde ise 1,704 F213 noktası vardır.

## Ölçümler (2026-12-13, bu makine, token'sız erişim)

| Çağrı | Olay | Row group | Okunan gözlem baytı | Footer | Getirme süresi | Önbellek dosyası |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `load_subset(n_per_class=5, seed=0)` | 10 (5 SINGLE + 5 PLANETARY) | 11 | 62.0 MB | 15.0 MB | 21 s | 4.36 MB |
| `load_false_positives(n=5, seed=0)` | 5 | 5 | 6.2 MB | 3.3 MB | 15 s | 5.08 MB |

Ek olarak bir kez metadata + epoch (153.3 MB) ve FP meta (0.16 MB) indirilir.
Etkin hız ~3 MB/s (16 paralel istek). Önbellekten ikinci çağrı 0.2 s.
`data/microlens/` toplam 156 MB.

Olay başına: ML ~5.6 MB okuma (rastgele seçimde her olay ayrı row group'a
düşer), ~436 KB önbellek (float64). FP ~1.23 MB okuma, ~1.0 MB önbellek.

Kadir aralığı örnekte: ML medyanları 20.1–24.2, FP medyanları 16.5–18.6.
Zaman aralığı: ML 11447.8–13164.5 (1717 gün), FP 11631.5–12613.5 (982 gün).
Atılan noktalar: 10 ML olayın 6'sında `flux_uJy ≤ 0` olan 303–766 nokta
(%0.6–1.5), doymuş nokta 0.

## Riskler

1. `BINARY_STAR` sınıfı için bu verilerde örnek yoktur (bkz. Etiketler).
2. Sınıflar arasında kolay sızıntı. FP eğrileri ML'den hem belirgin biçimde
   parlaktır (medyan ~17 ve ~22 mag) hem de daha kısa bir zaman aralığını kapsar
   (982 ve 1717 gün). Mutlak kadir, toplam süre ya da nokta sayısı kullanan bir
   öznitelik `VARIABLE_OR_ARTIFACT`'ı veriden değil kaynaktan öğrenir.
   Öznitelikler taban seviyeye ve olay ölçeğine göreli olmalıdır.
3. Sönük olaylarda `flux ≤ 0` noktalarını atmak tabanı az da olsa parlak yöne
   kaydırır (yalnızca pozitif gürültü kalır). Etki sınırlıdır (%≤1.5 nokta),
   ama sönük kaynaklarda fit tabanı için bilinmelidir.
4. Tam kadans çok büyüktür: olay başına ~49.5k (ML) / ~54k (FP) nokta. 20k
   olaylık varsayılan alt küme disk, bellek ve süre sınırlarını aşar (Task C3
   raporu).
