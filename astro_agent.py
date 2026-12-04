import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from dotenv import load_dotenv
from google import genai
from google.genai import types

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

current_dir = Path(__file__).resolve().parent
load_dotenv(dotenv_path=current_dir / ".env")

# Gerçek ve aktif Google GenAI model havuzu (Hata durumunda sırayla devreye girer)
FALLBACK_MODELS = [
    "gemini-2.5-flash",
    "gemini-2.5-pro",
    "gemini-2.0-flash",
    "gemini-1.5-flash"
]


def get_client():
    current_key = os.getenv("GEMINI_API_KEY")
    if not current_key:
        raise ValueError("GEMINI_API_KEY bulunamadı! Lütfen .env dosyanıza ekleyin.")
    return genai.Client(api_key=current_key)


def _call_llm_with_fallback(client, system_instruction, user_prompt, temperature=0.2):
    """Yedek model havuzunu kullanarak hata toleranslı LLM çağrısı yapar."""
    last_err = None
    for model_name in FALLBACK_MODELS:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=temperature,
                ),
            )
            if response and response.text:
                return response.text.strip(), model_name
        except Exception as e:
            last_err = e
            print(f"[!] Model uyarısı ({model_name}): {e}. Yedek modele geçiliyor...")
            time.sleep(0.8)
    raise RuntimeError(f"Tüm model havuzu başarısız oldu. Son hata: {last_err}")


