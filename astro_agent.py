import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from dotenv import load_dotenv
from display import fmt_measure, to_float, NOT_MEASURED
from google import genai
from google.genai import errors, types

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

current_dir = Path(__file__).resolve().parent
load_dotenv(dotenv_path=current_dir / ".env")

# Varsayılan model havuzu (sırayla denenir). .env içinde GEMINI_MODELS=a,b,c ile değiştirilebilir.
# 2026-12-04 itibarıyla API'de erişilebilir olduğu doğrulandı (client.models.list()).
DEFAULT_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
    "gemini-3.7-flash",
    "gemini-3.5-flash",
]

# 404 veren (kaldırılmış) modeller bu süreç boyunca bir daha denenmez.
_DEAD_MODELS = set()
_dead_lock = threading.Lock()


def get_model_pool():
    env = os.getenv("GEMINI_MODELS", "")
    models = [m.strip() for m in env.split(",") if m.strip()]
    return models or list(DEFAULT_MODELS)


def reset_dead_models():
    with _dead_lock:
        _DEAD_MODELS.clear()


def get_client():
    current_key = os.getenv("GEMINI_API_KEY")
    if not current_key:
        raise ValueError("GEMINI_API_KEY bulunamadı! Lütfen .env dosyanıza ekleyin.")
    return genai.Client(api_key=current_key, http_options=types.HttpOptions(timeout=180_000))


def _call_llm_with_fallback(client, system_instruction, user_prompt, temperature=0.2):
    """Yedek model havuzunu kullanarak hata toleranslı LLM çağrısı yapar."""
    last_err = None
    for model_name in get_model_pool():
        if model_name in _DEAD_MODELS:
            continue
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
        except errors.ClientError as e:
            last_err = e
            if e.code == 404:
                with _dead_lock:
                    _DEAD_MODELS.add(model_name)
                print(f"[!] {model_name} artık mevcut değil (404). Havuzdan çıkarıldı.")
                continue
            print(f"[!] Model uyarısı ({model_name}): {e}. Yedek modele geçiliyor...")
            time.sleep(0.8)
        except Exception as e:
            last_err = e
            print(f"[!] Model uyarısı ({model_name}): {e}. Yedek modele geçiliyor...")
            time.sleep(0.8)
    raise RuntimeError(f"Tüm model havuzu başarısız oldu. Son hata: {last_err}")


