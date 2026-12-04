# 🪐 AstrAI: Autonomous Multi-Agent Exoplanet Validation & Characterization Laboratory

[![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12%20%7C%203.14-blue.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![ML](https://img.shields.io/badge/ML-XGBoost%2097.8%25%20AUC-brightgreen.svg)](https://xgboost.readthedocs.io/)
[![XAI](https://img.shields.io/badge/XAI-SHAP%20Explainability-blueviolet.svg)](https://shap.readthedocs.io/)
[![Reasoning](https://img.shields.io/badge/Reasoning-Gemini%20Multi--Agent-orange.svg)](https://ai.google.dev/)
[![Data](https://img.shields.io/badge/Data-NASA%20MAST%20%26%20ESA%20Gaia-red.svg)](https://mast.stsci.edu/)

**AstrAI**, uzay teleskoplarından (NASA Kepler ve TESS) gelen fotometrik zaman serilerini işleyen, Box Least Squares (BLS) ile periyodik geçişleri tespit eden, 9.500+ hedefle eğitilmiş **XGBoost (%97.82 ROC-AUC) + SHAP Açıklanabilir Yapay Zeka** ve **Gemini 3 Ajanlı Bilim Heyeti Münazarası** ile astrofiziksel doğrulama yapan uçtan uca otonom bir laboratuvardır.

---

## 🏗️ Sistem Mimarisi

```mermaid
flowchart TD
    A[Kullanıcı Hedefi: örn. Kepler-7] --> B[Catalog Engine: NASA TAP & ESA Gaia]
    B --> C[Transit Analyzer: Lightkurve & BLS Periodogram]
    C --> D1[Astrometrik Doğrulama: 2D CCD Centroid Offset]
    C --> D2[NASA Standardı: Tek-Çift Transit Derinlik Testi Odd-Even]
    C --> E[Bayesian MCMC: emcee & Corner Posterior Analizi]
    E --> F[JWST Fizibilite & Atmosferik Ölçek Yüksekliği H]
    C & B --> G[ML Validator: XGBoost Sınıflandırıcı & SHAP XAI]
    C & E & G --> H[Astro Agent: 3 Ajanlı Bilim Kurulu Münazarası]
    C & E --> V[Visualizer: Plotly İnteraktif Işık Eğrisi & 3D Yörünge Simülatörü]
    H & G & E --> I[Paper Generator: AAS LaTeX & ReportLab PDF Makalesi]
    I & V --> J[Gradio Zirve Dashboard & İndirilebilir Bilimsel Raporlar]
```

---

## 🚀 Temel Yetenekler & Özellikler

1. **🔬 Otonom NASA Fotometrisi & Çoklu Çeyrek Birleştirme:**
   * NASA MAST arşivinden Kepler ve TESS teleskop verilerini otomatik sorgular, birden fazla gözlem çeyreğini birleştirir (`stitch`), aykırı değerleri filtreler ve BLS ile periyot taraması yapar.
2. **🛡️ İki Kademeli Sahte Pozitif (False Positive) Filtresi:**
   * **2D CCD Centroid Astrometrisi:** Piksel düzeyinde hedef kayması analizi yaparak arka plandaki optik karışmaları eler.
   * **NASA Tek-Çift Transit Testi (Odd-Even Check):** Tek ve çift dönem transit derinlik farkını istatistiksel ($\sigma$) olarak test ederek Örten Çift Yıldızları (Eclipsing Binaries) anında yakalar.
3. **📊 Bayesian MCMC & Posterior Dağılımları:**
   * `emcee` kütüphanesi ile Markov Chain Monte Carlo simülasyonu çalıştırır; geçiş derinliği, süresi ve zamanı için posterior güven aralıklarını (%16, %50, %84) ve köşe (Corner) grafiklerini üretir.
4. **🧠 Açıklanabilir Yapay Zeka (SHAP XAI):**
   * Özel eğitilmiş XGBoost modeli (%97.82 ROC-AUC) sadece skor üretmez; SHAP analiz grafiği ile modelin karar verirken hangi fiziksel özniteliğe ne kadar ağırlık verdiğini açıklar.
5. **🏛️ 3 Ajanlı Bilim Kurulu Münazarası (Multi-Agent Panel):**
   * **Ajan 1 (Astrofizik Teorisyeni):** Yörünge mekaniği, $T_{eq}$, yaşanabilirlik ve JWST transmisyon spektroskopisi analizi yapar.
   * **Ajan 2 (Şüpheci Denetçi):** Centroid kaymasını, tek-çift derinlik asimetrisini ve enstrümantal artefaktları denetler.
   * **Ajan 3 (Baş Hakem Konsensüsü):** İki ajanın bulgularını ve XGBoost+SHAP çıktısını sentezleyerek nihai hakemli kararı ve gözlem tavsiyelerini yayınlar.
6. **🪐 İnteraktif 3D Yörünge Simülatörü & Plotly Grafikleri:**
   * HTML5/WebGL ile gerçek fiziksel eğim ($i$) ve yarı büyük eksen ($a$) parametrelerine dayalı 3 boyutlu canlı yörünge simülatörü.
   * Yakınlaşılabilir, kaydırılabilir 2 panelli Plotly ışık eğrisi ve rezidüel grafiği.
7. **📄 AAS & Overleaf Uyumlu Resmi Makale Fabrikası:**
   * Amerikan Astronomi Topluluğu (AAS) formatında doğrudan Overleaf uyumlu `.tex` dosyası ve yayın kalitesinde `.pdf` araştırma notu derler.

---

## 💻 Kurulum ve Çalıştırma

### 1. Yerel Kurulum (Local Environment)

```bash
# Depoyu klonlayın
git clone https://github.com/bugra/AstrAI.git
cd AstrAI

# Sanal ortam oluşturun ve etkinleştirin
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

# Bağımlılıkları yükleyin
pip install -r requirements.txt

# Çevre değişkenlerini tanımlayın
cp .env.example .env
# .env dosyasını açıp GEMINI_API_KEY anahtarınızı girin

# Bağlantıyı test edin
python test_connection.py

# Web arayüzünü başlatın
python app.py
```

### 2. Docker & Docker Compose ile Çalıştırma

```bash
# .env dosyanızı oluşturun ve API anahtarınızı ekleyin
cp .env.example .env

# Docker konteynerini derleyin ve başlatın
docker compose up --build -d

# Tarayıcınızda açın: http://localhost:7860
```

---

## ⚙️ Çevre Değişkenleri (.env)

| Değişken | Açıklama |
| :--- | :--- |
| `GEMINI_API_KEY` | Google AI Studio üzerinden alınan geçerli Gemini API anahtarı. |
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
| `SAHTE POZİTİF` | Tek-çift derinlik farkı (≥3σ ve ≥%10) veya faz 0.5'te ikincil tutulma (≥3σ ve birincilin ≥%10'u) |
| `SAHTE POZİTİF ŞÜPHESİ` | Anlamlı centroid kayması veya yarıçap > 30 R⊕ |
| `ADAY` | Bir test yapılamadı, SNR < 10 ya da ML gezegen olasılığı < %50 |
| `KUVVETLİ ADAY` | Tüm testler temiz, SNR ≥ 10, ML gezegen lehine |
| `BİLİNEN GEZEGEN` | Periyot NASA kataloğundaki bir gezegenle %0.5 içinde eşleşiyor |

Sistem hiçbir sinyali tek başına "onaylanmış gezegen" ilan etmez; onay bağımsız gözlem gerektirir.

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
├── astro_agent.py          # 3 Ajanlı Gemini bilim kurulu münazara motoru
├── catalog_engine.py       # NASA TAP API ve ESA Gaia yıldız parametre sorgulayıcısı
├── transit_analyzer.py     # BLS, 2D Centroid, Odd-Even testi, MCMC simülasyonu
├── ml_validator.py         # XGBoost gezegen olasılığı ve SHAP XAI analizörü
├── vetting.py              # Kural tabanlı nihai statü (SİNYAL YOK … BİLİNEN GEZEGEN)
├── tests/                  # pytest test paketi (sentetik + canlı)
├── visualizer.py           # İnteraktif Plotly ve 3D WebGL yörünge simülatörü
├── train_classifier.py     # Model eğitim ve doğrulama betiği (9.5k+ KOI)
├── paper_generator.py      # AAS LaTeX ve ReportLab PDF makale üreticisi
├── survey_engine.py        # Çoklu hedef otonom kör tarama motoru
├── test_connection.py      # API ve model sağlık kontrol betiği
├── requirements.txt        # Python bağımlılıkları
├── Dockerfile              # Konteynerleştirme tanımı
├── docker-compose.yml       # Konteyner servis orkestrasyonu
└── observations/           # Üretilen makaleler, grafikler ve raporlar (git-ignored)
```

---

## 📜 Lisans

Bu proje [MIT Lisansı](LICENSE) kapsamında lisanslanmıştır. Bilimsel ve eğitim amaçlı kullanıma tamamen açıktır.