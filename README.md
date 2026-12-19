# 🪐 AstrAI: Kepler/TESS Ötegezegen Geçiş Analizi ve Kör Ölçüt Düzeneği

🇬🇧 English: [README.en.md](README.en.md) · Technical write-up: [docs/benchmark-writeup.md](docs/benchmark-writeup.md)

[![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12%20%7C%203.14-blue.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![ML](https://img.shields.io/badge/ML-XGBoost%2096.5%25%20AUC%20(KOI)-brightgreen.svg)](https://xgboost.readthedocs.io/)
[![Benchmark](https://img.shields.io/badge/K%C3%B6r%20test-%25%2093%20periyot%20%7C%20%2573%20FP%20yakalama-informational.svg)](benchmark/rapor/rapor.md)
[![XAI](https://img.shields.io/badge/XAI-SHAP%20Explainability-blueviolet.svg)](https://shap.readthedocs.io/)
[![Data](https://img.shields.io/badge/Data-NASA%20MAST%20%26%20Exoplanet%20Archive-red.svg)](https://mast.stsci.edu/)

**AstrAI**, NASA Kepler ve TESS ışık eğrilerinde Box Least Squares (BLS) ile periyodik geçiş arar, sahte pozitif testlerini (tek-çift, ikincil tutulma, fark görüntüsü centroid'i, fiziksel kurallar) uygular, geçişi MCMC ile uydurur ve nihai statüyü sabit eşiklerle `vetting.py`'de belirler. KOI kataloğuyla eğitilmiş **XGBoost + SHAP** puanı (ayrılmış KOI test kümesinde %96.5 ROC-AUC; kör ölçütte 0.85, önceki modelle dev/test'te ölçüldü) yalnızca statüyü sınırlayan bir girdidir. Gradio uygulamasındaki isteğe bağlı Gemini paneli bu kararı açıklar, değiştirmez.

---

## 🏗️ Sistem Mimarisi

```mermaid
flowchart TD
    A[Kullanıcı Hedefi: örn. Kepler-7] --> B[Catalog Engine: NASA Exoplanet Archive & TIC]
    B --> C[Transit Analyzer: Lightkurve & BLS Periodogram]
    C --> D1[Fark Görüntüsü Centroid Testi]
    C --> D2[NASA Standardı: Tek-Çift Transit Derinlik Testi Odd-Even]
    C --> E[Bayesian MCMC: emcee & Corner Posterior Analizi]
    E --> F[JWST Fizibilite & Atmosferik Ölçek Yüksekliği H]
    C & B --> G[ML Validator: XGBoost Sınıflandırıcı & SHAP XAI]
    C & E & G --> H[Astro Agent: isteğe bağlı Gemini açıklama paneli]
    C & E --> V[Visualizer: Plotly İnteraktif Işık Eğrisi & 3D Yörünge Simülatörü]
    H & G & E --> I[Paper Generator: AAS LaTeX & ReportLab PDF Makalesi]
    I & V --> J[Gradio uygulaması & indirilebilir raporlar]
```

---

## 🚀 Temel Yetenekler & Özellikler

1. **🔬 Otonom NASA Fotometrisi & Çoklu Çeyrek Birleştirme:**
   * NASA MAST arşivinden Kepler ve TESS teleskop verilerini otomatik sorgular, birden fazla gözlem çeyreğini birleştirir (`stitch`), aykırı değerleri filtreler ve BLS ile periyot taraması yapar.
2. **🛡️ Sahte Pozitif Testleri:**
   * Fark görüntüsü centroid'i (Kepler DV yöntemi), geçiş başına hata tabanlı tek-çift testi, faz 0.5 ikincil tutulma testi ve KOI kataloğunda doğrulanmış fiziksel kurallar (Kepler yörünge yılı bandı, a/R* < 1.5, yarıçap > 25 R⊕). Kör testte ölçülen yakalama oranları aşağıdaki [Ölçüt Sonuçları](#-ölçüt-sonuçları-kör-test) bölümündedir.
3. **📊 Bayesian MCMC & Posterior Dağılımları:**
   * `emcee` kütüphanesi ile Markov Chain Monte Carlo simülasyonu çalıştırır; geçiş derinliği, süresi ve zamanı için posterior güven aralıklarını (%16, %50, %84) ve köşe (Corner) grafiklerini üretir.
4. **🧠 Açıklanabilir Yapay Zeka (SHAP XAI):**
   * Özel eğitilmiş XGBoost modeli (KOI test kümesinde %96.5 ROC-AUC; kör ölçütte 0.85 ve SNR'li eski modelde 0.90, ikisi de önceki modelle ölçüldü) sadece skor üretmez; SHAP analiz grafiği ile modelin karar verirken hangi fiziksel özniteliğe ne kadar ağırlık verdiğini açıklar.
5. **🏛️ İsteğe bağlı Gemini açıklama paneli (yalnız Gradio uygulaması, `GEMINI_API_KEY` gerekir):**
   * **Ajan 1 (Astrofizik Teorisyeni):** Yörünge mekaniği, $T_{eq}$, yaşanabilirlik ve JWST transmisyon spektroskopisi analizi yapar.
   * **Ajan 2 (Şüpheci Denetçi):** Centroid kaymasını, tek-çift derinlik asimetrisini ve enstrümantal artefaktları denetler.
   * **Ajan 3 (Özet):** İki ajanın bulgularını ve XGBoost+SHAP çıktısını özetler. Statüyü değiştirmez; statüyü `vetting.py` belirler.
6. **🪐 İnteraktif 3D Yörünge Simülatörü & Plotly Grafikleri:**
   * HTML5/WebGL ile gerçek fiziksel eğim ($i$) ve yarı büyük eksen ($a$) parametrelerine dayalı 3 boyutlu canlı yörünge simülatörü.
   * Yakınlaşılabilir, kaydırılabilir 2 panelli Plotly ışık eğrisi ve rezidüel grafiği.
7. **📄 AAS & Overleaf Uyumlu Resmi Makale Fabrikası:**
   * Amerikan Astronomi Topluluğu (AAS) formatında doğrudan Overleaf uyumlu `.tex` dosyası ve yayın kalitesinde `.pdf` araştırma notu derler.

---

## 💻 Kurulum ve Çalıştırma

### 1. Yerel Kurulum ve Gradio uygulaması

```bash
# Depoyu klonlayın
git clone https://github.com/Xratos0/AstrAI.git
cd AstrAI

# Sanal ortam oluşturun ve etkinleştirin
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

# Bağımlılıkları yükleyin
pip install -r requirements.txt

# İsteğe bağlı: Gradio uygulamasındaki Gemini paneli için
# cp .env.example .env  ve GEMINI_API_KEY girin; ardından: python test_connection.py
# Web arayüzü, canlı mod ve ölçüt anahtar gerektirmez.

# Gradio uygulamasını başlatın
python app.py
```

### 2. Docker & Docker Compose ile Çalıştırma

```bash
# .env dosyasını oluşturun (Gemini paneli için anahtar isteğe bağlı)
cp .env.example .env

# Docker konteynerini derleyin ve başlatın
docker compose up --build -d

# Tarayıcınızda açın: http://localhost:7860
```

---

## Web arayüzü

Web arayüzü, gerçek analizlerin kaydedilmiş bir demosudur: altı hedefin ışık eğrisi, sahte pozitif testleri, uydurulan parametreleri ve 200 hedefli kör ölçüt sonuçları `demo/` altındaki kayıtlı paketlerden okunur. Çalıştırmak için API anahtarı gerekmez.

![Kepler-22 analizi](docs/images/web-analysis-kepler22.png)

![KOI-1811 analizi: centroid ofseti testinin belirlediği sahte pozitif şüphesi](docs/images/web-analysis-koi1811.png)

![Ölçüt sonuçları sayfası](docs/images/web-benchmark.png)

### Yerelde çalıştırma

```bash
# 1. Python bağımlılıkları (kök dizinde). Demo için yalnızca bu ikisi yeterli;
#    analiz de çalıştırmak için bunun yerine `pip install -r requirements.txt` kullanın.
pip install fastapi uvicorn

# 2. Web bağımlılıkları
cd web && npm install

# 3. Python servisini (8765) ve arayüzü (3000) birlikte başlat
npm run dev
```

`npm run dev`, API'yi `python` komutuyla başlatır. `python` komutunun bulunmayabildiği ya da Python 2'yi gösterebildiği macOS ve Linux'ta önce bir sanal ortamı etkinleştirin (`python3 -m venv .venv && source .venv/bin/activate`) ya da `python` komutunu Python 3'e yönlendirin.

Ardından http://localhost:3000 adresini açın. Yeni bir analiz arayüzden de başlatılabilir: hedef seçiciye bir hedef adı yazıp "canlı analiz" öğesini seçmeniz yeterlidir. API anahtarı gerekmez, ancak NASA MAST arşivine erişmek için internet bağlantısı gerekir. Sonuçlar `live/` altında saklanır (git'e eklenmez); bir çalıştırma bilgisayara ve hedefe göre birkaç dakika sürer. Gradio uygulaması (`python app.py`) de kullanılabilir durumdadır.

---

## ⚙️ Çevre Değişkenleri (.env)

| Değişken | Açıklama |
| :--- | :--- |
| `GEMINI_API_KEY` | Yalnız Gradio uygulamasının Gemini açıklama paneli için. Web arayüzü, canlı mod ve ölçüt gerektirmez. |
| `GEMINI_MODELS` | İsteğe bağlı, virgülle ayrılmış model sırası. Boşsa `astro_agent.DEFAULT_MODELS`. 404 veren modeller oturum boyunca atlanır. |
| `ASTRAI_MAX_SEGMENTS` | İndirilecek en fazla Kepler çeyreği / TESS sektörü (varsayılan: 20). |
| `ASTRAI_AFFILIATION` | PDF/LaTeX raporlarına yazılacak kurum. Boşsa kurum yazılmaz. |
| `GRADIO_SHARE` | `true` verilirse genel bağlantı tüneli açar (varsayılan: `false`). |

---

## 🧭 Karar Mantığı

Nihai statüyü dil modeli değil `vetting.py` belirler; Gemini kurulu yalnızca bu kararı açıklar.

| Statü | Koşul |
| :--- | :--- |
| `SİNYAL YOK` | BLS derinlik SNR < 7.1 veya yetersiz geçiş sayısı (kısa periyot ≥2, >20 gün ≥3) |
| `SAHTE POZİTİF` | Tek-çift derinlik farkı (≥3σ) veya faz 0.5'te ikincil tutulma (≥3σ ve birincilin ≥%10'u) |
| `SAHTE POZİTİF ŞÜPHESİ` | Fark görüntüsü ofseti (> 1.5" ve z > 5), yarıçap > 25 R⊕, Kepler yörünge yılı bandı (330–400 g) veya uydurulan a/R* < 1.5 |
| `ADAY` | Bir test yapılamadı, SNR < 10 ya da ML gezegen olasılığı < %50 |
| `KUVVETLİ ADAY` | Tüm testler temiz, SNR ≥ 10, ML gezegen lehine |
| `BİLİNEN GEZEGEN` | Periyot NASA kataloğundaki bir gezegenle %0.5 içinde eşleşiyor |

Sistem hiçbir sinyali tek başına "onaylanmış gezegen" ilan etmez; onay bağımsız gözlem gerektirir.

## 📊 Ölçüt Sonuçları (kör test)

Sistemin ne kadar doğru ölçtüğünü göstermek için 200 Kepler hedefinden oluşan bir ölçüt seti kuruldu
(`benchmark/`): 120 onaylı gezegen, 80 sahte pozitif (dört FP türü: ss, co, nt, ec). Set ikiye bölündü:
**dev** (100) yalnızca geliştirme ve eşik seçimi için, **test** (100) en sonda (iki bakış, aşağıda).
Analiz kördür: katalog periyodu ya da bilinen gezegen bilgisi kullanılmaz, yıldız parametreleri TIC'ten gelir,
ölçüt yıldızları ML eğitiminden dışlanmıştır. Işık eğrileri indirilip ölçülür ve silinir (kalıcı disk < 100 MB).

| Metrik | Dev tur 0 (başlangıç) | Dev tur 3 (test öncesi son) | Test, ilk bakış (A2 öncesi) | **Test, ikinci bakış (kod 1b5b4d5)** | **Test2 (temiz, tek bakış, kod 299c4b2)** |
|---|---|---|---|---|---|
| Onaylı gezegen tespiti | %88.3 | %88.3 | %93.3 [86–98] | **%93.3** [86–99] | %98.3 [96–100] |
| Periyot doğruluğu (tespit edilen onaylılarda) | %94.3 | %94.3 | %92.9 [85–98] | **%92.9** [86–98] | %95.8 [92–99] |
| Sahte pozitif yakalama | %40.0 | %55.0 | %75.0 [61–87] | **%72.5** [58–86] | %70.0 [59–80] |
| Gezegene yanlış "SAHTE POZİTİF" | %8.3 | %1.7 | %6.7 [2–13] | **%5.0** [0–11] | %3.3 [1–7] |
| Gezegene "SAHTE POZİTİF ŞÜPHESİ" | %0.0 | %0.0 | %1.7 [0–5] | **%1.7** [0–5] | %2.5 [0–6] |
| Derinlik / süre / yarıçap hatası (medyan) | −0.4% / +1.2% / +3.8% | −0.3% / +1.4% / +3.8% | −0.4% / +0.9% / +3.0% | **−0.6% / +0.8% / +1.9%** | −0.3% / +0.9% / +4.3% |

Test2 sütunu: diğer sütunların ölçüt setinde hiç bulunmayan 200 yeni KOI'dir (120 onaylı, 80 sahte pozitif; seed
20261212; `benchmark/targets_test2.csv`), tek bakışta ölçüldü. Kod ve eşikler koşu başladıktan sonra değişmedi.
Ham sonuç `benchmark/rapor/data/test2.jsonl`, sayılar ve güven aralıkları `benchmark/rapor_test2/metrics.txt`, rapor [`benchmark/rapor_test2/rapor.md`](benchmark/rapor_test2/rapor.md).
FP türü dağılımı özgün setten farklıdır (test2: ss 39 / co 28 / nt 29 / ec 17; `targets.csv`: 41 / 39 / 20 / 10), bu yüzden iki sütunun genel FP yakalama oranları aynı koşullarda karşılaştırılamaz.

- **Model notu.** test2 öncesi ML modeli, 400 ölçüt yıldızının (`targets.csv` ve `targets_test2.csv`) tamamı
  dışlanarak yeniden eğitildi (ayrılmış KOI test kümesinde fiziksel AUC 0.965; önceden 0.968). Önceki sütunlar
  önceki modelle üretildi, yeni modelle yeniden puanlanmadı; eski JSONL dosyaları silinmedi.
- **Durma kuralı (test2).** Periyot ≥ %90, FP yakalama ≥ %70, gezegene yanlış FP ≤ %10 kuralı **karşılandı**:
  periyot doğruluğu %95.8, FP yakalama %70.0 (56/80; tam eşikte, %95 aralığı %59–80), gezegene yanlış
  "SAHTE POZİTİF" %3.3 (4/120). Koşu bir NASA MAST kesintisi ve takılan bir indirme nedeniyle aynı komutla üç çağrıda tamamlandı; hatalı satırlar
  yeniden denendi, kod, eşik ve model değişmedi.

Durma kuralı (periyot ≥ %90, FP yakalama ≥ %70, gezegene yanlış FP ≤ %10) **test kümesinde iki bakışta da
karşılandı**; dev'de FP yakalama %55–60'ta kaldı. Köşeli parantezler %95 bootstrap güven aralığıdır: 40 FP'lik bir
kümede FP yakalama %58–86 arasında herhangi bir değer olabilir, dev ile test arasındaki fark büyük ölçüde örneklem
farkıdır.

**Test yarısı iki kez kullanıldı.** İlk bakış eşikler dev'de seçildikten sonra tek koşuydu (kod 313fdca). Ardından
son inceleme ve A2 (tek-çift testinde geçiş başına hata tabanı; yalnızca dev'de geliştirildi) eklendi ve kullanıcı
kararıyla test yarısı güncel kodla bir kez daha çalıştırıldı (kod 1b5b4d5). İkinci bakış bu nedenle tamamen bağımsız
bir ölçüm sayılmamalı; iki sonuç da `benchmark/rapor/data/` altında.

Geliştirme sırasında yapılanlar (ayrıntı: [`benchmark/dev_log.md`](benchmark/dev_log.md)):
- **Fark görüntüsü centroid testi** (Kepler DV yöntemi): ışık eğrisi centroid'i kalabalık alanlarda ayırt edici
  değildi ve hiç tetiklenmiyordu.
- **KOI kataloğunda bağımsız doğrulanmış şüphe kuralları**: Kepler yörünge yılı bandı, a/R* < 1.5, yarıçap > 25 R⊕
  (bölgedeki sinyallerin ≥ %98'i FP; kaybedilen onaylı gezegen ≤ %0.4). a/R* için katalogun `koi_dor` sütunu
  kullanıldı: `koi_dor < 1.5` bölgesinde 455 KOI'nin 454'ü FP, 1'i onaylı (%99.8 FP; kayıp 1/2597 = %0.04);
  `< 2.0`'de 742 FP, 6 onaylı. `koi_dor` NASA'nın uydurmasıdır, bizim yoğunluk önselli MCMC tahmincimiz değildir;
  bu eşiği doğrular, tahmincimizi değil.
- Paralel çalıştırıcı ve indirme düzeltmeleri: bir tur ~3 saatten ~45 dakikaya.
- **Fiziksel geçiş süresi sınırı (Kepler-22 b)**: yıldız parametresi varken, aranan en uzun periyottaki merkezi
  geçişten (×1.5) uzun tekil düşüşler aramadan önce maskelenir. Dev'de (tur 4, yalnız dev'de ölçüldü) onaylı gezegen
  tespiti %88.3 → %95.0; Kepler-22 b, K02482.01, K04015.01 ve K07016.01 artık bulunuyor; Kepler-22 canlı testte
  BİLİNEN GEZEGEN. Test yarısı bu değişiklik için yeniden çalıştırılmadı.
- **Tespit sınırındaki gezegenler (tur 5, yalnız dev)**: tekil olay vetosu 4 → 10 tur; hiçbir şey bulunamazsa kısa
  periyotlar verinin tamamında yeniden aranır (ilk geçiş hız için 400 gün). Dev'de onaylı tespit %95.0 → %100
  (60/60; K02525.01, K04506.01, K05581.01 katalog periyoduyla). Yan etki: önce hiç sinyali bulunamayan 5 sahte
  pozitif artık tespit edilip ADAY sayılıyor (FP'lerde SİNYAL YOK %15 → %2.5; FP yakalama %55 değişmedi).

Bilinen zayıflıklar: dev'de tüm onaylılar bulunuyor ama bu son iki düzeltme test yarısında ölçülmedi ve dev'deki 7
kaçağa bakılarak geliştirildi (aşırı uyum riski); yeni görünür olan FP'ler aday sayılıyor; yüksek SNR'li bazı gezegenlerde
tek-çift/ikincil testi yanlış alarm veriyor; FP'lerin test yarısında %12.5'i hiç tespit edilmiyor (test2'de %3.75); fiziksel ML modelinin ölçüt
AUC'si 0.85 (KOI test kümesindeki 0.97'nin altında — kendi ölçtüğümüz parametrelerle beslendiği için). SNR'li eski
model kör kümelerde fiziksel modelden iyi çıktı (test AUC 0.90 / 0.85; dev 0.863 / 0.836): SNR Kepler hattının kendi
çıktısıdır, bağımsız bir fiziksel öznitelik değildir, bu yüzden üretim modelinde yok. `catalog_engine._apply_tic`
kısmi TIC isabetinde eksik alanlar Güneş değerinde kalıp TIC etiketi taşıyabilir (bilinen, düzeltilmedi).
`--workers N` ile indirme sırasında geçici disk tepe kullanımı yaklaşık N × 60–80 MB'tır.
Bu bölümdeki 0.97, 0.85, 0.90 ve 0.863 / 0.836 değerleri önceki modelle üretildi (ölçüt yıldızları eğitimden dışlanmadan önce); bu değerler yeniden eğitilen modelle yeniden ölçülmedi. Yeniden eğitilen modelin test2'deki AUC'si (n=195, yalnız tespit edilen hedefler): fiziksel 0.878, SNR'li 0.899. Ayrılmış KOI test kümesinde fiziksel AUC 0.965.
Rapor, grafikler ve tek tek adlandırılmış hatalar: [`benchmark/rapor/rapor.md`](benchmark/rapor/rapor.md).
Yeniden üretilebilirlik için ham sonuçlar `benchmark/rapor/data/` altında saklanır: `test_v2.jsonl` (test, ikinci
bakış — raporun ana sonucu), `test.jsonl` (test, ilk bakış), `test2.jsonl` (test2, temiz tek bakış), `dev_r3.jsonl` ve `dev_r2.jsonl` (`benchmark/results/` git dışıdır).

```bash
python -m benchmark.runner --split dev --out benchmark/results/dev.jsonl --workers 4
python -m benchmark.metrics --results benchmark/results/dev.jsonl
python -m benchmark.report  --results benchmark/results/dev.jsonl --out benchmark/rapor
# test2: varsayılan hedef dosyasında test2 satırı yoktur, --targets zorunludur
python -m benchmark.metrics --results benchmark/rapor/data/test2.jsonl --targets benchmark/targets_test2.csv
python -m benchmark.report --results benchmark/rapor/data/test2.jsonl --targets benchmark/targets_test2.csv --out benchmark/rapor_test2
```

## 🤖 Neden XGBoost? (ölçülmüş karşılaştırma)

ML sınıflandırıcısı için XGBoost varsayılmadı, ölçüldü (`python -m benchmark.model_compare`). Aynı 9 fiziksel
öznitelik (SNR yok), KOI kataloğunda 7352 kesin sınıflı sinyal, yıldız-gruplu 5 katlı çapraz doğrulama (aynı yıldızın
sinyalleri hem eğitimde hem testte olamaz). Ek sınav: ölçüt setinin 235 KOI'si eğitimden tamamen dışlanıp ayrı test
edildi (katalog öznitelikleriyle).

| Model | Çapraz doğrulama ROC-AUC | Ortalama kesinlik | Ölçüt KOI'leri AUC (n=235) | Süre |
|---|---|---|---|---|
| **XGBoost (kullanılan)** | **0.965 ± 0.007** | 0.929 | 0.898 | 4 sn |
| HistGradientBoosting (LightGBM tipi) | 0.964 ± 0.006 | 0.927 | 0.900 | 14 sn |
| Sinir ağı (MLP, log öznitelikler) | 0.963 ± 0.006 | 0.925 | 0.925 | 8 sn |
| Random Forest | 0.961 ± 0.007 | 0.924 | 0.886 | 12 sn |
| Lojistik regresyon (log öznitelikler) | 0.783 ± 0.008 | 0.569 | 0.788 | 2 sn |

Bu tablo test2 yeniden eğitiminden önce koşuldu (yalnızca özgün 200 ölçüt yıldızı dışlanmıştı) ve yeniden koşulmadı.

- Ağaç tabanlı modeller ve sinir ağı istatistiksel olarak berabere (farklar katlar arası saçılmanın içinde);
  XGBoost en yüksek ve en hızlı olduğu için korundu. MLP'nin 235 KOI'deki küçük üstünlüğü tek bir küçük kümede ve
  hata payına yakın.
- Lojistik regresyonun çok geride kalması problemin doğrusal olmadığını gösterir.
- Asıl sınır model değil girdi: aynı yıldızlarda katalog öznitelikleriyle AUC ≈ 0.90 iken AstrAI'nin kendi
  ölçümleriyle beslendiğinde 0.85. Daha büyük kazanç model değiştirmekten değil ölçüm kalitesinden (özellikle yıldız
  yarıçapı) ya da ışık eğrisinin kendisine bakan modellerden (AstroNet / ExoMiner türü) beklenir. ML zaten nihai
  kararı vermez; kararı kural tabanlı `vetting.py` verir.

## 🔭 Mikromercek (Roman, deneysel)

Roman benzeri mikromercek ışık eğrilerini altı statüden birine ayıran bir ön eleme aracıdır (OLAY YOK, DEĞİŞEN YILDIZ, ARTEFAKT ŞÜPHESİ, TEK MERCEK, KISA OLAY ADAYI, ANOMALİ ADAYI). ANOMALİ ADAYI, ayrıntılı modelleme için işaretlenen olaydır.

**Yapmadığı:** gezegen onaylamaz. Roman'ın gerçek ışık eğrileri henüz yayımlanmadı; sonuçlar RGES-PIT simülasyonları üzerindedir (`RGES-PIT/MachineLearning`, `RGES-PIT/FalsePositives`). 2018 dış testi ölçülmedi.

Ölçüt (tek bakışlı test bölümü n = 3085, dev n = 2997; %95 grup bootstrap aralığı):

| Ölçüt | Test | Dev (referans) |
|---|---|---|
| anomaly_recall (ObsGroup_0_chi2 > 160, tek kaynaklı gezegensel olaylar) | 0.425 [0.398, 0.453] | 0.461 [0.432, 0.489] |
| single_false_anomaly | 0.024 [0.015, 0.033] | 0.027 [0.017, 0.037] |
| variable_catch | 0.939 [0.925, 0.953] | 0.934 [0.917, 0.949] |
| early_anomaly_rate | 0.073 [0.057, 0.089] | 0.057 [0.046, 0.070] |

Durma kuralı (üç ölçüt birlikte): `anomaly_recall` 0.425 < 0.80 (sağlanmadı); `single_false_anomaly` 0.024 ≤ 0.05 (sağlandı); `variable_catch` 0.939 ≥ 0.90 (sağlandı).

Başlıca sınırlar:

- `anomaly_recall` hedef 0.80'in çok altındadır ve yalnız `ObsGroup_0_chi2 > 160` olan tek kaynaklı gezegensel olaylar üzerinde ölçüldü; ikili yıldız ayrımı ölçülmedi.
- `variable_catch` kısmen veri kaynağını ayırır: yanlış pozitif eğrileri RGES-PIT eğrilerinden parlaklık ve hata çubuğu bakımından sistematik olarak farklıdır.
- `MIN_EVENT_POINTS = 5` hiç ayarlanmadı; test'te 1045 tek mercek olayının 412'si ARTEFAKT ŞÜPHESİ statüsü aldı (dev: 1054'ün 460'ı).
- `early_anomaly_rate` kesitleri gerçek t0'a göre alır ve tam eğri üzerinde eğitilmiş modeli kullanır.

Ayrıntılar: [`docs/microlens-benchmark.md`](docs/microlens-benchmark.md), tur kayıtları: [`benchmark/microlens_dev_log.md`](benchmark/microlens_dev_log.md).

Yeniden üretim (`<önbellek>` geçici bir dizin; BLAS iş parçacığı 1):

```bash
pip install -r requirements-microlens.txt
python -m astrai.microlens.bench.select --n-per-class 5000 --n-fp 5000 --cache-dir <önbellek> --out benchmark/microlens_targets_v2.csv
# ağır geçiş: her bölme için bir koşu (dev, train, test)
python -m astrai.microlens.bench.runner --targets benchmark/microlens_targets_v2.csv --split dev --out benchmark/microlens_results/microlens_v2.jsonl --workers 6 --n-per-class 5000 --n-fp 5000 --cache-dir <önbellek>
# ucuz geçiş + model
python -m astrai.microlens.bench.evaluate --rows benchmark/microlens_results/microlens_v2.jsonl --split dev --model-out models/microlens_xgb.joblib
# tek olay
python -m astrai.microlens.cli --parquet <dosya.parquet> --event <olay_id> [--json]
```


## 🔭 Atmosfer karakterizasyonu önceliği (deneysel)

`astrai/habitability/` modülü, NASA Exoplanet Archive `pscomppars` tablosundaki bilinen gezegenleri JWST atmosfer gözlemi için önceliklendirir. Her gezegene T0–T4 seviyesi ve etiketler verir.

**Yöntem.** Katalog belirsizlikleri bölünmüş normal dağılımlarla 4000 Monte Carlo örneğine yayılır (varsayılan `seed = 0`; aynı girdi ve tohum aynı çıktıyı verir). HZ (yıldız akısı bölgesi) sınırları Kopparapu vd. 2014'ten, kütle-yarıçap bileşim ayrımı Zeng vd. 2016'dan, geçiş ve yayılım tayfı ölçüleri (TSM, ESM) Kempton vd. 2018'den alınır. Eksik girdi için dolgu değeri kullanılmaz; ilgili olasılık `ölçülmedi` kalır.

**Arşivin doldurduğu değerler.** `pscomppars` eksik parametreleri kendisi tamamlar. Bunlar ölçüm sayılmaz ve eksik girdi gibi işlenir:

- Hesaplanmış yarıçap (`pl_rade_reflink` = "Calculated Value") ya da sınır değerli yarıçap (`pl_radelim ≠ 0`) kullanılmaz: `rade_calculated`, `rade_limit`.
- Sınır değerli kütle (`pl_bmasselim = 1` ya da `−1`) ve kütle-yarıçap ilişkisinden gelen kütle (`pl_bmassprov` = "M-R relationship") P(kayalık) ve TSM'de kullanılmaz: `mass_upper_limit`, `mass_lower_limit`, `mass_from_mr`. Kütle yoksa TSM hesaplanmaz (`tsm_no_mass`).
- Geçiş yapmayan gezegenlerde (`tran_flag ≠ 1`) TSM ve ESM hesaplanmaz ve `jwst_observable` verilmez: `non_transiting`.
- Kütle M·sin(i) ise (alt sınır): yarıçap yoksa P(kayalık) kütle eşiğinden hesaplanır ve bir üst tahmindir (`msini_only`); yarıçap varsa Zeng sınırı da alt sınır olur ve P(kayalık) bir alt tahmindir (`mass_msini`); TSM bir üst tahmindir.

**Hata payı olmayan girdiler.** Seviyeyi besleyen bir girdinin hata payı yoksa (ya da tek tarafı yoksa) `no_uncertainty:<sütun>` etiketi eklenir (ör. `no_uncertainty:pl_rade`). Etiket yalnızca o gezegende gerçekten kullanılan girdiler için yazılır: `pl_rade`, `pl_bmasse`, akı yolunun sütunları (`pl_insol`, ya da `pl_orbsmax` ile `st_lum` / `st_rad` ve `st_teff`) ve HZ için `st_teff`. Yalnızca TSM/ESM'e giren girdiler (Teq için `st_rad`, `pl_orbsmax`) etiketlenmez; TSM ve ESM zaten medyan değerlerle hesaplanır. Nokta değerlerden hesaplanan 0,00 ya da 1,00 olasılık bir basamak fonksiyonunun sonucudur, kesinlik anlamına gelmez.

| Seviye | Anlam |
| :--- | :--- |
| `T0` | Elenmiş: yarıçap ya da akı bakımından yüksek güvenle aday dışı |
| `T1` | Yetersiz veri ya da belirsiz |
| `T2` | İyimser HZ adayı, bileşim belirsiz |
| `T3` | Muhafazakâr HZ olasılığı ≥ 0,5 ve kayalık olasılığı ≥ 0,7 |
| `T4` | Kaynağı doğrulanmış bir JWST atmosfer sonucu mevcut |

**Ne yapmaz.** Seviyeler yalnızca gözlem önceliğini gösterir. Yüzey koşulu, atmosferin varlığı ya da biyolojik bir sonuç ifade etmez. Kütlesi yalnızca M·sin(i) olan ve yarıçapı ölçülmemiş gezegenlerde kayalık olasılığı bir üst tahmindir.

**Yeniden üretim.**

```bash
python -m astrai.habitability.run            # önbellekteki katalogla
python -m astrai.habitability.run --refresh  # kataloğu arşivden yeniden çeker
```

Çıktılar `data/habitability/` altına yazılır: `tiers.parquet` ve `tiers_summary.md`. `--out` yalnızca çıktı klasörünü değiştirir; katalog önbelleği `--cache` ile verilir (varsayılan `data/habitability/pscomppars.csv`). Yeni sütunlar eklenmeden önce yazılmış bir önbellek okunmaz; hata mesajı `--refresh` ile yeniden çekmeyi söyler.

**JWST dosyası.** `data/jwst_atmosphere_results.yaml` elle derlenir. İki başlangıç kaydının (TRAPPIST-1 b ve c) atıfı henüz doğrulanmadı (`verified: false`); bu kayıtlar ayrıca listelenir ve seviye belirlemez. `verified: true`, arXiv özet sayfasında kimliğin ve gezegenin kayıtla eşleştiği anlamına gelir; sayısal kısıtlar tam metinle karşılaştırılmadı. `checked`, atıfın kontrol edildiği tarihtir.

---

## 🧪 Testler

```bash
python -m pytest                      # çevrimdışı birim + sentetik veri testleri
python -m pytest -m live              # gerçek NASA/MAST verisiyle (ağ gerekir, yavaş)
```

---

## 📁 Proje Dizin Yapısı

```
AstrAI/
├── app.py                  # Gradio tabanlı kullanıcı paneli ve orkestrasyon
├── astro_agent.py          # İsteğe bağlı Gemini açıklama paneli (yalnız Gradio)
├── catalog_engine.py       # NASA Exoplanet Archive ve TIC (MAST) yıldız parametreleri
├── astrai/                 # Çekirdek paket
│   ├── core/               # Yapısal Check/Status kayıtları, eski statü metni ayrıştırıcı, benchmark araçları
│   └── transit/            # search (BLS), checks (tek-çift, ikincil, centroid), fit (MCMC), vetting (statü)
├── transit_analyzer.py     # İndirme, analiz akışı, grafikler; hesaplar astrai/transit'ten yeniden dışa aktarılır
├── ml_validator.py         # XGBoost gezegen olasılığı ve SHAP XAI analizörü
├── vetting.py              # Kural tabanlı nihai statü (kabuk; mantık astrai/transit/vetting.py'de)
├── tests/                  # pytest test paketi (sentetik + canlı)
├── visualizer.py           # İnteraktif Plotly ve 3D WebGL yörünge simülatörü
├── train_classifier.py     # Model eğitim ve doğrulama betiği (7.352 kesin sınıflı KOI)
├── paper_generator.py      # AAS LaTeX ve ReportLab PDF makale üreticisi
├── survey_engine.py        # Çoklu hedef otonom kör tarama motoru
├── test_connection.py      # API ve model sağlık kontrol betiği
├── requirements.txt        # Python bağımlılıkları
├── Dockerfile              # Konteynerleştirme tanımı
├── docker-compose.yml       # Konteyner servis orkestrasyonu
├── api/ · web/ · demo/     # FastAPI servisi, Next.js arayüzü, kayıtlı demo paketleri
├── benchmark/              # Kör ölçüt düzeneği ve sonuç verisi
└── observations/           # Gradio çıktıları (git dışı)
```

---

## 📜 Lisans

Bu proje [MIT Lisansı](LICENSE) kapsamında lisanslanmıştır. Bilimsel ve eğitim amaçlı kullanıma tamamen açıktır.