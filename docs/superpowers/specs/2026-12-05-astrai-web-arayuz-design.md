# AstrAI web arayüzü — tasarım

Tarih: 2026-12-05. Durum: yaklaşım (B) ve açık soruların cevapları kullanıcıyla kararlaştırıldı; uygulama planı yazılıyor.
Repo: `C:\Users\bugra\Desktop\Tum Projeler\AstrAI`, dal `fix/astrai-dogrulama-duzeltmeleri` (yerel; push yok).

## Niyet ve neden

AstrAI'nin bilimsel tarafı (kör ölçüt seti, fark görüntüsü centroid testi, KOI kataloğunda doğrulanmış kurallar,
dev'de 60/60 onaylı gezegen tespiti) olgun; ama mevcut Gradio arayüzü (`app.py`) "yapay zekâya yaptırılmış" (AI slop)
hissi veriyor: emojili, abartılı başlıklar ("Görev Kontrol Merkezi", "Otonom 3-Ajanlı Bilim Kurulu Münazara
Tutanağı", "⚡ PARALEL TARAMAYI BAŞLAT"), hazır tema + "uzay" CSS'i, en değerli çıktının (karar ve gerekçeleri) en
alttaki uzun bir Markdown'a gömülmesi.

Arayüz **portföy** için: kullanıcının yaptığı işin nasıl çalıştığını göstermeli. **Canlı bir bağlantı olmayacak**
(sistemde kullanıcının Gemini anahtarı var; herkese açık bir demo onu tüketebilir). İnsanlar arayüzü şöyle görecek:
README'deki ekran görüntüleri ve kısa bir ekran kaydı (GIF/MP4); bazıları da repoyu indirip yerelde çalıştıracak.
Başarı: bir mühendis ya da astronom ekran görüntüsüne baktığında "gerçek bir ürün, ve yaptığı şeyi dürüstçe
gösteriyor" demeli; repoyu indiren biri hiçbir anahtar olmadan tek komutla çalıştırıp gezebilmeli.

## Hedefler

1. Ürün kalitesinde, sade, güvenilir görünen bir web arayüzü (React/Next.js + shadcn/ui).
2. **Demo modu:** anahtar ve ağ gerektirmeden, önceden üretilmiş gerçek analiz sonuçlarıyla tam gezilebilir.
3. **Canlı mod (isteğe bağlı):** yerelde çalıştıran kişi kendi `.env` dosyasıyla gerçek analiz çalıştırabilir; Gemini
   anahtarı yoksa analiz yine çalışır, yalnızca dil modeli açıklaması atlanır. Anahtar asla tarayıcıya gitmez.
4. Sistemin asıl değeri arayüzün merkezinde: **karar + gerekçeleri + ölçümler (hata paylarıyla) + sahte pozitif
   testlerinin her biri neden geçti/kaldı**, ve kör ölçüt sonuçları.
5. Ekran görüntüsü ve kayıt için iyi görünen, tutarlı bir gösterim akışı.

## Hedef olmayanlar

- Barındırma / dağıtım / herkese açık demo, kullanıcı hesabı, çok kullanıcılı kullanım.
- Bilimsel hattı yeniden yazmak (yalnızca arayüzün ihtiyaç duyduğu veriyi dışa vermek için küçük eklemeler).
- Gradio uygulamasını silmek: geliştirici aracı olarak kalır (bu projede ona dokunulmaz).
- Mobilde kusursuzluk: duyarlı (responsive) olmalı, ama birincil hedef masaüstü ekran görüntüsü.

## Karşı hedefler (teknik olarak çalışsa bile başarısızlık sayılır)

- AI slop: arayüz metninde emoji, abartılı/pazarlama dili ("otonom", "görev kontrol", "ultra", "devrimsel"),
  neon/parlayan gradyanlar, cam efekti, "uzay" süsü, anlamsız 3D yörünge gösterisi, gereksiz animasyon.
- Uydurma ya da süslenmiş sayı; ölçülmeyen değer yerine tahmin ("ölçülmedi" gösterilir).
- Sistemin "onaylanmış gezegen" dediği izlenimi; ML olasılığının ya da Gemini metninin karar veriyormuş gibi sunulması.
- Ziyaretçinin anahtar girmeden hiçbir şey görememesi.
- Gemini anahtarının istemci tarafına sızması.

## Kısıtlar

- Yerel çalışma, push yok; sırlar yalnızca `.env`'de (git dışı).
- Windows 11 geliştirme ortamı; Node 24, Python 3.14; `PYTHONIOENCODING=utf-8`.
- Mevcut Python modülleri değişmeden çalışmaya devam etmeli; mevcut çevrimdışı test takımı (220 test) yeşil kalmalı.
- Demo verisi repoya girer: boyut bütçesi küçük tutulmalı (hedef < ~15 MB; ışık eğrileri kutulanmış/örneklenmiş).
- Kalıcı disk kullanımı kuralı (< 1 GB) geçerli.
- Kullanıcının tercih ettiği UI kütüphaneleri: shadcn/ui, Base UI/Radix, Sonner, Vaul, cmdk, NumberFlow vb.
  (`bugra-ui-stack` becerisi); yeni projede buna uyulur.

## Yaklaşımlar

- **A. Gradio'yu baştan tasarlamak** — en hızlı (saatler); ama ne yapılırsa yapılsın "Gradio uygulaması" görünür.
  Ürün hissi hedefiyle çelişir. Reddedildi.
- **B. Ayrı web uygulaması: Next.js + shadcn/ui ön yüz, mevcut Python'u saran küçük FastAPI servisi, demo modu**
  — ürün hissini, özgün etkileşimleri ve demo modunu doğal olarak sağlar; bedeli birkaç oturumluk bir proje.
  **Seçildi (kullanıcı ve Claude birlikte).**
- **C. Önceden hesaplanmış sonuçlarla statik vitrin sitesi** — en ucuz ve görsel olarak iyi olabilir; ama sistemin
  kendisi değil, sunumu. "Çalışan ürün gösterme" amacına ters. Reddedildi.

## Kararlaştırılanlar (kullanıcıyla)

- Yaklaşım B.
- Canlı, herkese açık bağlantı yok; portföy sunumu ekran görüntüsü/kayıt + yerelde çalıştırma.
- Gemini anahtarı tüketilemesin: demo modu anahtarsız; canlı mod yalnızca yerelde kendi anahtarıyla.

## Claude'un önerdiği tasarım (kullanıcı düzeltebilir; işaretli olanlar Claude'un kararı)

### Mimari (Claude'un kararı)

```
web/            Next.js (App Router, TypeScript, Tailwind, shadcn/ui)
api/            FastAPI: mevcut modülleri (catalog_engine, transit_analyzer, vetting, ml_validator, astro_agent,
                paper_generator) saran ince katman
demo/           önceden üretilmiş analiz paketleri (JSON + küçük görseller), repoda
scripts/build_demo.py   demo paketlerini güncel kodla üretir (geliştiricinin kendi anahtarıyla, bir kez)
```

- Ön yüz yalnızca API ile konuşur. Demo modu: API demo paketlerini sunar. Canlı mod: API analizi arka planda çalıştırır
  (1–3 dk), ilerlemeyi adım adım bildirir (SSE ya da yoklama — inşa edenin kararı), bitince aynı paket biçimini döner.
  Demo ve canlı aynı veri biçimini kullanır; ön yüz farkı bilmez (yalnızca rozet gösterir).
- Tek komutla başlatma (ör. `npm run dev` ikisini birlikte ya da kısa bir başlatma betiği) ve README'de 3 adımlık
  "yerelde çalıştır" bölümü.

### Analiz paketi biçimi (Claude'un kararı; ayrıntı inşa edene)

Her hedef için tek JSON: hedef ve görev (Kepler/TESS), yıldız parametreleri + kaynağı (TIC / NASA / Güneş varsayımı),
`vetting.decide` sonucu (statü + gerekçeler), uydurulan parametreler ve hata payları (P, T0, derinlik, Rp/R*, Rp,
b, eğim, a/R*, T14, SNR), her sahte pozitif testi (ad, sonuç, ölçülen değer, eşik, kısa "neden önemli"), ek sinyaller,
ML olasılığı + SHAP katkıları, ışık eğrisi verisi (kutulanmış tam zaman serisi + geçiş işaretleri, faz katlanmış
veri + model eğrisi), fark görüntüsü ofseti, isteğe bağlı Gemini açıklaması, PDF/LaTeX dosya yolları.
Şu an `analyze_segments` grafikleri PNG olarak üretiyor; arayüzün kendi etkileşimli grafikleri için dizileri de
dışa vermesi gerekecek (küçük, geriye uyumlu ekleme). Eski `observations/*/cached_session.json` dosyaları güncel
koddan önce üretildi; demo paketleri yeniden üretilir.

### Sayfalar (Claude'un önerisi)

1. **Hedef analizi** (ana sayfa)
   - Üstte hedef seçici: demo hedefleri listesi (+ canlı modda serbest arama).
   - **Karar başlığı:** statü rozeti, tek cümlelik gerekçe, temel sayılar hata paylarıyla. Önce "sonuç", sonra kanıt.
   - **Işık eğrisi:** tam zaman serisi (geçişler işaretli, yakınlaştırılabilir) ve faz katlanmış görünüm (veri + model).
   - **Sahte pozitif testleri:** her test bir satır/kart: geçti/kaldı/ölçülemedi, ölçülen değer, eşik, bir cümle
     açıklama (tek-çift, ikincil tutulma, fark görüntüsü centroid, Kepler yörünge yılı, a/R*, yarıçap).
   - **Uydurulan parametreler** tablosu (değer ± hata, "ölçülmedi" dürüstçe).
   - **Yıldız** kartı (kaynak + Güneş varsayımı uyarısı).
   - **ML** paneli: olasılık + SHAP çubukları, açıkça "danışma amaçlı, kararı vermez".
   - **Dil modeli açıklaması** katlanmış bölüm, "kararı değiştiremez" notuyla; yoksa gizli.
   - İndirmeler: PDF inceleme notu, LaTeX.
2. **Ölçüt sonuçları** — kör testin özeti: KPI'lar %95 güven aralıklarıyla, turdan tura grafik, periyot doğruluğu
   grafiği, 200 hedeflik filtrelenebilir tablo, "test yarısı iki kez kullanıldı" ve "tur 4–5 yalnız dev'de" uyarıları,
   teknik yazıya bağlantı. Veri: `benchmark/rapor/data/*.jsonl` (+ hesaplanan özetler).
3. **Nasıl çalışır** — hattın adımları sade bir şemayla (indir → temizle → BLS → vetting → MCMC → karar), her adımın
   bir cümlesi; teknik yazıya bağlantı.
4. **Toplu tarama** — yalnızca canlı modda; demo modunda gizli ya da önceden üretilmiş küçük bir örnek (inşa edenin kararı).

### Demo hedefleri (Claude'un önerisi; inşa eden ayarlayabilir)

Çeşitliliği gösteren 5–7 hedef: Kepler-10 (küçük kayalık gezegen, BİLİNEN GEZEGEN), Kepler-7 ya da Kepler-8 (sıcak
Jüpiter), **Kepler-22 b** (uzun periyot; düzeltilmiş hikâyesi), KIC 10848459 / KOI-754 (örten çift → SAHTE POZİTİF),
fark görüntüsüyle yakalanan bir komşu-kaynak sahte pozitifi (ör. K08030.01), bir "ADAY" örneği. Demo paketleri kör
değil normal modda üretilir (uygulamanın gerçek davranışı); her pakette üretildiği kod sürümü ve tarih yazar.

### Görsel dil (Claude'un önerisi)

Sade, editoryal, veri öncelikli: nötr tonlar, tek vurgu rengi, durum renkleri yalnızca anlam için (geçti/kaldı/şüphe),
iyi tipografi ve sayısal hizalama; açık ve koyu tema. Emojisiz, sakin ve kesin bir dil. Esin: bilimsel araç ve
gözlemevi arayüzleri, Linear/Vercel tarzı ürün sadeliği. Somut görsel kararlar `frontend-design` ve `antislop`
becerileriyle inşa sırasında verilir ve ekran görüntüsüyle doğrulanır.

### Doğrulama (Claude'un önerisi)

- API: demo paketleri ve uç noktalar için pytest (ağsız).
- Ön yüz: tip denetimi + derleme; temel akış için tarayıcıda duman testi ve ekran görüntüsü kontrolü.
- Mevcut 220 çevrimdışı test yeşil kalır.
- Son adım: README'ye ekran görüntüleri + "yerelde çalıştır" bölümü; ekran kaydını kullanıcı alır.

### İnşa kontrolünden sonra netleştirilenler (Claude'un kararları; kullanıcı düzeltebilir)

- **Yapısal karar verisi:** `vetting.decide` bugün yalnızca Türkçe serbest metin gerekçeler döndürüyor. Mevcut
  fonksiyon ve testleri değişmeden kalır; yanına her sahte pozitif testi için yapısal kayıt döndüren paralel bir
  fonksiyon eklenir (test kodu, sonuç: geçti/kaldı/ölçülemedi, ölçülen değer, eşik, birim). Paket dilden bağımsız
  kodlar + sayılar taşır; tüm metinler (testlerin "neden önemli" cümleleri dahil) arayüze aittir, böylece dil
  seçeneği çekirdek panelde de çalışır. "Neden önemli" cümlelerini inşa eden yazar; bilimsel iddia içerdikleri için
  **kullanıcı gözden geçirir**.
- **Ölçüt sayılarının kaynağı:** sayfa sayıları `benchmark/rapor/data/*.jsonl`'den `benchmark.metrics` ile yeniden
  hesaplar (rapor ile aynı kod, tutarlı). Başlık KPI'ları = **test, ikinci bakış** (`test_v2.jsonl`, raporun ana
  sonucu) %95 güven aralıklarıyla ve "test yarısı iki kez kullanıldı" notuyla; yanında test ilk bakış. Dev turları
  (r0, r2, r3, r4, r5) yalnızca turdan tura grafikte; r4–r5 "yalnız dev, örneklem içi" diye etiketli. Dev'deki
  %100 tespit asla başlık sayısı olmaz.
