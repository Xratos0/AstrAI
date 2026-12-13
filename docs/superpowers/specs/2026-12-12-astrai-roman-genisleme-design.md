# AstrAI Roman Genişlemesi — Tasarım

**Tarih:** 2026-12-12
**Durum:** Onay bekliyor (Buğra)
**Planlar (sırayla):**
1. `docs/superpowers/plans/2026-12-12-astrai-a-temiz-test.md`
2. `docs/superpowers/plans/2026-12-12-astrai-b-cekirdek.md`
3. `docs/superpowers/plans/2026-12-12-astrai-c-mikromercek.md`
4. `docs/superpowers/plans/2026-12-12-astrai-d-yasanabilirlik.md`

A, B'den önce gelir. C ve D yalnızca B'ye bağlıdır, birbirinden bağımsızdır (paralel yürütülebilir).

---

## 1. Amaç

AstrAI'yi (Kepler/TESS transit hattı) iki yeni motorla genişletmek:

1. **Keşif motoru (Roman):** Nancy Grace Roman Galactic Bulge Time Domain Survey (GBTDS) mikromercek ışık eğrilerini hızlı, açıklanabilir ve kalibre biçimde ön elemek. İlk sürüm RGES-PIT simüle verisiyle geliştirilir; gerçek GBTDS ürünleri gelince (muhtemelen 2027 Şubat–Nisan sezonu) aynı arayüzle çalışır.
2. **Yaşanabilirlik motoru (yakın gezegenler):** NASA Exoplanet Archive'daki bilinen gezegenler için belirsizlikleri Monte Carlo ile yayan, olasılıksal T0–T4 öncelik seviyeleri ve uyarı etiketleri üreten modül.

İkisinin ortak zemini mevcut AstrAI'den çıkarılacak **çekirdek** katmandır: yapısal test kayıtları (`Check`), statü çözümleme, kör benchmark araçları (JSONL deposu, bootstrap güven aralığı).

## 2. Hedef olmayanlar (bilinçli olarak yapılmayacaklar)

- **"Roman bulur → JWST yaşanabilirliğe bakar" akışı yok.** Roman mikromercek gezegenleri binlerce parsek uzakta ve tekrarlanmayan olaylar; bulge transit gezegenleri JWST için çok sönük. İki motor yalnızca popülasyon düzeyinde ilişkilidir (ileride, ayrı plan).
- Sistem hiçbir çıktıda **"onaylanmış gezegen"**, **"yaşanabilir"**, **"yaşam"** ya da **"habitable"** demez. Bu kural testlerle sabitlenir.
- Transformer tabanlı kısmi ışık eğrisi modeli, simülasyon tabanlı çıkarım (sbi) ve popülasyon köprüsü (η⊕ önseli) bu turda yok. C planı biterse ayrı plan olarak yazılır.
- Web arayüzüne yeni sayfa eklenmez. C ve D CLI ve dosya çıktısı üretir; arayüz entegrasyonu ayrı plandır.
- Roman görüntü işleme (ASDF piksel verisi, fotometri) yok. Girdi her zaman ışık eğrisidir.

## 3. Mimari

```
AstrAI/
├── astrai/                      # YENİ paket
│   ├── core/
│   │   ├── verdict.py           # Check, CheckResult, Effect, Status, resolve_status
│   │   ├── legacy.py            # Türkçe statü metni → yapısal token (TEK yer)
│   │   └── bench.py             # JSONL deposu, bootstrap, durma kuralı
│   ├── transit/
│   │   ├── vetting.py           # transit_checks(); decide()/vetting_checks() buradan türetilir
│   │   ├── search.py, checks.py, fit.py   # transit_analyzer.py'den taşınan saf hesaplar
│   ├── microlens/               # C planı
│   └── habitability/            # D planı
├── vetting.py                   # İNCE KABUK: astrai.transit.vetting'i yeniden dışa aktarır
├── transit_analyzer.py          # İNCELMİŞ: indirme + analyze_target/analyze_segments kalır
├── benchmark/                   # mevcut; çekirdeği kullanır
└── tests/golden/                # B1'de üretilen davranış anlık görüntüleri
```

**Kural:** Mevcut her içe aktarma yolu (`import vetting`, `import transit_analyzer as ta`, `ta._bls_power` vb.) çalışmaya devam eder. `app.py`, `api/`, `benchmark/`, `survey_engine.py`, `paper_generator.py` değişmeden çalışır.

## 4. Çekirdek tipleri (B planında sabitlenir)

- `CheckResult`: `PASS`, `FAIL`, `UNTESTED`, `NOT_APPLICABLE`. Değerleri bugünkü `vetting_checks` metinleri: `"pass"`, `"fail"`, `"untested"`, `"not_applicable"`.
- `Effect`: `FP`, `SUSPECT`, `CAP`, `INFO`. Değerleri: `"fp"`, `"suspect"`, `"cap"`, `"info"`.
- `Status` (transit): `NO_SIGNAL`, `FALSE_POSITIVE`, `FP_SUSPECT`, `CANDIDATE`, `STRONG_CANDIDATE`, `KNOWN_PLANET`. `.code` bugünkü `STATUS_CODES` değerleri, `.tr` bugünkü Türkçe metinler (birebir).
- `Check(code: str, result: CheckResult, effect: Effect, value, threshold, unit: str | None, reason_tr: str | None)`.
- Statü önceliği (değişmez): bilinen > fp > şüphe > aday üst sınırı > kuvvetli aday.

Mikromercek ve yaşanabilirlik kendi statü enum'larını ve öncelik kurallarını tanımlar; `Check`, `CheckResult`, `Effect` ve `to_dict` ortaktır (`resolve_status` transit'e özgüdür).

