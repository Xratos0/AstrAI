# AstrAI web arayüzü, 2. aşama: canlı mod — tasarım

Tarih: 2026-12-06. Durum: yaklaşım (C) kullanıcıyla seçildi; bu belge onay bekliyor.
Repo: `C:\Users\bugra\Desktop\Tum Projeler\AstrAI`, dal `fix/astrai-dogrulama-duzeltmeleri` (yerel; push yok, ana dala
birleştirme yok — kullanıcı kararı). Önceki aşama: `docs/superpowers/specs/2026-12-05-astrai-web-arayuz-design.md`
(1. aşama: demo modu, tamamlandı).

## Niyet ve neden

1. aşamada arayüz yalnızca önceden kaydedilmiş altı analizi gösteriyor. Kullanıcı, arayüze yeni bir hedef adı yazıp
analizi oradan gerçek hatla başlatabilmek istiyor: ilerleme adım adım görünsün, bitince sonuç demo hedefleriyle aynı
görünümde açılsın. Yeni analiz için bugün tek yol eski Gradio uygulaması (`app.py`), kullanıcı ise ondan uzaklaşmak
istiyor.

Portföy açısından: Gemini çıkarıldığı için (2026-12-06 kullanıcı kararı) canlı analiz hiçbir anahtar gerektirmiyor,
yalnızca NASA MAST'a internet erişimi istiyor. Repoyu indiren herkes canlı analizi kendi bilgisayarında çalıştırabilir.
Ekran kaydı için de "hedef yaz → gerçek adımlar → sonuç" akışı güçlü bir gösterim.

Başarı: kullanıcı arayüzde "Kepler-5" yazar, 1–3 dakika içinde gerçek adımların ilerlediğini görür, sonuç sayfası
açılır; hedef listede "Live" etiketiyle kalır ve sonraki açılışta yeniden analiz gerekmez. Analiz çökse ya da iptal
edilse bile API ve sayfa ayakta kalır ve ne olduğunu sade bir dille söyler.

## Hedefler

1. Arayüzden serbest hedef adıyla canlı analiz başlatma (Kepler ve TESS; hattın bugün kabul ettiği adlar).
2. Gerçek ilerleme: hattın gerçekten geçtiği adımlar, adım adım; sahte yüzde çubuğu yok.
3. Kalıcı sonuçlar: her canlı analiz diskte saklanır, hedef listesinde demo hedeflerinin yanında "Live" etiketiyle
   görünür, aynı hedef "yeniden çalıştır" ile tazelenebilir.
4. İptal: çalışan analiz arayüzden durdurulabilir.
5. Dayanıklılık: analiz ayrı süreçte çalışır; çökmesi API'yi etkilemez; hatalar sade, dil bağımsız kodlarla bildirilir.
6. 1. aşamanın tüm dürüstlük kuralları canlı sonuçlarda da geçerli (paket biçimi aynı).

## Hedef olmayanlar

- Herkese açık barındırma, kullanıcı hesabı, çok kullanıcılı kullanım, iş kuyruğu (aynı anda tek analiz yeterli).
- Toplu tarama (batch survey).
- Dil modeli (Gemini) metni — kullanıcı kararıyla tamamen dışarıda.
- Canlı sonuçları git'e koymak ya da arayüzden silmek (kullanıcı klasörü silebilir; arayüzde silme yok).
- Bilimsel hattı değiştirmek (yalnızca adım bildirimi için küçük, geriye uyumlu ekleme).

## Karşı hedefler

