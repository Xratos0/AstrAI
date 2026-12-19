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
| `name` | string | `RMDC26_XXXXXX` | gerçek tablosu `name`. `event_id` bundan türetilen opak kimlik (`event_id_for`) |
| `event_id` | int64 | obs ile birleştirme anahtarı | birleştirme, gerçek tablosu `rgespit_event_id` |
| `sim_label` | string | simülasyon kategorisi (etiket) | `MLLabel.cls` (aşağıdaki eşleme), gerçek tablosu `sim_label` |
| `t0lens1` | double | birincil merceğin en yakın geçiş zamanı, tam JD (BJD) | `MLLabel.t0` (− 2450000) |
| `u0lens1` | double | etki parametresi, θE biriminde | `MLLabel.u0` |
| `tE_helio` | double | Einstein süresi, gün, barimerkezli çerçeve | `MLLabel.tE` |
| `rho` | double | kaynak yarıçapı / θE | `MLLabel.rho` |
| `Planet_q` | double | gezegen/yıldız kütle oranı (tek mercekte NaN) | `MLLabel.q` |
| `Planet_s` | double | izdüşüm ayrımı, θE biriminde (tek mercekte NaN) | `MLLabel.s` |
| `ObsGroup_0_chi2` | double | iki mercekte χ²(PSPL fit) − χ²(gerçek); tek mercekte χ²(düz) − χ²(gerçek) | gerçek tablosu `obsgroup0_chi2` ve seçim filtresi |
| `is_out_of_season` | bool | t0lens1 sezon boşluğunda mı | gerçek tablosu `is_out_of_season` |
| `Source_Is_Binary` | double | 2S2L'de 0/1/2 (1S1L ve 1S2L'de NaN) | seçim filtresi |
| `final_weight` | double | popülasyon ağırlığı | gerçek tablosu `final_weight` |

Diğer kolonlar (README ile aynı adlar): `SubRun`, `Field`, `EventID`,
`tE_ref`, `alpha`, `piE`, `piEE`, `piEN`, `piEll`, `piErp`, `rE`, `thetaE`,
`ra_deg`, `dec_deg`, `galactic_l`, `galactic_b`, `murel_helio_alpha`,
`murel_helio_delta`, `murel_helio_l`, `murel_helio_b` (son dördü README'de
yok), `fs_*`, `fs2_*`, `Lens_*`, `Source_*`, `Source2_*` (F087/F146/F213 ve
fiziksel parametreler), `Source_q`, `Source_combined_logP`,
`Source_total_mass`, `Planet_mass`, `Planet_period`, `Planet_semimajoraxis`,
`Planet_orbphase`, `Planet_inclination`, `extinction_F087/F146/F213`.

### Kimlik, `lc.meta` ve gerçek tablosu

Sınıfı ele veren hiçbir bilgi `MLLightCurve` üzerinde taşınmaz:

- **`event_id` opaktır.** `event_id_for(name) = "ev-" + sha1(name)[:16]`
  kullanılır, ML ve FP için aynı önek. Ham adlar sınıfı ele verirdi: ML
  kimlik aralıkları simülasyona göre ayrıdır, FP adları değişen türünü içerir.
  `MLLabel.event_id` de aynı opak kimliktir.
- **`lc.meta` yalnızca `LC_META_KEYS` içerir:** ML'de `n_dropped_saturated`
  ve `n_dropped_nonpositive`, FP'de boş. Önbellek yazıcısı fazladan anahtarı
  `ValueError` ile reddeder.