## 5. Mikromercek motoru (C planı)

- **Veri:** Hugging Face `RGES-PIT/MachineLearning` (372.655 etiketli GULLS simülasyonu, CC0, Parquet; tablolar: gözlemler, metadata+etiketler, epoch'lar) ve `RGES-PIT/FalsePositives` (değişen yıldız kirleticileri). Tam veri ~18,4 milyar gözlem: **asla tamamı indirilmez**. Varsayılan alt küme 20.000 olay, sınıf başına tabakalı, sabit revizyon hash'i ve seed ile.
- **Dış test:** 2018 WFIRST/Roman mikromercek veri yarışması (microlensing-source.org, cevap anahtarları açık). Elle indirilir, `data/external/2018_challenge/` altına konur.
- **İç şema:** `MLLightCurve` (zaman HJD−2450000 gün, kadir, kadir hatası, filtre) ve `MLLabel`. Adaptör gerçek kolon adlarını bu şemaya çevirir. Gerçek kolon adları C3'te veri incelenerek `docs/microlens-data-schema.md`'ye yazılır; plan kolon adı uydurmaz.
- **Hat:** PSPL fiti (MulensModel) → öznitelikler → XGBoost çok sınıflı + izotonik kalibrasyon → kural tabanlı mikromercek statüsü. Kararı kurallar verir, ML yalnızca girdidir (AstrAI ilkesi).
- **Sınıflar:** `SINGLE_LENS`, `PLANETARY_ANOMALY` (ikili mercek, q < 0,03), `BINARY_STAR` (q ≥ 0,03), `VARIABLE_OR_ARTIFACT`.
- **Statüler:** `OLAY YOK`, `DEĞİŞEN YILDIZ`, `ARTEFAKT ŞÜPHESİ`, `TEK MERCEK`, `KISA OLAY ADAYI` (tek mercek, tE < 2 gün), `ANOMALİ ADAYI`.
- **Kısmi eğri değerlendirmesi:** Her olay, gerçek t0'a göre −5 g, 0 g, +5 g ve tam eğri kesitlerinde ayrıca puanlanır. t0 yalnızca değerlendirmede kesit almak için kullanılır, modele girdi olarak verilmez.
- **Durma kuralı (sonuçlara bakmadan sabit):** dev'de anomali recall ≥ 0,80, tek merceğe yanlış anomali ≤ 0,05, değişen yıldız yakalama ≥ 0,90, ya da en fazla 5 iyileştirme turu. Test yarısı ve 2018 dış testi en sonda birer kez çalışır.

## 6. Yaşanabilirlik motoru (D planı)

- **Girdi:** NASA Exoplanet Archive `pscomppars` (TAP). JWST atmosfer sonuçları elle bakımı yapılan `data/jwst_atmosphere_results.yaml` dosyasından gelir.
- **Monte Carlo:** Gezegen başına 4.000 örnek. Asimetrik hatalar için bölünmüş normal (split-normal) dağılım, pozitif büyüklükler sıfırda kesilir. Değer yoksa olasılık hesaplanmaz (`None`), dolgu değeri **kullanılmaz**. Hata yoksa nokta değer kullanılır ve `no_uncertainty` etiketi eklenir.
- **Yaşanabilir bölge:** Kopparapu vd. 2014 (1 M⊕) katsayıları, 2.600–7.200 K geçerlilik aralığı dışında `hz_extrapolated` etiketi.
- **Kayalık olasılığı:** Kütle ve yarıçap varsa saf kaya üst sınırı R ≤ 1,07·M^(1/3,7) (Zeng vd. 2016, CMF = 0). Yalnızca yarıçap varsa R ≤ 1,6 R⊕.
- **Gözlenebilirlik:** Kempton vd. 2018 TSM ve ESM.
- **Seviyeler:** T0 (yüksek güvenle elenmiş), T1 (yetersiz veri / belirsiz), T2 (iyimser HZ adayı, bileşim belirsiz), T3 (kayalık HZ adayı), T4 (JWST atmosfer kısıtı var). Kesin kurallar D planında.
- **Tasarım testi:** K2-18 b'nin çıktısı T4 olmalı ve "yaşam", "life", "habitable", "yaşanabilir" kelimelerinin hiçbirini içermemeli.

## 7. Ortak ilkeler (tüm planlar)

1. Kararı kural verir; ML ve LLM yalnızca girdi ya da açıklamadır.
2. Eşik ve parametre ayarı yalnızca dev yarısında yapılır. Test yarıları bir kez çalışır, kaç kez bakıldığı raporlanır.
3. Tüm oranlar %95 bootstrap güven aralığıyla raporlanır (2.000 yeniden örnekleme, seed 0).
4. Eksik ölçüm sabit sayıyla doldurulmaz, "ölçülmedi" yazılır.
5. Ham indirilen veri ölçüldükten sonra silinir. Kalıcı disk kotaları her planda belirtilir.
6. Commit'ler yalnızca yerel dallara gider. **Asla push yapılmaz.**

## 8. Elle yapılacaklar (Claude Code'un işi değil)

- Masaüstündeki eski `C:\Users\bugra\Desktop\AstrAI` kopyasını (yalnızca eski `astro_agent.py` içeriyor) sil ya da `AstrAI_eski` olarak yeniden adlandır.
- A planı bittikten sonra `docs/benchmark-writeup.md` + temiz test sonucuyla bir RNAAS notu taslağı hazırla ve bir danışmana göster (Ege Üniversitesi Astronomi ve Uzay Bilimleri).
- 2018 veri yarışması dosyalarını indir (C planı Task C9 öncesi).