- Sahte ilerleme (zamanlayıcıyla ilerleyen çubuk, uydurma yüzde).
- Analiz sırasında API'nin donması ya da bir analiz hatasının API'yi düşürmesi.
- Canlı sonuçların demo verisini (git'teki `demo/`) değiştirmesi ya da kirletmesi.
- Hata durumunda Python yığın izinin (traceback) ya da yerel dosya yollarının arayüze sızması.
- Kalıcı disk kullanımının sınırsız büyümesi (indirilen ışık eğrisi/piksel verisi kalıcı önbellekte birikmemeli).
- 1. aşamanın karşı hedefleri (emoji, pazarlama dili, "confirmed", süs) aynen geçerli.

## Kısıtlar

- Yerel çalışma; API `127.0.0.1:8765` (8000 bu makinede dolu), Next `3000`. Telefon erişimi aynı Wi-Fi'de üretim
  sunucusuyla (`next start -H 0.0.0.0`); aynı ağdaki biri de analiz başlatabilir — ev ağı için kabul.
- Windows 11, Python 3.14, Node 24. Kalıcı disk < 1 GB kuralı.
- Mevcut Python takımı ve web takımı yeşil kalır; `app.py`, `vetting.decide` ve demo paketleri değişmez.
- Paket biçimi `api/package.py` `build_package` ile aynı; arayüz demo ve canlıyı aynı bileşenlerle gösterir.

## Yaklaşımlar

- **A. API içinde arka plan iş parçacığı + yoklama:** en az parça; ama ağır kod (matplotlib, BLS işlem havuzu, MCMC)
  API sürecinde çalışır, çökme API'yi düşürür, iptal zor. Reddedildi.
- **B. A + anlık akış (SSE):** biraz daha akıcı; Next vekil katmanı akışı tamponlayabiliyor, yeniden bağlanma işi
  çıkıyor; saniyelik yoklamaya göre kazanç küçük. Reddedildi.
- **C. Her analiz ayrı Python süreci + yoklama:** API her analiz için bir çalışan süreç başlatır; çalışan gerçek
  adımları yapısal satırlar olarak yazar; API toplar; sayfa saniyede bir sorar; iptal süreci durdurur.
  **Seçildi (kullanıcı, Claude'un önerisiyle).**

## Kararlaştırılanlar (kullanıcıyla)

- Canlı mod yapılacak; sonuçlar kalıcı (diskte, listede "Live" etiketiyle).
- Yaklaşım C.
- Gemini yok; dal birleştirilmez.

## Claude'un önerdiği tasarım (kullanıcı düzeltebilir)

### Akış (kullanıcının gördüğü)

```
[Target ▾ Kepler-10]   [ Analyze a new target… ]        ← başlıkta/seçicide yeni giriş
        │ hedef adı yaz, Enter
        ▼
 Kepler-5 · Running · 0:47                       [Cancel]
 ✓ Star parameters
 ✓ Download light curve (Kepler, 17 quarters)
 ● Transit search (BLS)                          ← şu an
 ○ False-positive checks
 ○ Difference image
 ○ Transit model fit (MCMC)
 ○ Classifier and status
 ○ Research note (PDF)
        │ bitti
        ▼
 /analysis/live-kepler-5  → demo sayfasıyla aynı görünüm, rozet "Live analysis · 2026-12-06 · code d1a6eef"
```

- Adımlar hattın gerçek aşamalarıdır; çalışan süreç bir adıma girdiğinde/çıktığında bildirir. Hedefte sinyal yoksa
  model/test adımları "atlandı" görünür (sahte "tamam" değil).
- Geçen süre gösterilir; tahmini kalan süre gösterilmez ("usually 1–3 minutes" yalnızca başlangıçta bir not).
- Hata: sade bir cümle + kod (ör. "No Kepler or TESS light curve was found for this name."), "Try again" düğmesi.
- İptal: süreç durdurulur, yarım sonuç yazılmaz, eski canlı sonuç (varsa) korunur.
- Aynı anda tek analiz: ikinci bir başlatma "An analysis is already running: Kepler-5" der ve o işe götürür.
- Var olan canlı hedef: sayfasında "Run again" düğmesi; seçicide aynı ad yazılırsa önce mevcut sonuç açılır.

### Arka uç (Claude'un kararı)

- `api/live_worker.py` (CLI: `python -m api.live_worker --target "<ad>" --slug <slug> --out <dir>`): gerçek hattı
  (`get_stellar_parameters` → `analyze_target` → ML → `vetting_checks`/`decide` → PDF) çalıştırır; stdout'a satır başına
  bir JSON olay yazar: `{"event":"step","code":..., "state":"start|done|skipped"}`, `{"event":"done"}`,
  `{"event":"error","code":...}`. Paketi önce geçici dosyaya, bitince `live/<slug>/package.json`'a atomik olarak taşır.
- Adım bildirimi: `analyze_target`/`analyze_segments`'e isteğe bağlı `progress` geri çağırması (varsayılan None →
  bugünkü davranış). Var olan konsol çıktısı aynen kalır; çalışan süreç konsol gürültüsünü JSON akışından ayırır
  (ör. JSON olayları ayrı bir kanal/öneki ile).
- `api/main.py` uç noktaları:
  - `POST /api/live` `{target}` → `{job_id, slug}`; giriş doğrulanır (izinli karakterler, ≤ 40 karakter); çalışan iş
    varsa 409 `{detail:"busy", job_id}`.
  - `GET /api/live/{job_id}` → `{state: running|done|failed|cancelled, target, slug, started_at, steps:[{code,state}],
    error_code}`.
  - `DELETE /api/live/{job_id}` → iptal.
  - `GET /api/targets` demo + canlı hedefleri birlikte döner, her öğede `source: "demo"|"live"`.
  - `GET /api/targets/{slug}` ve dosya uç noktası canlı hedefleri de sunar.
  - `GET /api/health` → `{ok, live: true}` (canlı mod açık).
- İş durumu bellekte (API yeniden başlarsa çalışan iş kaybolur; tamamlanmış sonuçlar diskte kalır).
- Canlı slug'lar `live-` önekli (`live-kepler-5`): demo slug'larıyla çakışmaz.
- `live/` git dışında (`.gitignore`). İndirmeler iş başına geçici dizine yapılır ve iş bitince silinir (kalıcı
  önbellekte birikmesin); `observations/<hedef>/` grafik çıktıları zaten git dışında.
- Hata kodları (dil bağımsız): `not_found` (arşivde ışık eğrisi yok), `network`, `cancelled`, `timeout`, `internal`. Ayrıntı
  sunucu günlüğüne yazılır, arayüze gitmez.

### Ön yüz (Claude'un kararı)

- Hedef seçicisine "Analyze a new target…" girişi (shadcn Command/cmdk: listede yoksa "Analyze “…” live").
- `/live/[job_id]` ilerleme sayfası (ya da seçicinin altındaki panel — inşa edenin kararı), saniyede bir yoklama,
  bitince `/analysis/live-<slug>`'a geçiş.
- Rozet: "Recorded analysis" yerine canlıda "Live analysis"; başlıktaki "Recorded demo" rozeti canlı mod açıkken
  "Live mode" olur.
- Tüm metinler EN + TR; 1. aşamanın tasarım dili, durum renkleri ve bileşenleri kullanılır.

### Doğrulama (Claude'un önerisi)

- Çalışan süreç: sahte hatla (ağsız) olay akışı, atomik yazma, hata kodları, iptal testleri.
- API: iş yaşam döngüsü (başlat, 409, durum, bitti, hata, iptal) sahte çalışan komutuyla; yol/giriş doğrulama.
- Ön yüz: ilerleme bileşeni, hata/iptal durumları, seçici akışı (Vitest).
- Uçtan uca: bir gerçek hedefle (ör. Kepler-5) tarayıcıda bir canlı çalıştırma; telefondan bakış.
- Mevcut takımlar yeşil.

### İnşa kontrolünden sonra netleştirilenler (Claude'un kararları; kullanıcı düzeltebilir)

- **Aynı hedef / demo hedefi:** girilen ad `normalize_target_name` ile normalleştirilir; slug bu addan türetilir
  (`live-` + küçük harf, boşluk/alt çizgi → tire). Normalleşmiş ad bir demo hedefinin `target` alanıyla ya da var olan
  bir canlı slug'la eşleşirse önce o sayfa açılır (demo öncelikli) ve sayfada açık bir "Run live anyway" / "Run again"
  düğmesi olur. Takma adlar (ör. "Kepler-5" ile "KIC 8191672") aynı yıldız olarak tanınmaz: katalog araması gerektirir,
  bu aşamada kapsam dışı; listede iki ayrı canlı kayıt olabilir.
- **İndirmelerin birikmemesi:** hattın imzası yalnızca isteğe bağlı `progress` ile genişler. Çalışan süreç, lightkurve /
  astroquery önbellek dizinini iş başına geçici bir dizine yönlendirir ve iş bitince (başarı, hata ya da iptal) siler;
  böylece kod yolu demo paketlerini üreten yolla aynı kalır. Yönlendirme bu kurulumda işe yaramazsa (inşa sırasında
  doğrulanır) yedek: `fetch_light_curves`/`load_tpf_cubes`'a geçici `download_dir` geçirmek — bu durumda olay kanalı
  zaten stdout'tan bağımsız olduğu için etkilenmez.
- **Olay kanalı:** stdout değil; çalışan süreç olayları iş başına bir JSON-satır dosyasına (ya da ayrı bir boruya)
  yazar. Gerekçe: indirme kodu indirme sırasında `sys.stdout`'u susturuyor; stdout'taki olaylar kaybolabilir.
- **Paket rozeti:** `build_package`'a isteğe bağlı `mode` parametresi (`"recorded"` varsayılan, canlıda `"live"`);
  demo paketleri değişmez.
- **Zaman aşımı:** bir canlı analiz 20 dakikayı aşarsa süreç durdurulur ve iş `timeout` hata koduyla biter (takılan bir
  MAST indirmesi "aynı anda tek analiz" kuralını sonsuza kadar kilitlemesin).

## İnşa edene bırakılanlar

İlerleme ekranının tam yerleşimi (ayrı sayfa ya da panel), olay kanalının teknik biçimi, adım listesinin kesin
ayrıntı düzeyi (yukarıdaki sekiz adım öneridir), giriş doğrulama ayrıntısı, geçici dizinlerin konumu.
