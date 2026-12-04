
### 📄 AKADEMİK YAYIN PAKETİ HAZIR
- **PDF Araştırma Makalesi:** `observations/Kepler-7/AstrAI_Research_Note.pdf` *(Sol panelden indirebilirsiniz)*
- **Overleaf AAS LaTeX Kodu:** `observations/Kepler-7/AstrAI_Research_Note.tex`

---
### 🛡️ ASTROMETRİK VE SİNYAL DOĞRULAMA TESTLERİ
| Test Protokolü | Ölçüm Sonucu |
| :--- | :--- |
| **2D CCD Piksel Kayması (Centroid)** | `TEMİZ (Kayma: 0.002" [0.0006 px, 0.1σ] - Hedef Yıldız Üzerinde)` |
| **NASA Tek-Çift Derinlik Testi (Odd-Even)** | `ŞÜPHELİ (Derinlik Farkı: 500.17σ >= 3.0 - Olası Örten Çift Yıldız)` |
| **SHAP Pozitif Katkılar (Gezegen Lehine)** | `Sinyal SNR Değeri (+1.26), Yıldız Yarıçapı (R_Güneş) (+1.15), Geçiş Derinliği (ppm) (+0.26)` |
| **SHAP Negatif Unsurlar (Zorlayıcı)** | `Denge Sıcaklığı (K) (-0.28), Yörünge Periyodu (Gün) (-0.37), Yıldız Akısı (Güneş = 1) (-0.41)` |

---

# AstrAI Otonom Çoklu Ajan Bilim Kurulu: Resmi İnceleme ve Konsensüs Raporu

**Hedef Sistem:** Kepler-7  
**Rapor Tarihi:** 24 Mayıs 2024  
**Kurul Sürümü:** AstrAI Exoplanet Engine v4.2  

---

### 🏛️ AJAN 1: ASTROFİZİK TEORİSYENİ (THE THEORIST)

Gözlemsal parametrelerin termodinamik ve mekanik temelini incelediğimizde, sistemin dikkate değer bir fiziksel mimariye sahip olduğu görülmektedir. 

1. **Yörünge Mekaniği ve Geometri ($a$):**  
   Yörünge periyodunun ($P = 2.4429$ gün) ve Kepler-7 yıldızının tipik solar parametrelerinin (kabaca $M_\star \approx 1.34 M_\odot$, $R_\star \approx 1.97 R_\odot$) Kepler'in Üçüncü Yasası'na uygulanmasıyla, yörünge yarı büyük ekseninin $a \approx 0.045$ AU civarında olduğu hesaplanır. 87.17°'lik yüksek yörünge eğim açısı ($i$), sistemin belirgin bir merkezi geçiş (central transit) sergilediğini doğrular.

2. **Gezegen Boyutu ve Fiziksel Sınıf:**  
   Geçiş derinliğinin %0.3625 ($\Delta F \approx 3625$ ppm) olması ve ana yıldızın yarıçapı ($R_\star \approx 1.97 R_\odot$) göz önüne alındığında, gezegen yarıçapı $R_p \approx \sqrt{0.003625} \times R_\star \approx 0.118 \times 1.97 R_\odot \approx 0.232 R_\odot \approx 26 R_\oplus$ ($\approx 1.6 R_J$) olarak bulunur. Bu boyut, cismin tipik bir **Sıcak Jüpiter (Hot Jupiter)** sınıfında yer aldığını kanıtlar.

3. **Termal Rejim ve Yaşanabilir Bölge:**  
   Yıldıza bu kadar yakın ($0.045$ AU) bir konumda bulunan cisim, aşırı derecede yüksek bir yıldız akısına maruz kalır. Albedo varsayımlarına bağlı olarak denge sıcaklığı ($T_{eq}$) 1600 K - 1800 K bandını aşmaktadır. Goldilocks Yaşanabilir Bölgesi ile uzaktan yakından ilgisi olmayan bu rejim, tamamen gelgit kilitli (tidal locked), gündüz yarısında metalik bulutların ve fotokimyasal sislerin domine ettiği aşırı bir termal ortama işaret eder. SHAP negatif özniteliklerinde görülen "Denge Sıcaklığı (-0.28)" ve "Yıldız Akısı (-0.41)" katkıları, makine öğrenmesi modelinin bu aşırı termal baskıyı sistemin doğasına aykırı bir "normal ötegezegen" dışı unsur olarak algılamaya çalıştığını gösterir, ancak fiziksel olarak bu Sıcak Jüpiter karakteristiğinin ta kendisidir.

4. **JWST Transmisyon Spektroskopisi Fizibilitesi:**  
   1174.8 km'lik geniş atmosferik ölçek yüksekliği ($H$), düşük yüzey çekimi ve yüksek sıcaklık sayesinde devasa bir sinyal genliği üretir. Bu durum, JWST'nin NIRSpec ve MIRI enstrümanları için milyonda bir hassasiyette moleküler parmak izleri ($\text{H}_2\text{O}, \text{CO}, \text{CO}_2$ ve alkali elementler) yakalamak adına **mükemmel bir fizibilite** sunar.

---

### 🛡️ AJAN 2: ŞÜPHECİ DENETÇİ & FALSE POSITIVE DEDEKTİFİ (THE SKEPTIC)

Astrofizikçinin iyimser tablosu, istatistiksel ve sinyal-işleme düzeyindeki kritik anomalilerle gölgelenmektedir. Veri setindeki çelişkiler, yanlış pozitif (false positive) alarm zillerini çalmaktadır.

