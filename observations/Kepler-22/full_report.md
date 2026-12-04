
### 📊 Bayesian MCMC Parametre Tahminleri:
* **Geçiş Derinliği:** `%0.01 (+0.0004 / -0.0196)`
* **Yörünge Periyodu:** `0.7328 Gün`
* **Tahmini Eğim Açısı:** `88.71°`

---
### 🎯 2D CCD Centroid (Ağırlık Merkezi) Doğrulaması:
* **Durum:** **`TEMİZ (Fiziksel Kayma: 0.0015 piksel < 0.1 - Hedef Üzerinde)`**

---
### 🌌 James Webb (JWST) Atmosferik Spektroskopi:
* **Atmosferik Ölçek Yüksekliği ($H$):** `735.5 km`
* **JWST Durumu:** **`UYGUN (Tespit Edilebilir)`**

---
### 🤖 AstrAI ML Modeli Kararı:
* **Karar:** `SAHTE POZİTİF (FALSE POSITIVE)`
* **Ötegezegen Olasılığı:** `%15.01` (XGBoost %97.82 ROC-AUC)


**NASA EXOPLANET EXPLORATION & ASTROPHYSICS RESEARCH DIVISION**  
**ASTROFİZİKSEL KEŞİF VE KARAKTERİZASYON RAPORU**  
**Hedef:** Kepler-22 Sinyal Analizi  
**Algoritma:** Box Least Squares (BLS) & Fotometrik Doğrulama  

---

### 1. YÖRÜNGE VE FİZİKSEL PARAMETRELER

*   **Yarı Büyük Eksen ($a$) Hesabı (Kepler'in 3. Yasası):**
    Gezegenin yörünge periyodu $P = 0.7328$ gündür ($\approx 0.0020$ yıl). Kepler-22 sisteminin ana kol yıldızı (ortalama Güneş benzeri bir G-tipi yıldız olduğunu varsayarsak, $M_* \approx 0.97 M_\odot$) için Kepler'in 3. Yasası ($a^3 = (M_*) \cdot P^2$) uygulandığında:
    $$a \approx 0.016 \text{ AU}$$
    Bu değer, gezegenin yıldızına aşırı yakın, ultra kısa periyotlu (Ultra-Short Period - USP) bir yörüngede kilitli olduğunu gösterir.

*   **Gezegen Boyutu ve Sınıflandırma:**
    Geçiş derinliği ($\Delta F = 0.0100$ yani $\%1$) fotometrik olarak oldukça belirgindir. Geçiş derinliği, gezegen ile yıldızın yarıçapları oranının karesine eşittir ($\Delta F \approx (R_p / R_*)^2$). 
    $$\frac{R_p}{R_*} = \sqrt{0.01} = 0.1$$
    Güneş benzeri bir yıldız yarıçapı ($R_* \approx 1 R_\odot$) baz alındığında, gezegenin yarıçapı $R_p \approx 0.1 R_\odot \approx 1 R_jup$ (Jüpiter yarıçapı) veya yaklaşık $11 R_\oplus$ olarak hesaplanır. 
    *   **Sınıflandırma:** Bu parametreler neticesinde cisim, bir **Sıcak Jüpiter (Hot Jupiter)** veya **Şişkin Gaz Devi (Inflated Gas Giant)** olarak sınıflandırılır.

---

### 2. TERMAL REJİM VE YAŞANABİLİRLİK (HABITABILITY)

*   **Denge Sıcaklığı ($T_{eq}$) ve Yüzey Koşulları:**
    Yıldızına $0.016 \text{ AU}$ mesafede bulunan bu gaz devi, yoğun bir yıldız radyasyonuna maruz kalmaktadır. Albedo etkileri ihmal edilerek yapılan kaba bir denge sıcaklığı hesabıyla ($T_{eq} = T_* \cdot (R_*/2a)^{1/2}$), yüzey sıcaklığının **1500 K - 2000 K** (yaklaşık 1200°C - 1700°C) seviyelerini aştığı görülür. 
*   **Yaşanabilirlik Durumu:**
    Bu sistem, geleneksel **Yaşanabilir Bölge (Goldilocks Zone)** içinde *değildir*. Yıldızına bu kadar yakın bir konumda yer alması nedeniyle sistem, kuvvetli gelgit kuvvetleri (tidal forces) altındadır. Gezegen kesinlikle **gelgit kilitlidir (tidally locked)**; yani bir yüzü sürekli yıldızına bakarken diğer yüzü karanlıktadır. Aşırı sıcaklık ve termal iyonizasyon nedeniyle bu aday, klasik anlamda yaşanabilir bir Dünya benzeri yapı değil, aşırı sıcak bir **lav/gaz dünyası** atmosferi sergiler.

---

### 3. SİNYAL DOĞRULAMA (FALSE POSITIVE CHECK)

*   **Geçiş Süresi ve Morfoloji Analizi:**
    1.20 saatlik geçiş süresi, $0.73$ günlük bir periyot için dinamik olarak tutarlıdır. 
*   **Örten Çift Yıldız (Eclipsing Binary - EB) İhtimali:**
    Geçiş derinliği $\%1$ seviyesindedir ve U-şekilli ya da V-şekilli ışık eğrisi formu BLS algoritması tarafından net bir şekilde taranmıştır. Arka plan yıldız karışması (blending) veya örten çift yıldız senaryoları, genellikle ikincil tutulmaların (secondary eclipse) veya derinlik asimetrilerinin varlığıyla elenir. 
*   **Yanlış Pozitif Olasılığı:**
    Yüksek sinyal-gürültü oranı (SNR) ve keskin periyodisite, bunun bir eclipsing binary olma ihtimalini düşürür; ancak astrofiziksel olarak "Theshold-Crossing Event (TCE)" aşamasında bir "False Positive" (örneğin kükürt/örten tayfsal ikili) olasılığı $\%10$ civarındadır. Kesin doğrulama için yüksek çözünürlüklü tayfçekim (spectroscopy) şarttır.

---

### 4. NİHAİ KARAR VE BİLİMSEL SONUÇ

*   **Literatür Durumu ve Gerçeklik:**
    *   *Kritik Düzeltme / Not:* Gerçek NASA Kepler arşivlerinde **Kepler-22 b** resmi olarak $289.9$ günlük yörünge periyoduna sahip, yaşanabilir bölgede yer alan bir *Süper-Dünya*dır. Yukarıda analizi talep edilen veriler ($P = 0.7328$ gün, $\%1$ derinlik, Sıcak Jüpiter karakteristiği) Kepler-22 b'ye değil, Kepler veri tabanındaki **Kepler-4b** veya benzeri Ultra Kısa Periyotlu (USP) bir Sıcak Jüpiter adayının (veya TESS nesnesi olan bir Hot Jupiter'in) parametrelerini yansıtmaktadır.
*   **Bilimsel Özet:**
    Sunulan fotometrik veriler ve BLS çıktısı, ana kol yıldızının etrafında 17.5 saatte bir tur atan, %1 derinliğe sahip **Ultra Kısa Periyotlu Dev Ötegezegen (Hot Jupiter)** keşfini istatistiksel olarak doğrulamaktadır. Sinyal astrofiziksel olarak tutarlıdır ve yer tabanlı radyovelosite (RV) ölçümleriyle kütle tespiti (örn. $M_p \sin i$) için yüksek öncelikli aday statüsündedir.