- **Simülasyon gerçeği ve kimlik ayrı bir tabloda tutulur:** önbellek
  footer'ında `astrai.truth`, okumak için `load_truth(cache_path) ->
  dict[event_id, dict]`.
  - ML: `name`, `rgespit_event_id`, `sim_label`, `is_out_of_season`,
    `obsgroup0_chi2`, `final_weight`, `source_is_binary`.
  - FP: `name`, `vartype`.
- Gerçek tablosu yalnızca değerlendirme ve alt küme analizi içindir. Fit ya da
  öznitelik koduna verilmez. `is_out_of_season` gerçek `t0lens1`'den
  hesaplandığı için bu ayrım zorunludur. Gerçek t0 modele ve fite girmez
  (Global Constraint).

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

**Sonuç (controller kararı):** Gerçek veriyle (RGES-PIT) eğitim ve benchmark
**3 sınıflıdır**: `SINGLE_LENS`, `PLANETARY_ANOMALY`, `VARIABLE_OR_ARTIFACT`.
`BINARY_STAR` yalnızca iç şemada (`MLClass`) ve sentetik testlerde
(`tests/microlens/synth_ml.py`) bulunur.

## `load_subset` seçim izin listesi

`select_events` önce etiket kümesini denetler. Metadata'da `LABEL_MAP`'te
olmayan tek bir `sim_label` bile varsa, hiçbir süzme yapılmadan
`ValueError("Bilinmeyen etiket: ...")` fırlatır. Bu, veri sürümünün değiştiği
anlamına gelir (Review Focus 5). Bilinmeyen sınıf sessizce düşürülmez.
FalsePositives tarafında `select_false_positives` bilinmeyen `vartype` için
aynısını yapar.

Ardından yalnızca fizik kuralları uygulanır. Kurallar sırayla uygulanır,
sayılar bir önceki kuraldan sonra ek olarak dışarıda kalanlardır. Sayılar
`select_events(...).attrs["excluded"]` içinde döner ve önbellek footer'ına
`astrai.excluded` olarak yazılır.

| Kural | Ek olarak dışarıda kalan (bu revizyon) | Neden |
| :--- | ---: | :--- |
| İki mercekte `Planet_q` sonlu olmalı (`two_lens_nan_q`) | 0 | q'suz olay sınıflanamaz. Sayılır ve kaydedilir |
| İki mercekte `ObsGroup_0_chi2 > 160` (`two_lens_chi2_le_min`) | 8,195 (1S2L) + 8,995 (2S2L) = 17,190 | README'ye göre 160 altında ışık eğrisinde anomali görünmez. Bunları `PLANETARY_ANOMALY` saymak etiket gürültüsü olur |
| 2S2L'de `Source_Is_Binary == 0` (`binary_source`) | 11,338 (=1) + 9,084 (=2) = 20,422 | ikili kaynakta χ² farkı gezegenden değil kaynaktan gelebilir. Etiket saflığı için dışarıda |

Kalan adaylar: `SINGLE_LENS` 299,466, `PLANETARY_ANOMALY` 27,452 (1S2L) +
13,469 (2S2L) = 40,921, `BINARY_STAR` 0.

Bilerek tutulanlar:

- `is_out_of_season == True` olaylar (1S1L'de 94,949). Zirvesi gözlenmemiş
  olaylar Review Focus 1 için gereklidir.
- 1S1L'de `ObsGroup_0_chi2 < 60` olan 871 olay (466'sında ≤ 0). README'deki
  "χ²_düz − χ²_gerçek > 60" kesimiyle çelişen ama veri setinde bulunan zayıf
  olaylardır.

### Küme örneklemesi (`cluster_select`)

Varsayılan `n_per_class=1500`. Olay başına ayrı row group okumak çok pahalıdır
(~5.6 MB/olay). Bu yüzden seçim row group kümeleriyle yapılır:

1. Her sınıfın adayları footer istatistikleriyle row group'lara yerleştirilir
   (`locate_row_groups`).
2. İki row group'a bölünmüş sınır olayları elenir. Bunlar örneklenmemiş komşu
   row group'u da okutur ve baytı ikiye katlar (1500/sınıf için 457 yerine 213
   row group). Bölünme satır sayısından doğar, fizikten bağımsızdır.
3. Sınıfın row group'ları `np.random.default_rng(seed).permutation` sırasıyla
   dolaşılır. Her row group'taki uygun olayların hepsi alınır. Kotayı aşan son
   row group'tan seed'li alt örnek çekilir.
4. Sınıflar `MLClass` sırasıyla, aynı rng ile işlenir.

Örneklenen row group kimlikleri önbellek footer'ına yazılır
(`astrai.sampled_row_groups`, sınıf başına). Okunan tüm row group'lar
`astrai.fetched_row_groups` altındadır. Ayrıca `seed`, `n_per_class`,
`revision` ve `sampling = "cluster_row_groups"` kaydedilir (`cache_info(path)`).

Komşu kimlikler farklı alanlardan (`Field`) ve alt koşulardan gelir. Küme
örneklemesinin olay başına rastgele seçime göre bir sapma getirip getirmediği
ölçülmedi. Bir row group'taki ~21 olay birlikte gelir.

**Bölme grubu row group değildir.** `bench/select.py` ML olaylarını
`ml-<rgespit_event_id // 50>` anahtarıyla gruplar (50 kimlikli blok). Bir row group
aynı kalandan, aralarında 16 fark olan ~21 kimlik taşıdığı için (yukarıdaki
"Fiziksel düzen") bir 50'lik blok 16 geçişe dağılır; aynı row group'tan olaylar
farklı bölümlere (train/dev/test) düşebilir. Ölçüm: 1500/sınıf önbelleğinde grup
başına ortalama 2,66 olay; 5000/sınıf hedef tablosunda 3,50 (10.000 ML olayı, 2860
grup); train + dev'deki 2269 ML grubunun hiçbiri karışık sınıflı değil. Grup
bootstrap aralığı bu yüzden olay düzeyindeki aralığa yakındır. Row group vekiline
göre ek duyarlılık aralığı: `python -m astrai.microlens.bench.rowgroups` ile
eşleme, `evaluate --rowgroup-map` ile aralık. Bölme dev ayarından sonra
değiştirilmedi.