- **Demo paketi boyutu:** tam zaman serisi genel görünüm için kutulanır (hedef birkaç bin nokta); geçiş çevresi ve
  faz katlanmış veri tam çözünürlükte. JSON (sıkıştırılmış olabilir) tercih edilir; boyut bütçesi aşılırsa ikili
  dizi (float32) kabul. `.gitignore`'a `demo/` altındaki PDF/LaTeX için istisna eklenir.
- **Demo modunda ilerleme:** sahte "canlı" ilerleme oynatılmaz (dürüstlük); demo sonuçları hemen gösterir ve
  açıkça "kayıtlı analiz — tarih, kod sürümü" diye etiketlenir. İlerleme göstergesi yalnızca gerçek canlı analizde.
- **Aşamalar:** 1. aşama = demo modu + Hedef analizi + Ölçüt sonuçları + Nasıl çalışır (API bu aşamada demo
  paketlerini ve ölçüt verisini sunan ince bir katman). 2. aşama = canlı mod (arka plan işleri, ilerleme,
  `analyze_segments` dizi dışa aktarımı canlı yolda, anahtarsız yedek yol). Portföy için 1. aşama tek başına yeterli
  olmalı.

## Açık soruların cevapları (kullanıcı, 2026-12-05, yeni oturum)

1. **Demo paketleri:** Claude `scripts/build_demo.py`'yi hazırlayıp çalıştırır; kullanıcının `.env`'deki Gemini
   anahtarı kullanılır (hedef başına bir çağrı). Demo paketleri dil modeli açıklamasını içerir.
