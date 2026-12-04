# AstrAI Ölçüt Seti, ML Yeniden Eğitimi ve Genel Ölçüm Doğruluğu — Tasarım

Tarih: 2026-12-04 · Durum: taslak (onay bekliyor)

## 1. Amaç ve neden

AstrAI bir **portföy projesi**. Portföyde en güçlü kanıt, sistemin ne kadar doğru çalıştığını
sayılarla göstermek: "AstrAI, kör bir testte bilinen gezegenlerin %X'inin periyodunu %0.1 içinde
buluyor ve sahte pozitiflerin %Y'sini yakalıyor."

Şu ana kadarki düzeltmeler 6 elle seçilmiş hedefe bakılarak yapıldı. Bu yaklaşımla bir hedefi
düzeltirken başka birini bozmak ancak tesadüfen fark ediliyor; Kepler-22 vakası tam olarak bu. Kullanıcının
isteği: tek tek yama değil, **bütün gezegenleri düzgün ölçüp tartan bir sistem**. Bunun temeli,
gerçek değerleri bilinen yüzlerce hedef üzerinde sistemi otomatik puanlayan bir **ölçüt seti**dir.
Her iyileştirme bu sette ölçülür, sonuç portföy raporu olarak yayınlanır.

## 2. Kullanıcının verdiği kararlar

- Kullanım amacı: portföy.
- ML yaklaşımı: **C** — modeli yalnızca fiziksel ölçümlerle (SNR olmadan) yeniden eğit + küçük,
  akış modunda çalışan bir ölçüt seti kur.
- Bilgisayarda büyük veri (onlarca GB) kalıcı olarak birikmemeli.
- Yapılacaklar: uydurma varsayılanları kaldır, ML'i yeniden eğit, hızı iyileştir; ölçüm
  doğruluğunu tek hedefler için değil genel olarak iyileştir.

## 3. Yaklaşımlar (ML ve veri)

| Yaklaşım | Ne yapar | Artı | Eksi |
| --- | --- | --- | --- |
| A. Akış modunda yeniden eğitim | Binlerce KOI için AstrAI ölçümü çıkarıp modeli bunlarla eğitir | Model girdileri ile eğitim verisi birebir aynı ölçekte | ~1000 yıldız için ~15 GB+ trafik, 8+ saat; pipeline her değiştiğinde yeniden |
| B. Fiziksel özniteliklerle yeniden eğitim | `koi_model_snr`'ı çıkarır; NASA tablosuyla dakikalar içinde eğitir | İndirme yok, hızlı; tek ölçek uyumsuzluğu kaynağını kaldırır | Derinlik/süre gibi değerlerin AstrAI ölçümüyle NASA'nınki arasındaki farkları yakalanmaz |
| **C. B + ölçüt seti (seçilen)** | B ile modeli düzeltir; ~200 hedefi "indir → ölç → sil" ile tarayıp hem pipeline'ı hem ML'i ölçer | Disk sorunu yok; ölçüm doğruluğunu ve ML'in gerçek performansını aynı anda kanıtlar; portföy raporu çıkar | ~14 GB trafik, birkaç saatlik arka plan işi |

C seçildi çünkü hem disk kısıtına uyuyor hem de "her gezegeni düzgün ölçüyor mu?" sorusunu
doğrudan cevaplıyor. A ileride bu setin üzerine eklenebilir (kapsam dışı).

## 4. Hedefler

### G1. Ölçüt seti (benchmark)
- Kaynak: NASA Exoplanet Archive `cumulative` KOI tablosu.
- Boyut: **200 hedef = 120 CONFIRMED + 80 FALSE POSITIVE** *(öneri; kullanıcı değiştirebilir)*.
- Tabakalama: periyot bantları (<1, 1–10, 10–50, 50–200, >200 gün) ve sahte pozitif türleri
  (`koi_fpflag_ss` örten çift, `koi_fpflag_co` centroid, `koi_fpflag_nt` geçiş benzeri değil)
  her birinden temsil edilecek şekilde; sabit rastgele tohum, seçim dosyası depoya kaydedilir.