FalsePositives'te nesneler tek tek, seed'li rastgele seçilir (`n=1500`).
Orada row group başına çoğunlukla tek nesne vardır, kümelemenin kazancı yoktur.

### Önbellek biçimi ve akış

- Dosyalar: `data/microlens/cache/subset_<rev8>_<n>_<seed>.parquet` ve
  `fp_<rev8>_<n>_<seed>.parquet`.
- Kolonlar: `event_id` (string), `t` (float64), `mag` ve `mag_err`
  (**float32**), `band` (string). zstd sıkıştırma.
- Footer'da (`astrai.format = "3"`) JSON olarak şunlar durur: opak olay
  kimlikleri, uzunluklar, `lc.meta` (yalnızca köken bilgisi), etiketler ve
  gerçek tablosu (`astrai.truth`). Eski biçimli dosya bulunursa yeniden kurulur.
- Biçim 2'den 3'e (2026-12-13) mevcut iki önbellek yerelde, indirme yapılmadan
  dönüştürüldü:
  - Satırlar aynen kopyalandı, yalnızca `event_id` kolonu opak kimliğe çevrildi.
  - Gerçek bilgisi `lc.meta`'dan gerçek tablosuna taşındı.
  - `astrai.migrated_from_format = "2"` eklendi.
- float32 kadir hassasiyeti ~1e-6 mag'dır, fotometrik hatanın çok altındadır.
  Zaman float64 kalır.
- Önbellek kurulurken row group'lar 16'lık partilerle okunur. Tamamlanan olaylar
  hemen `ParquetWriter`'a eklenir. İki partiye bölünen olay, son parçası gelene
  kadar bekletilir.
- `iter_subset(...)`, `iter_false_positives(...)` ve `iter_cached(path)`
  olayları tek tek `(MLLightCurve, MLLabel)` olarak verir. Bellekte en çok bir
  Parquet row group'u tutulur. Sonraki task'lar tüm eğrileri belleğe almamak
  için bunları kullanmalıdır. `load_subset` ve `load_false_positives` küçük n
  ve testler için listeleri döndürmeye devam eder.

### `t0lens1` / `croin` uyarısı