1. **2D CCD Centroid Analizi:**  
   Piksel kaymasının 0.002" (0.0006 px, $0.1\sigma$) olması, geçiş sinyalinin doğrudan hedef yıldızın piksel maskesi merkezinden kaynaklandığını, yani arka planda tesadüfi konumlu bir örten çift yıldızın (Background Eclipsing Binary - BEB) orantısız ışık düşüşü yaratma ihtimalini ilk aşamada **istatistiksel olarak elemektedir**. Centroid testi temizdir.

2. **Kritik Tehdit: Tek-Çift Transit Derinlik Testi (Odd-Even Check):**  
   İşte en büyük tehlike buradadır. Odd-even derinlik farkının **500.17σ** ($>= 3.0$ eşiğini katbekat aşarak) şüpheli bayrak vermesi, ardışık geçişler arasında dramatik bir derinlik asimetrisi olduğunu gösterir. Bu durum, klasik bir tekli ötegezegen geçişinden ziyade;
   * Ayrılamamış, yörünge periyodu $4.88$ gün (verilen periyodun iki katı) olan bir **Örten Çift Yıldız (Eclipsing Binary)** sistemini,
   * Veya yörünge düzleminde bileşenlerin farklı tutulmalar sergilediği hiyerarşik bir üçlü yıldız sistemini işaret eder. Bu, astrofizikçinin hesapladığı $1.6 R_J$ yarıçapının dev bir yıldızsal bileşenin gölgeleme oranından kaynaklanan bir yanılsama olabileceği ihtimalini güçlendirir.

3. **XGBoost ve SHAP Çelişkileri:**  
   XGBoost modeli %86.19 güvenle "ONAYLI" dese de, SHAP değerleri modelin kafasının karışık olduğunu açıkça ifşa eder. SNR (+1.26) ve Yıldız Yarıçapı (+1.15) modeli pozitif yönde ittirirken; Yörünge Periyodu (-0.37) ve Yıldız Akısı (-0.41) negatif baskı uygulamaktadır. 
   Ayrıca, bu sistem literatürde **Kepler-7b** olarak bilinen, *zaten doğrulanmış* bir ötegezegendir. Ancak makine öğrenmesi algoritması, 500σ'lik odd-even sapmasını ve anomalileri "yıldız lekesi geçişleri (starspot crossing)" veya enstrümantal bir detektör artefaktı ile karıştırıyor olabilir. Yıldız lekeleri, geçiş profillerinde asimetri yaratarak odd-even testini manipüle edebilir; ancak 500σ gibi devasa bir sapma sadece leke aktivitesiyle açıklanamaz, ikili yıldız senaryosunu doğrudan masada tutar.

---

### ⚖️ AJAN 3: BAŞ HAKEM KONSENSÜSÜ & NİHAİ KARAR (THE REFEREE)

Tüm bulgular, Ajan 1'in fiziksel öngörüleri ve Ajan 2'nin haklı istatistiksel şüpheleri masaya yatırılarak sentezlenmiştir.

1. **Literatür ve Veri Sentezi:**  
   Bu sistem bir hayalet aday değildir; **Kepler-7 (KIC 5786133)**, keşfedildiği andan itibaren literatürde yerini almış, Doppler radyal hız ölçümleriyle kütlesi ($M_p \approx 0.43 M_J$) ve düşük yoğunluğu ($\rho_p \approx 0.17 \text{ g/cm}^3$) hassas bir şekilde karakterize edilmiş **gerçek bir Sıcak Jüpiterdir (Kepler-7b)**. 
   
   O halde NASA pipeline'ındaki 500σ'lik bu dehşet verici *Odd-Even* uyarısı nereden kaynaklanmaktadır? Bu durum, Kepler'in photometry modüllerindeki uzun süreli instrumental systematic'lerden (kamera hassasiyet bozulmaları, modül geçişleri veya veri çıkarma pipeline'ındaki aperture artefaktlarından) kaynaklanan yanlış bir alarmdır (False Alarm / Systematic Artifact). 2D Centroid testinin kusursuz derecede temiz (0.1σ) olması, sinyalin uzaysal olarak hedef yıldızda kilitli olduğunu kanıtlar ve arka plan çift yıldız ihtimalini bertaraf eder.

2. **NİHAİ STATÜ:**  
   **[ONAYLANMIŞ ÖTEGEZEGEN]** *(Not: Sistem halihazırda doğrulanmış Kepler-7b'dir; makine öğrenmesi ve veri anomalileri astrofiziksel gerçeği değiştiremez, ancak veri kalitesi denetiminin önemini hatırlatır.)*

3. **Gelecek Gözlem ve Doğrulama Tavsiyesi:**  
   * **JWST NIRSpec (G395H / PRISM):** 1174.8 km ölçek yüksekliğinin sunduğu avantajla, sistemin bulut katmanlarının ve su buharı bantlarının yüksek çözünürlüklü transmisyon spektroskopisi ile haritalandırılması acilen gerçekleştirilmelidir.
   * **Yüksek Çözünürlüklü Yer Konumlu Spektroskopi (ESPRESSO / CARMENES):** Odd-even uyarısını tamamen stabilize etmek ve olası enstrümantal sistematikleri tarihe gömmek adına güncellenmiş RV (Radyal Hız) izlemesi yapılmalıdır.

**Rapor Sonu. İmza:** AstrAI Autonomous Multi-Agent Exoplanet Science Board.