def generate_astrophysics_report(transit_data, ml_results=None, stellar_data=None):
    """
    Gerçek Çoklu Ajan (Multi-Agent) Mimarisinde 3 Uzman Ajanı Çalıştırır:
    - Ajan 1 (Teorisyen) ve Ajan 2 (Şüpheci) paralel (aynı anda) çalışır ve birbirinden bağımsız argüman üretir.
    - Ajan 3 (Baş Hakem) her iki uzmanın çıktılarını ve ML/SHAP kanıtlarını sentezleyerek nihai kararı verir.
    """
    client = get_client()
    stellar_data = stellar_data or {}
    ml_results = ml_results or {}

    target = transit_data.get("target", "Bilinmeyen Hedef")
    mission = transit_data.get("mission", "Kepler/TESS")
    period = float(transit_data.get("period_days", 1.0))
    depth = float(transit_data.get("transit_depth_percent", 0.01))
    rp_rs = float(transit_data.get("rp_rs_ratio", (depth / 100.0) ** 0.5))
    duration = float(transit_data.get("transit_duration_hours", 2.0))
    snr = transit_data.get("snr", "N/A")
    centroid = transit_data.get("centroid_status", "TEMİZ")
    odd_even = transit_data.get("odd_even_status", "TEMİZ")
    odd_even_sig = transit_data.get("odd_even_sigma", 0.0)
    inclination = transit_data.get("inclination_deg", 88.0)
    impact_b = transit_data.get("impact_param_b", 0.3)
    a_au = transit_data.get("semi_major_axis_au", 0.05)
    scale_h = transit_data.get("scale_height_km", "N/A")
    atm_ppm = transit_data.get("atm_signal_ppm", "N/A")
    jwst = transit_data.get("jwst_status", "N/A")

    # Yıldız ve Gezegen Fiziksel Parametreleri
    teff = stellar_data.get("teff_k", 5778.0)
    r_star = stellar_data.get("radius_srad", 1.0)
    m_star = stellar_data.get("mass_smass", 1.0)
    logg = stellar_data.get("logg", 4.44)
    is_fallback = stellar_data.get("is_fallback", False)
    star_source = stellar_data.get("source", "NASA Exoplanet Archive")

    r_earth = ml_results.get("estimated_radius_earth", round(rp_rs * r_star * 109.076, 2))
    teq_k = ml_results.get("estimated_teq_k", "N/A")
    ml_dec = ml_results.get("decision", transit_data.get("ml_decision", "DEĞERLENDİRİLMEDİ"))
    ml_prob = ml_results.get("planet_prob", transit_data.get("ml_confidence", 50.0))
    top_pos = ", ".join(ml_results.get("top_positive_features", [])) or "Yok"
    top_neg = ", ".join(ml_results.get("top_negative_features", [])) or "Yok"

    data_dossier = f"""
--- SİSTEM VE GÖZLEMSEL BULGULAR DOSYASI ---
- Hedef Sistem: {target} (Gözlem Misyonu: {mission})
- Yıldız Kaynağı: {star_source} (Fallback Kullanıldı mı?: {'EVET - DİKKAT!' if is_fallback else 'HAYIR - Gerçek Katalog Verisi'})
- Yıldız Parametreleri: Teff = {teff} K | R* = {r_star} R_Güneş | M* = {m_star} M_Güneş | log(g) = {logg}
- Yörünge Periyodu (P): {period:.5f} Gün | Yarı-Büyük Eksen (a): {a_au} AU
- Geçiş Derinliği: %{depth:.4f} (Rp/R* = {rp_rs:.4f}) | Geçiş Süresi (T14): {duration:.2f} Saat
- Türetilen Gezegen Yarıçapı (Rp): {r_earth} R_Dünya | Denge Sıcaklığı (Teq): {teq_k} K
- Yörünge Eğim Açısı (i): {inclination}° | Etki Parametresi (b): {impact_b}
- Sinyal-Gürültü Oranı (SNR): {snr}
- 2D CCD Centroid (Astrometrik Kayma): {centroid}
- NASA Tek-Çift Transit Derinlik Testi (Odd-Even): {odd_even} (Fark: {odd_even_sig} sigma)
- JWST Atmosferik Ölçek Yüksekliği (H): {scale_h} km | Transmisyon Sinyali: {atm_ppm} ppm ({jwst})
- XGBoost Sınıflandırıcı Kararı: {ml_dec} (%{ml_prob} Onay Olasılığı)
- SHAP XAI Pozitif Katkılar: {top_pos}
- SHAP XAI Negatif / Zorlayıcı Unsurlar: {top_neg}
"""

    sys_theorist = (
        "Sen AstrAI Bilim Kurulu'nun 1. Ajanısın: ASTROFİZİK TEORİSYENİ (The Theorist). "
        "Görevin, sunulan yörünge mekaniği, gezegen yarıçapı, yıldız parametreleri ve atmosferik ölçek yüksekliği "
        "verilerini ilk ilkelere (Kepler yasaları, termodinamik denge, hidrostatik ölçek yüksekliği) dayanarak "
        "analiz etmektir. Sadece kendi bölümünü ('### 🏛️ AJAN 1: ASTROFİZİK TEORİSYENİ (THE THEORIST)' başlığıyla) yaz."
    )
    prompt_theorist = (
        f"{data_dossier}\n\n"
        "Yukarıdaki verilere dayanarak:\n"
        "1. Kepler 3. Yasası çerçevesinde yörünge geometrisini ($a$, $i$, $b$) ve geçiş süresinin yıldız yoğunluğuyla uyumunu incele.\n"
        "2. Gezegenin yarıçapını ($R_\\oplus$) ve denge sıcaklığını ($T_{eq}$) kullanarak fiziksel sınıfını (Karasal, Süper-Dünya, Sub-Neptün, Sıcak Jüpiter vb.) ve olası iç yapısını belirle.\n"
        "3. JWST transmisyon spektroskopisi sinyalini (ppm) ve ölçek yüksekliğini ($H$) değerlendir."
    )

    sys_skeptic = (
        "Sen AstrAI Bilim Kurulu'nun 2. Ajanısın: ŞÜPHECİ DENETÇİ & SAHTE POZİTİF DEDEKTİFİ (The Skeptic). "
        "Görevin, bu sinyalin gerçek bir gezegen DEĞİL, bir Sahte Pozitif (Arka Plan Örten Çift Yıldız - BEB, "
        "Sıyıran Çift Yıldız, enstrümantal artefakt veya yıldız lekesi) olabileceği yönündeki tüm zayıf noktaları "
        "acımasızca denetlemektir. Sadece kendi bölümünü ('### 🛡️ AJAN 2: ŞÜPHECİ DENETÇİ & FALSE POSITIVE DEDEKTİFİ (THE SKEPTIC)' başlığıyla) yaz."
    )
    prompt_skeptic = (
        f"{data_dossier}\n\n"
        "Yukarıdaki verilere dayanarak:\n"
        "1. 2D CCD Centroid astrometrik kayma verisini ve arka plan yıldız karışması (blending) riskini denetle.\n"
        "2. Tek-Çift transit derinlik farkını ($Z_{odd-even}$) ve etki parametresini ($b$) incele: Sıyıran örten çift yıldız (grazing EB) riski var mı?\n"
        "3. XGBoost kararını, SHAP negatif özniteliklerini ve eğer yıldız verisinde Fallback kullanıldıysa bunun yarattığı yarıçap yanılgısını eleştir."
    )

    print("[+] Ajan 1 (Teorisyen) ve Ajan 2 (Şüpheci) paralel olarak çalıştırılıyor...")
    with ThreadPoolExecutor(max_workers=2) as executor:
        fut_theo = executor.submit(_call_llm_with_fallback, client, sys_theorist, prompt_theorist, 0.2)
        fut_skep = executor.submit(_call_llm_with_fallback, client, sys_skeptic, prompt_skeptic, 0.25)
        theo_text, model_used = fut_theo.result()
        skep_text, _ = fut_skep.result()

    sys_referee = (
        "Sen AstrAI Bilim Kurulu'nun 3. Ajanısın: BAŞ HAKEM (The Chief Referee). "
        "Görevin, Teorisyen ve Şüpheci ajanların argümanlarını, astrometrik testleri ve XGBoost/SHAP bulgularını "
        "sentezleyerek hakemli dergi (AAS / MNRAS) standardında nihai kararı vermektir. "
        "Sadece kendi bölümünü ('### ⚖️ AJAN 3: BAŞ HAKEM KONSENSÜSÜ & NİHAİ KARAR (THE REFEREE)' başlığıyla) yaz."
    )
    prompt_referee = (
        f"{data_dossier}\n\n"
        f"--- TEORİSYEN RAPORU ---\n{theo_text}\n\n"
        f"--- ŞÜPHECİ DENETÇİ RAPORU ---\n{skep_text}\n\n"
        "İki uzmanın argümanlarını sentezle:\n"
        "1. Hangi uzmanın kanıtları istatistiksel ve fiziksel olarak daha ağır basıyor?\n"
        "2. NİHAİ STATÜ: [ONAYLANMIŞ ÖTEGEZEGEN / KUVVETLİ ADAY / SAHTE POZİTİF / GÜRÜLTÜ]\n"
        "3. Doğrulama için spesifik Gelecek Gözlem Stratejisi (HARPS/ESPRESSO Radyal Hız kütle ölçümü, JWST NIRSpec/NIRISS, Yüksek Çözünürlüklü Speckle/AO görüntüleme vb.)."
    )

    print("[+] Ajan 3 (Baş Hakem) konsensüs kararını oluşturuyor...")
    ref_text, ref_model = _call_llm_with_fallback(client, sys_referee, prompt_referee, 0.15)
    print(f"[✓] 3 Ajanlı Bilim Kurulu Raporu tamamlandı (Aktif Model: {ref_model}).")

    return f"{theo_text}\n\n---\n\n{skep_text}\n\n---\n\n{ref_text}"