README'ye göre iki mercekli simülasyonlarda gulls koordinat dönüşümü (`croin`,
kostik merkezli koordinatlar) yüzünden ana yıldızın `t0lens1`/`u0lens1`
değerleri normal aralığın, hatta gözlem sezonunun çok dışına düşebilir.
Gezegensel anomali ise sezon içinde gözlenir. Yani `PLANETARY_ANOMALY`
olaylarında `MLLabel.t0` ışık eğrisindeki zirveyi ya da anomali zamanını
göstermeyebilir. Gerçek t0 ile kesit zamanı seçen değerlendirme kodu bunu
hesaba katmalıdır, örneğin kesiti gözlenen en parlak noktaya göre seçmek ya da
t0'ı gözlem aralığı dışında kalan olayları ayrıca raporlamak gibi.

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
| `name` | string | nesne adı, meta ile anahtar | gerçek tablosu `name`, `event_id = event_id_for(name)` |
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

**Varsayılan alt küme (Step 5, küme örneklemesi, float32 önbellek):**

| Çağrı | Olay | Row group | Okunan gözlem baytı | Getirme süresi | Önbellek dosyası | Tepe RAM |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `load_subset(1500, seed=0)` | 3,000 (1,500 SINGLE + 1,500 PLANETARY) | 213 (74 + 139 örneklenen) | 1,209.3 MB | 603 s | 999 MB | 2.32 GB |
| `load_false_positives(1500, seed=0)` | 1,500 | 1,343 | 2,693.9 MB | 633 s | 703 MB | 1.53 GB |

- Footer'lar ayrıca 15.0 MB (ML) ve 4.3 MB (FP) tuttu. Bir kerelik metadata +
  epoch indirmesi 153.3 MB.
- Etkin hız ~2–4 MB/s.
- `du -sh data/microlens` = **1.9 GB**.
- `iter_subset` + `iter_false_positives` ile 4,500 olayı baştan sona dolaşmak
  ağsız çalışıyor. Tepe RAM 438 MB, ML tarafı 22 s.
- ML alt kümesinin 910/3000'i sezon dışı. Nokta sayısı 47,332–49,488.
- FP alt kümesinin `vartype` dağılımı: cv_dn 220, fl 215, dsct 208, ecl 207,
  lpv 206, rrlyrae 199, ell 192, hb 26, t2cep 22, cep 5. Nokta sayısı
  5,112–54,108.
- FP'de `fl` row group'ları ~19 nesne taşır. Tek bir `fl` nesnesi için bütün
  row group okunduğundan FP okuması nesne başına ~1.8 MB'tır.

**İlk keşif (n=5, nesne başına rastgele seçim, float64 önbellek):** ML 10 olay
için 11 row group, 62.0 MB, 21 s. Olay başına ~5.6 MB okuma ve ~436 KB önbellek.
FP 5 nesne, 6.2 MB.

**Örnekte gözlenenler:**
- Kadir aralığı: ML medyanları 20.1–24.2, FP medyanları 16.5–18.6.
- Zaman aralığı: ML 11447.8–13164.5 (1717 gün), FP 11631.5–12613.5 (982 gün).
- Atılan noktalar: 10 ML olayın 6'sında `flux_uJy ≤ 0` olan 303–766 nokta
  (%0.6–1.5). Doymuş nokta 0.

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
   olaylık alt küme disk, bellek ve süre sınırlarını aşardı (Task C3 raporu).
   Varsayılan bu yüzden 1500/sınıf'tır. Sonraki task'lar `iter_*` kullanmalıdır.
5. Küme örneklemesinde bir row group'taki olaylar birlikte gelir. Bölme grubu
   (50 kimlikli blok) row group'u izlemediği için aynı row group'tan olaylar
   train, dev ve test'e dağılabilir. Bunun bir sızıntı yaratıp yaratmadığı
   ölçülmedi; test bakışında row group vekiline göre ek bir aralık raporlanır
   (`evaluate --rowgroup-map`).