def generate_astrophysics_report(transit_data, ml_results=None, stellar_data=None, verdict=None):
    """
    3 uzman ajanlı açıklama raporu:
    - Ajan 1 (Teorisyen) ve Ajan 2 (Şüpheci) paralel çalışır ve bağımsız argüman üretir.
    - Ajan 3 (Baş Hakem) iki raporu sentezler ve kural tabanlı sistem kararını AÇIKLAR.
    Nihai statüyü vetting.decide belirler; dil modeli bu statüyü değiştiremez.
    """
    client = get_client()
    stellar_data = stellar_data or {}
    ml_results = ml_results or {}
    if verdict is None:
        from vetting import decide
        verdict = decide(transit_data, ml_results)
    verdict_reasons = "\n".join(f"  • {r}" for r in verdict.get("reasons", [])) or "  • (gerekçe yok)"

    target = transit_data.get("target", "Bilinmeyen Hedef")
    mission = transit_data.get("mission", "Kepler/TESS")
    period = transit_data.get("period_days")
    depth = transit_data.get("transit_depth_percent")
    depth_f = to_float(depth)
    rp_rs = to_float(transit_data.get("rp_rs_ratio"))
    if rp_rs is None and depth_f is not None and depth_f >= 0:
        rp_rs = (depth_f / 100.0) ** 0.5
    duration = transit_data.get("transit_duration_hours")
    snr = transit_data.get("snr")
    centroid = transit_data.get("centroid_status", NOT_MEASURED)
    odd_even = transit_data.get("odd_even_status", NOT_MEASURED)
    odd_even_sig = transit_data.get("odd_even_sigma")
    inclination = transit_data.get("inclination_deg")
    impact_b = transit_data.get("impact_param_b")
    a_au = transit_data.get("semi_major_axis_au")
    scale_h = transit_data.get("scale_height_km")
    atm_ppm = transit_data.get("atm_signal_ppm")
    jwst = transit_data.get("jwst_status", "N/A")

    # Yıldız ve Gezegen Fiziksel Parametreleri
    teff = stellar_data.get("teff_k")
    r_star = stellar_data.get("radius_srad")
    m_star = stellar_data.get("mass_smass")
    logg = stellar_data.get("logg")
    is_fallback = stellar_data.get("is_fallback", False)
    star_source = stellar_data.get("source", "NASA Exoplanet Archive")

    r_earth = ml_results.get("estimated_radius_earth")
    if r_earth is None and rp_rs is not None and to_float(r_star) is not None:
        r_earth = rp_rs * float(r_star) * 109.076
    teq_k = ml_results.get("estimated_teq_k")
    ml_dec = ml_results.get("decision", transit_data.get("ml_decision", "DEĞERLENDİRİLMEDİ"))
    ml_prob = ml_results.get("planet_prob", transit_data.get("ml_confidence"))
    top_pos = ", ".join(ml_results.get("top_positive_features", [])) or "Yok"
    top_neg = ", ".join(ml_results.get("top_negative_features", [])) or "Yok"

    data_dossier = f"""
--- SİSTEM VE GÖZLEMSEL BULGULAR DOSYASI ---
- Hedef Sistem: {target} (Gözlem Misyonu: {mission})
- Yıldız Kaynağı: {star_source} (Fallback Kullanıldı mı?: {'EVET - DİKKAT! Yıldız parametreleri varsayımdır (Güneş değerleri), ölçüm değildir; yarıçap ve yoğunluk çıkarımlarını buna göre eleştirin' if is_fallback else 'HAYIR - Gerçek Katalog Verisi'})
- Yıldız Parametreleri{' (VARSAYIM)' if is_fallback else ''}: Teff = {fmt_measure(teff, '.0f', ' K')} | R* = {fmt_measure(r_star, '.3f', ' R_Güneş')} | M* = {fmt_measure(m_star, '.3f', ' M_Güneş')} | log(g) = {fmt_measure(logg, '.2f')}
- Yörünge Periyodu (P): {fmt_measure(period, '.5f', ' Gün')} | Yarı-Büyük Eksen (a): {fmt_measure(a_au, '.4f', ' AU')}
- Geçiş Derinliği: {fmt_measure(depth, '.4f')} % (Rp/R* = {fmt_measure(rp_rs, '.4f')}) | Geçiş Süresi (T14): {fmt_measure(duration, '.2f', ' Saat')}
- Türetilen Gezegen Yarıçapı (Rp): {fmt_measure(r_earth, '.2f', ' R_Dünya')} | Denge Sıcaklığı (Teq): {fmt_measure(teq_k, '.0f', ' K')}
- Yörünge Eğim Açısı (i): {fmt_measure(inclination, '.2f', '°')} | Etki Parametresi (b): {fmt_measure(impact_b, '.2f')}
- Sinyal-Gürültü Oranı (SNR): {fmt_measure(snr, '.1f')}
- 2D CCD Centroid (Astrometrik Kayma): {centroid}
- NASA Tek-Çift Transit Derinlik Testi (Odd-Even): {odd_even} (Fark: {fmt_measure(odd_even_sig, ".2f", " sigma")})
- İkincil Tutulma Testi (Faz 0.5): {transit_data.get("secondary_status", "N/A")}
- Periyot Düzeltmesi: {transit_data.get("period_correction") or "Yok"}
- Ek Periyodik Sinyaller (doğrulanmamış TCE; tek-çift ve ikincil tutulma testleri uygulandı, centroid testi uygulanmadı; gezegen olarak sunma): {transit_data.get("additional_signals") or "Yok"}
- JWST Atmosferik Ölçek Yüksekliği (H): {fmt_measure(scale_h, ".1f", " km")} | Transmisyon Sinyali: {fmt_measure(atm_ppm, ".1f", " ppm")} ({jwst})
- XGBoost Sınıflandırıcı: {ml_dec} (gezegen olasılığı {fmt_measure(ml_prob, ".1f", " %")}; bu bir onay değil, olasılıktır)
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
        "Nihai statü, sahte pozitif testleri ve ML sonucundan KURAL TABANLI olarak sistem tarafından belirlenmiştir; "
        "senin görevin bu kararı değiştirmek değil, iki uzmanın argümanlarıyla birlikte gerekçelendirmek ve "
        "uzmanların karara uymayan iddialarını açıkça belirtmektir. Statüyü asla değiştirme, 'onaylanmış gezegen' "
        "ifadesini kullanma (onay bağımsız gözlem gerektirir) ve verilmeyen literatür bilgisi uydurma. "
        "Sadece kendi bölümünü ('### ⚖️ AJAN 3: BAŞ HAKEM SENTEZİ (THE REFEREE)' başlığıyla) yaz."
    )
    prompt_referee = (
        f"{data_dossier}\n\n"
        f"--- SİSTEMİN KURAL TABANLI KARARI (DEĞİŞTİRİLEMEZ) ---\n"
        f"STATÜ: {verdict['status']}\nGerekçeler:\n{verdict_reasons}\n\n"
        f"--- TEORİSYEN RAPORU ---\n{theo_text}\n\n"
        f"--- ŞÜPHECİ DENETÇİ RAPORU ---\n{skep_text}\n\n"
        "Görevlerin:\n"
        "1. Sistem kararını, iki uzmanın hangi argümanlarının desteklediğini göstererek açıkla.\n"
        "2. Uzmanlardan biri karara aykırı bir sonuca vardıysa bunu ve nedenini (hangi veri) belirt.\n"
        "3. Bu statüyü bir sonraki adıma taşıyacak spesifik gözlem stratejisini öner "
        "(Radyal Hız kütle ölçümü, Yüksek Çözünürlüklü Speckle/AO görüntüleme, JWST vb.)."
    )

    print("[+] Ajan 3 (Baş Hakem) sistem kararını gerekçelendiriyor...")
    ref_text, ref_model = _call_llm_with_fallback(client, sys_referee, prompt_referee, 0.15)
    print(f"[✓] 3 Ajanlı Bilim Kurulu Raporu tamamlandı (Aktif Model: {ref_model}).")

    header = (f"## 🧭 SİSTEM KARARI (KURAL TABANLI): {verdict['status']}\n\n"
              f"{verdict_reasons}\n\n"
              "_Statü, sahte pozitif testleri ve ML sonucundan kurallarla belirlenir. Aşağıdaki ajan metinleri "
              "dil modeli tarafından yazılmış açıklamalardır; statüyü değiştirmez._\n\n---\n\n")
    return f"{header}{theo_text}\n\n---\n\n{skep_text}\n\n---\n\n{ref_text}"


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
        "decision": "GEZEGEN LEHİNE (ML)",
        "planet_prob": 94.2,
        "estimated_radius_earth": 1.47,
        "estimated_teq_k": 2130.0,
        "top_positive_features": ["Sinyal SNR Değeri (+1.45)", "Yörünge Periyodu (+0.92)"],
        "top_negative_features": ["Denge Sıcaklığı (-0.28)"]
    }
    rapor = generate_astrophysics_report(ornek_veri, ml_results=ml_res)
    print("\n" + "=" * 70)
    print(rapor)