2. **Arayüz dili:** İngilizce varsayılan + Türkçe seçeneği.
3. **Toplu tarama:** 1. aşamada yok; canlı modla birlikte 2. aşamada düşünülür.
4. **Demo hedefleri:** önerilen liste onaylandı (Kepler-10, Kepler-7, Kepler-22 b, KOI-754, K08030.01, bir ADAY).
   Analizde beklenmedik sonuç veren olursa benzeriyle değiştirilir ve kullanıcıya söylenir.
   **Plan sırasında yapılan değişiklik:** K08030.01 (KIC 10730250) güncel kodda (dev tur 5) fark görüntüsüyle
   yakalanmıyor (ofset 0.50″, z = 0.64) ve ADAY çıkıyor. Bu yüzden komşu kaynak örneği olarak **KOI-1811.01
   (KIC 3966262)** alınır (dev tur 5: fark görüntüsü ofseti 4.3″, z = 35, SAHTE POZİTİF ŞÜPHESİ). K08030.01 ise
   listede **ADAY örneği** olarak kalır (katalogda sahte pozitif, sistem ADAY diyor: sınırı dürüstçe gösterir).
   Normal modda onaylı gezegenler BİLİNEN GEZEGEN olacağı için ADAY örneği onaylı bir gezegen olamaz.

## İnşa edene bırakılanlar

Bileşen ayrıntıları, grafik kütüphanesi (yaklaşık 70 bin noktalık ışık eğrileri için canvas tabanlı ve akıcı olmalı),
ilerleme bildirimi yöntemi, klasör ayrıntıları, başlatma betiği, demo paketi boyut optimizasyonu, Gradio'nun ne kadar
el değmeden kalacağı (değişmez varsayılır).