- Her yıldızda (KIC) yalnızca bir KOI hedef alınır (en yüksek `koi_model_snr`'lı olan); çoklu gezegenli
  sistemlerde diğer KOI'ler "ek sinyal" doğrulaması için kaydedilir.
- **Geliştirme / test ayrımı:** 200 hedef yıldız bazında %50 geliştirme, %50 test olarak bölünür.
  İyileştirmeler yalnızca geliştirme setine bakılarak yapılır; test seti en sonda raporlama için çalıştırılır.
- ML eğitimi bu 200 yıldızı (KIC bazında) eğitim verisinden **çıkarır** (sızıntı önlemi).

### G2. Akış modu (disk kısıtı)
- Her hedef için ışık eğrileri geçici bir klasöre indirilir, analiz edilir, sonuç kaydedilir,
  ham veri hemen silinir. Tepe disk kullanımı < 300 MB; kalıcı çıktı yalnızca sonuç dosyası (KB'lar).
- Lightkurve'nin kalıcı önbelleği bu modda kullanılmaz (ya da hedef sonrası temizlenir).
- Sonuçlar satır satır (JSONL) yazılır; iş yarıda kesilirse **kaldığı yerden devam eder**.
- **İşlenmiş eğri önbelleği (kullanıcı onayladı):** yalnızca geliştirme yarısındaki ~100 yıldız için
  birleştirilmiş/temizlenmiş zaman, akı, hata ve centroid dizileri sıkıştırılmış olarak saklanır
  (yıldız başına ~1–2 MB, toplam ~150–200 MB, 1 GB sınırının altında). Ham indirilen dosyalar yine silinir.
  Böylece G8 denemeleri yeniden indirme olmadan dakikalar içinde yerelde çalışır. Test yarısı önbelleğe alınmaz.
- Toplam trafik ~14 GB tek geçiş (yıldız başına 60–80 MB, tüm Kepler çeyrekleri) — kullanıcıya önceden söylenir.

### G3. Kör değerlendirme
- Bilinen gezegen eşleşmesi (`BİLİNEN GEZEGEN` statüsü) ölçüt modunda **kapalı**; aksi halde sistem
  cevabı katalogdan okur.
- Yıldız parametreleri `pscomppars`'tan değil **TIC**'ten alınır (`pscomppars` yalnızca onaylı
  gezegenleri içerdiği için orada bulunmak bile cevabı sızdırır).
- Hedefler "KIC <id>" adıyla aranır (Kepler-xx adıyla değil).

### G4. Metrikler (rapor bunları içerir)
- Tespit oranı (sinyal bulunan hedefler / tüm hedefler), sınıfa ve periyot bandına göre.
- Periyot doğruluğu: |ΔP|/P ≤ %0.1 oranı; 2× ve ½ alias oranı; tamamen yanlış oranı.
- Derinlik, Rp/R*, gezegen yarıçapı, T14, b: katalog değerine göre bağıl hata (medyan ve %68 aralık).
- Sahte pozitif yakalama oranı (FP'lerin kaçına SAHTE POZİTİF/ŞÜPHESİ dendi) ve
  gezegenlere yanlışlıkla SAHTE POZİTİF deme oranı; FP türüne göre kırılım.
- ML: ölçüt setinde AstrAI ölçümleriyle ROC-AUC (eski model vs yeni model).
- Statü karmaşıklık matrisi (gerçek sınıf × AstrAI statüsü).
- Hedef başına süre, toplam trafik.

### G5. Portföy raporu
- `benchmark/rapor.md` + PNG grafikler (periyot doğruluğu, yarıçap hata dağılımı, karmaşıklık matrisi,
  ROC eğrisi). README'den bağlantı verilir. Hatalar da açıkça raporlanır.

### G6. ML yeniden eğitimi (yaklaşım B)
- `koi_model_snr` öznitelik listesinden çıkarılır. Kalan öznitelikler fiziksel büyüklüklerdir
  (periyot, süre, derinlik, Rp, Teq, ışınım akısı, yıldız Teff/logg/R*).
- Yıldız bazlı bölme korunur; ölçüt setindeki yıldızlar eğitimden çıkarılır.
- Eski ve yeni modelin NASA test bölmesindeki AUC'si ve ölçüt setindeki AUC'si raporlanır.
  Mevcut `exoplanet_classifier.pkl` ölçüt yıldızlarının çoğunu eğitimde gördüğü için karşılaştırmada
  doğrudan kullanılmaz; "eski" model, eski öznitelik setiyle (SNR dahil) aynı yıldız dışlama ve aynı
  bölmeyle yeniden eğitilerek karşılaştırılır.
- SNR yalnızca kural tabanlı kararda (`vetting.py`) kullanılmaya devam eder.

### G7. Uydurma varsayılanların kaldırılması
- `paper_generator.py`, `astro_agent.py`, `visualizer.py` (3D yörünge), `app.py` (KPI paneli):
  eksik değerde sabit sayı (ör. ML %95, a = 0.05 AU, eğim 88°, SNR 20) yerine "ölçülmedi" gösterilir.
- Yıldız parametresi Güneş varsayımıysa her çıktıda açıkça belirtilir.

### G8. Genel ölçüm doğruluğu
Ölçüt setinin geliştirme yarısındaki hata türlerine göre, tek hedefe değil hata sınıfına yönelik
iyileştirmeler. Bilinen adaylar (geliştirme setinde gerçekten görülürlerse uygulanır):
- **Sistematik düşüşler** (Kepler-22 tipi): yıldıza göre fiziksel T14 üst sınırı; arama öncesi
  tekil olay temizliği; çeyrek kenarlarının kırpılması.
- **Kısa periyotta taban bozulması** (WASP-12 tipi): düzleştirme penceresinin periyoda göre
  ayarlanması ve/veya uydurmada yerel (doğrusal/ikinci derece) taban modeli; daha dar uydurma penceresi.
- **Zayıf kısıtlı b/eğim**: hata paylarının raporlanması; gerekiyorsa MCMC yakınsama kontrolü.
- **Ek sinyaller (TCE)**: tek-çift, ikincil tutulma ve SES/MES testlerinin ek sinyallere de uygulanması.

Her iyileştirme: önce o hata türünü yakalayan sentetik test (test-önce), sonra geliştirme setinde
önce/sonra karşılaştırması. Bir değişiklik geliştirme setinde bir metriği iyileştirip başka birini
kötüleştiriyorsa raporlanır, gizlenmez.

**Durma kuralı (kullanıcı onayladı):** geliştirme setinde aşağıdaki hedeflerin hepsi tuttuğunda
ya da en fazla **5 iyileştirme turundan** sonra (hangisi önce gelirse) G8 biter; ardından test seti
bir kez çalıştırılır ve rapor onunla yazılır.
- Sinyal bulunan onaylı gezegenlerin ≥ %90'ında periyot %0.1 içinde.
- Sahte pozitiflerin ≥ %70'i `SAHTE POZİTİF` veya `SAHTE POZİTİF ŞÜPHESİ` olarak yakalanıyor.
- Onaylı gezegenlere yanlışlıkla `SAHTE POZİTİF` deme oranı ≤ %10.

### G9. Hız
- Ölçüt modu (hızlı mod): TPF indirilmez, Gemini/PDF/grafik üretilmez, MCMC kısaltılır.
  Hedef: indirme hariç yıldız başına ≤ 60 sn.
- Normal mod: ek sinyal araması ve tekil olay turlarının maliyeti ölçülüp gereksiz tekrarlar
  kaldırılır; segment indirmeleri paralelleştirilebilir. Hedef: bugünkü 2–5 dk'nın belirgin altı.

## 5. Kapsam dışı (non-goals)
- TESS ölçüt seti (şimdilik yalnızca Kepler; WASP-12 tipi vakalar `pytest -m live` ile izlenir).
- Tüm KOI kataloğunu taramak; yaklaşım A (ML'i AstrAI ölçümleriyle eğitmek).
- Arayüz yeniden tasarımı; Gemini rapor içeriğinde değişiklik (yalnızca uydurma varsayılanlar).
- GitHub'a gönderme / PR (kullanıcı şimdilik yerelde tutmak istiyor).

## 6. Başarısızlık sayılacak durumlar (anti-goals)
- Test setine bakılarak eşik veya parametre ayarlamak.
- Bilgisayarda 1 GB'tan fazla kalıcı veri bırakmak.
- Sonuçları olduğundan iyi gösteren bir rapor (seçici hedef, gizlenen hata).
- Kör değerlendirmeyi delen sızıntı (katalog eşleşmesi, `pscomppars` yıldız verisi, eğitimdeki ölçüt yıldızları).

## 7. Kısıtlar
- Windows 11, Python 3.14; mevcut bağımlılıklar (lightkurve, astropy, emcee, xgboost…). Yeni ağır bağımlılık eklenmez.
- İnternet: ~14 GB toplam; MAST/NASA erişimi gerekir.
- Süre: ölçüt setinin tamamı arka planda birkaç saat; geliştirme yarısı ~1.5–2 saat.
- Var olan 62 çevrimdışı test ve canlı testler yeşil kalmalı (Kepler-22 xfail'i G8 ile kalkabilir).

## 8. Kurucuya bırakılanlar
- Tam eşik değerleri ve MCMC hızlı mod ayarları (geliştirme setinde ölçülerek).
- Dosya düzeni (`benchmark/` altında seçim, çalıştırıcı, sonuçlar, rapor), grafik tasarımı.
- Paralel indirme ve önbellek temizliğinin uygulama ayrıntıları.

## 9. Varsayılan olarak benim verdiğim kararlar (kullanıcı düzeltebilir)
- 200 hedef, 120 onaylı / 80 sahte pozitif, %50 / %50 geliştirme / test bölmesi.
- Yalnızca Kepler; yıldız başına tek hedef KOI.
- Yıldız verisi ölçüt modunda TIC'ten.
- Rapor biçimi: Markdown + PNG, README'den bağlantı.
- Hem onaylı hem sahte pozitif KOI'si olan yıldızlar: yıldızın sınıfı hedef KOI'ye göre belirlenir;
  diğer KOI'ler ek sinyal doğrulamasında kullanılır.
- Yarıçap hatası katalogdaki `koi_prad`'a göre ölçülür (yıldız yarıçapı farkı ayrıca raporlanır).
- Bir sahte pozitif için `SİNYAL YOK` sonucu "yakalandı" sayılmaz; ayrı bir satırda raporlanır.
- Çoklu KOI'li sistemlerde hedef KOI dışındaki KOI'lerin ek sinyal olarak bulunma oranı ayrı metrik.

## 10. Kurucu kontrolünden çıkan ve kapatılan sorular
- Önbellek ↔ 1 GB sınırı çelişkisi → geliştirme yarısı için ~200 MB işlenmiş eğri önbelleği (G2).
- G8'in bitiş koşulu → hedefler ya da 5 tur (G8).