if __name__ == "__main__":
    ornek_veri = {
        "target": "Kepler-10",
        "mission": "Kepler",
        "period_days": 0.83749,
        "transit_depth_percent": 0.0152,
        "rp_rs_ratio": 0.0125,
        "transit_duration_hours": 1.81,
        "snr": 42.5,
        "centroid_status": "TEMİZ (Kayma: 0.008\" [0.0020 px, 0.4σ] - Hedef Yıldız Üzerinde)",
        "odd_even_status": "TEMİZ (Tek-Çift Farkı: 0.40σ < 3.0 - Gezegensel Simetri)",
        "odd_even_sigma": 0.40,
        "inclination_deg": 84.8,
        "impact_param_b": 0.35,
        "semi_major_axis_au": 0.0168,
        "scale_height_km": 18.5,
        "atm_signal_ppm": 4.2,
        "jwst_status": "ZAYIF (Zorlu Hedef)"
    }
    ml_res = {
        "decision": "ONAYLI ÖTEGEZEGEN (CONFIRMED)",
        "planet_prob": 94.2,
        "estimated_radius_earth": 1.47,
        "estimated_teq_k": 2130.0,
        "top_positive_features": ["Sinyal SNR Değeri (+1.45)", "Yörünge Periyodu (+0.92)"],
        "top_negative_features": ["Denge Sıcaklığı (-0.28)"]
    }
    rapor = generate_astrophysics_report(ornek_veri, ml_results=ml_res)
    print("\n" + "=" * 70)
    print(rapor)