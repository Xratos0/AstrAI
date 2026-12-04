import json
import os
import sys
import traceback
from pathlib import Path
import numpy as np
import pandas as pd
import gradio as gr
from transit_analyzer import analyze_target
from astro_agent import generate_astrophysics_report
from catalog_engine import get_stellar_parameters, normalize_target_name
from ml_validator import evaluate_exoplanet_signal
from survey_engine import run_blind_survey
from paper_generator import generate_pdf_report
from visualizer import create_interactive_transit_plot, create_3d_orbit_viewer
from vetting import decide
from display import fmt_measure, to_float

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# -------------------------------------------------------------------------
# ÖZEL GÖREV KONTROL MERKEZİ (DEEP-SPACE GLASSMORPHISM) CSS TASARIMI
# -------------------------------------------------------------------------
CUSTOM_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;600;700&display=swap');

:root, .dark {
    --body-background-fill: #050811 !important;
    --background-fill-primary: #0B1120 !important;
    --background-fill-secondary: #0F172A !important;
    --border-color-primary: rgba(56, 189, 248, 0.18) !important;
    --block-background-fill: rgba(15, 23, 42, 0.75) !important;
    --block-border-color: rgba(56, 189, 248, 0.16) !important;
    --body-text-color: #F1F5F9 !important;
    --body-text-color-subdued: #94A3B8 !important;
}

.gradio-container {
    font-family: 'Inter', system-ui, -apple-system, sans-serif !important;
    background: radial-gradient(circle at 15% 10%, rgba(14, 165, 233, 0.09) 0%, transparent 40%),
                radial-gradient(circle at 85% 20%, rgba(99, 102, 241, 0.08) 0%, transparent 45%),
                #050811 !important;
    color: #F1F5F9 !important;
    max-width: 1560px !important;
    margin: 0 auto !important;
}

/* Üst Başlık (Hero Banner) */
.hero-banner {
    background: linear-gradient(135deg, rgba(15, 23, 42, 0.92) 0%, rgba(9, 13, 24, 0.96) 100%);
    border: 1px solid rgba(56, 189, 248, 0.25);
    border-radius: 16px;
    padding: 22px 28px;
    margin-bottom: 18px;
    box-shadow: 0 12px 35px -10px rgba(0, 0, 0, 0.7), inset 0 1px 0 0 rgba(255, 255, 255, 0.08);
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 16px;
}

.hero-title {
    font-size: 26px;
    font-weight: 800;
    letter-spacing: -0.5px;
    background: linear-gradient(90deg, #38BDF8 0%, #818CF8 55%, #C084FC 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    margin: 0 0 6px 0;
}

.hero-subtitle {
    color: #94A3B8;
    font-size: 13.5px;
    margin: 0;
    line-height: 1.5;
}

.status-pills {
    display: flex;
    gap: 10px;
    flex-wrap: wrap;
}

.status-pill {
    background: rgba(15, 23, 42, 0.9);
    border: 1px solid rgba(56, 189, 248, 0.3);
    border-radius: 999px;
    padding: 6px 14px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 11.5px;
    color: #E2E8F0;
    display: flex;
    align-items: center;
    gap: 7px;
}

.dot-online {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: #10B981;
    box-shadow: 0 0 8px #10B981;
}

/* KPI Telemetri Kartları */
.kpi-grid {
    display: grid;
    grid-template-columns: repeat(6, 1fr);
    gap: 12px;
    margin-bottom: 16px;
}

@media (max-width: 1200px) {
    .kpi-grid { grid-template-columns: repeat(3, 1fr); }
}
@media (max-width: 700px) {
    .kpi-grid { grid-template-columns: repeat(2, 1fr); }
}

.kpi-card {
    background: linear-gradient(160deg, rgba(15, 23, 42, 0.88) 0%, rgba(11, 17, 32, 0.95) 100%);
    border: 1px solid rgba(56, 189, 248, 0.2);
    border-radius: 12px;
    padding: 14px 16px;
    box-shadow: 0 4px 18px rgba(0, 0, 0, 0.45);
    transition: transform 0.2s ease, border-color 0.2s ease;
}

.kpi-card:hover {
    transform: translateY(-2px);
    border-color: rgba(56, 189, 248, 0.5);
}

.kpi-label {
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.7px;
    color: #94A3B8;
    font-weight: 600;
    margin-bottom: 6px;
}

.kpi-value {
    font-family: 'JetBrains Mono', monospace;
    font-size: 18px;
    font-weight: 700;
    color: #F8FAFC;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.kpi-sub {
    font-size: 11px;
    color: #64748B;
    margin-top: 4px;
    font-family: 'JetBrains Mono', monospace;
}

/* Birincil Aksiyon Butonu */
button.primary {
    background: linear-gradient(135deg, #0284C7 0%, #4F46E5 100%) !important;
    border: 1px solid rgba(125, 211, 252, 0.4) !important;
    color: #FFFFFF !important;
    font-weight: 700 !important;
    letter-spacing: 0.3px !important;
    border-radius: 10px !important;
    box-shadow: 0 6px 20px -4px rgba(14, 165, 233, 0.55) !important;
    transition: all 0.2s ease !important;
}

button.primary:hover {
    transform: translateY(-1px) !important;
    box-shadow: 0 10px 25px -4px rgba(14, 165, 233, 0.75) !important;
}

/* Sekme ve Blok Düzenlemeleri */
.tab-nav button {
    font-weight: 600 !important;
    font-size: 13.5px !important;
}

.tab-nav button.selected {
    color: #38BDF8 !important;
    border-bottom: 2px solid #38BDF8 !important;
}

.markdown-report-box {
    background: rgba(11, 17, 32, 0.85) !important;
    border: 1px solid rgba(56, 189, 248, 0.2) !important;
    border-radius: 12px !important;
    padding: 18px !important;
    max-height: 760px;
    overflow-y: auto;
}
"""

HERO_HTML = """
<div class="hero-banner">
  <div>
    <div class="hero-title">🪐 AstrAI // OTONOM ÖTEGEZEGEN TELEMETRİ & KEŞİF LABORATUVARI</div>
    <p class="hero-subtitle">
      NASA Kepler & TESS Fotometrisi • 4D Limb-Darkened Bayesian MCMC • XGBoost (%97.44 AUC) + SHAP XAI • Paralel 3-Ajanlı Bilim Kurulu
    </p>
  </div>
  <div class="status-pills">
    <div class="status-pill"><span class="dot-online"></span> MAST & TAP API: AKTİF</div>
    <div class="status-pill">🧠 XGBoost GroupSplit: %97.44 AUC</div>
    <div class="status-pill">⚖️ Gemini 3-Ajan: PARALEL MOD</div>
  </div>
</div>
"""


VERDICT_COLORS = {
    "BİLİNEN GEZEGEN": "#38BDF8", "KUVVETLİ ADAY": "#10B981", "ADAY": "#F59E0B",
    "SAHTE POZİTİF ŞÜPHESİ": "#F97316", "SAHTE POZİTİF": "#EF4444", "SİNYAL YOK": "#64748B",
}


def _build_kpi_banner(transit_data=None, stellar_data=None, ml_results=None, verdict=None):
    """Üst kısımdaki 6'lı dijital görev kontrol telemetri kartlarını üretir."""
    if not transit_data or not ml_results:
        return """
        <div class="kpi-grid">
          <div class="kpi-card"><div class="kpi-label">HEDEF SİSTEM</div><div class="kpi-value" style="color:#38BDF8;">BEKLENİYOR</div><div class="kpi-sub">Analiz başlatın</div></div>
          <div class="kpi-card"><div class="kpi-label">ML DOĞRULAMA</div><div class="kpi-value">-- %</div><div class="kpi-sub">XGBoost + SHAP</div></div>
          <div class="kpi-card"><div class="kpi-label">GEZEGEN YARIÇAPI</div><div class="kpi-value">-- R⊕</div><div class="kpi-sub">Teq: -- K</div></div>
          <div class="kpi-card"><div class="kpi-label">YÖRÜNGE PERİYODU</div><div class="kpi-value">-- Gün</div><div class="kpi-sub">a: -- AU | i: --°</div></div>
          <div class="kpi-card"><div class="kpi-label">SİNYAL GÜCÜ (SNR)</div><div class="kpi-value">--</div><div class="kpi-sub">Derinlik: -- %</div></div>
          <div class="kpi-card"><div class="kpi-label">JWST ATMOSFER</div><div class="kpi-value">-- ppm</div><div class="kpi-sub">Ölçek Yük.: -- km</div></div>
        </div>
        """

    target = transit_data.get("target", "N/A")
    mission = transit_data.get("mission", "NASA")
    stellar = stellar_data or {}
    star_assumed = " (varsayım)" if stellar.get("is_fallback") else ""
    star_txt = (f"{fmt_measure(stellar.get('teff_k'), '.0f', ' K')} | "
                f"{fmt_measure(stellar.get('radius_srad'), '.2f', ' R☉')}{star_assumed}")

    prob = ml_results.get("planet_prob")
    if verdict is None:
        verdict = decide(transit_data, ml_results, known_planets=(stellar_data or {}).get("known_planets"))
    verdict_badge = verdict["status"]
    prob_txt = "ölçülmedi" if to_float(prob) is None else f"%{float(prob):.1f}"
    verdict_color = VERDICT_COLORS.get(verdict_badge, "#94A3B8")

    r_earth = fmt_measure(ml_results.get("estimated_radius_earth"), ".2f")
    teq_k = fmt_measure(ml_results.get("estimated_teq_k"), ".0f")
    period = fmt_measure(transit_data.get("period_days"), ".5f")
    a_au = fmt_measure(transit_data.get("semi_major_axis_au"), ".4f")
    inc_raw = transit_data.get("inclination_deg")
    inc = fmt_measure(inc_raw, ".2f")
    inc_err = transit_data.get("inclination_deg_err")
    inc_err_txt = (f" (+{inc_err[1]:.2f}/−{inc_err[0]:.2f})"
                   if to_float(inc_raw) is not None and inc_err and len(inc_err) == 2 else "")
    b_val = transit_data.get("impact_param_b")
    b_err = transit_data.get("impact_param_b_err")
    b_txt = ""
    if to_float(b_val) is not None:
        b_txt = f" | b = {b_val}"
        if b_err and len(b_err) == 2:
            b_txt += f" (+{b_err[1]:.2f}/−{b_err[0]:.2f})"
    snr = fmt_measure(transit_data.get("snr"), ".1f")
    depth = fmt_measure(transit_data.get("transit_depth_percent"), ".4f")
    atm_ppm = fmt_measure(transit_data.get("atm_signal_ppm"), ".1f")
    scale_h = fmt_measure(transit_data.get("scale_height_km"), ".1f")
    jwst_ok = "UYGUN" in str(transit_data.get("jwst_status", ""))
    jwst_color = "#38BDF8" if jwst_ok else "#F59E0B"

    return f"""
    <div class="kpi-grid">
      <div class="kpi-card" style="border-left: 3px solid #38BDF8;">
        <div class="kpi-label">HEDEF SİSTEM ({mission})</div>
        <div class="kpi-value" style="color:#38BDF8;">{target}</div>
        <div class="kpi-sub">Yıldız: {star_txt}</div>
      </div>
      <div class="kpi-card" style="border-left: 3px solid {verdict_color};">
        <div class="kpi-label">STATÜ · ML GEZEGEN OLASILIĞI</div>
        <div class="kpi-value" style="color:{verdict_color};">{prob_txt}</div>
        <div class="kpi-sub">{verdict_badge}</div>
      </div>
      <div class="kpi-card" style="border-left: 3px solid #A855F7;">
        <div class="kpi-label">GEZEGEN YARIÇAPI</div>
        <div class="kpi-value">{r_earth} R⊕</div>
        <div class="kpi-sub">Denge Sıc.: {teq_k} K</div>
      </div>
      <div class="kpi-card" style="border-left: 3px solid #6366F1;">
        <div class="kpi-label">YÖRÜNGE PERİYODU</div>
        <div class="kpi-value">{period} Gün</div>
        <div class="kpi-sub">a = {a_au} AU | i = {inc}°{inc_err_txt}{b_txt}</div>
      </div>
      <div class="kpi-card" style="border-left: 3px solid #10B981;">
        <div class="kpi-label">TRANSİT SİNYAL (SNR)</div>
        <div class="kpi-value">{snr} σ</div>
        <div class="kpi-sub">Derinlik: %{depth}</div>
      </div>
      <div class="kpi-card" style="border-left: 3px solid {jwst_color};">
        <div class="kpi-label">JWST SPEKTROSKOPİ</div>
        <div class="kpi-value" style="color:{jwst_color};">{atm_ppm} ppm</div>
        <div class="kpi-sub">Ölçek Yük. H = {scale_h} km</div>
      </div>
    </div>
    """


# Önbellek biçim sürümü: analiz mantığı değiştiğinde artırılır; eski sürümlü önbellek yeniden hesaplanır
CACHE_SCHEMA = 2


def _load_valid_cache(cache_file):
    try:
        with open(cache_file, "r", encoding="utf-8") as f:
            bundle = json.load(f)
    except (OSError, ValueError):
        return None
    if bundle.get("schema") != CACHE_SCHEMA or not bundle.get("verdict"):
        print(f"[!] '{cache_file}' eski analiz sürümüne ait; hedef yeniden analiz edilecek.")
        return None
    return bundle


def _save_session_cache(cache_file, transit_data, stellar_data, ml_results, verdict=None):
    serializable_transit = {}
    for k, v in transit_data.items():
        if isinstance(v, np.ndarray):
            serializable_transit[k] = v.tolist()
        else:
            serializable_transit[k] = v

    payload = {
        "schema": CACHE_SCHEMA,
        "transit_data": serializable_transit,
        "stellar_data": stellar_data,
        "ml_results": ml_results,
        "verdict": verdict,
    }
    with open(cache_file, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)


def run_astrai_pipeline(target_name, force_refresh):
    if not target_name or target_name.strip() == "":
        return _build_kpi_banner(), None, None, None, None, None, None, "⚠️ Hedef adı boş olamaz."

    clean_target = normalize_target_name(target_name)
    output_dir = Path("observations") / clean_target
    output_dir.mkdir(parents=True, exist_ok=True)

    plot_path = output_dir / "transit_plot.png"
    corner_path = output_dir / "corner_plot.png"
    shap_path = output_dir / "shap_explanation.png"
    report_path = output_dir / "full_report.md"
    pdf_path = output_dir / "AstrAI_Research_Note.pdf"
    session_cache_path = output_dir / "cached_session.json"

    # Önbellek Kontrolü (yalnızca güncel şema sürümündeki kayıtlar kullanılır)
    cached_bundle = None
    if (
        not force_refresh
        and plot_path.exists()
        and corner_path.exists()
        and report_path.exists()
        and pdf_path.exists()
        and session_cache_path.exists()
    ):
        cached_bundle = _load_valid_cache(session_cache_path)
    if cached_bundle is not None:
        print(f"\n[⚡ ÖNBELLEK AKTİF] '{clean_target}' arşivi gerçek telemetriyle yükleniyor...")
        with open(report_path, "r", encoding="utf-8") as f:
            cached_report = f.read()
        c_transit = cached_bundle.get("transit_data", {})
        c_stellar = cached_bundle.get("stellar_data", {})
        c_ml = cached_bundle.get("ml_results", {})

        kpi_html = _build_kpi_banner(c_transit, c_stellar, c_ml, cached_bundle.get("verdict"))
        interactive_fig = create_interactive_transit_plot(c_transit)
        orbit_3d_html = create_3d_orbit_viewer(c_transit, c_stellar)
        shap_display = str(shap_path) if shap_path.exists() else None

        return (
            kpi_html,
            interactive_fig,
            orbit_3d_html,
            str(plot_path),
            str(corner_path),
            shap_display,
            str(pdf_path),
            cached_report
        )

    # Sıfırdan Tam Bilimsel Analiz
    try:
        stellar_data = get_stellar_parameters(clean_target)
        transit_data = analyze_target(clean_target, stellar_data=stellar_data)
        plot_path_str = transit_data["plot_path"]

        if not transit_data.get("detected", True):
            no_signal_report = (
                f"### ⚪ {clean_target}: {transit_data['detection_status']}\n\n"
                f"- **Misyon:** {transit_data.get('mission', '?')}\n"
                f"- **En güçlü aday periyot:** {transit_data.get('best_candidate_period_days', '-')} gün\n"
                f"- **Gözlenen geçiş sayısı:** {transit_data.get('n_transits', '-')}\n\n"
                "Anlamlı periyodik geçiş bulunmadığı için ML sınıflandırma, Gemini bilim kurulu ve "
                "PDF makale adımları çalıştırılmadı."
            )
            with open(report_path, "w", encoding="utf-8") as f:
                f.write(no_signal_report)
            return _build_kpi_banner(), None, None, plot_path_str, None, None, None, no_signal_report

        corner_path_str = transit_data["corner_path"]

        ml_results = evaluate_exoplanet_signal(transit_data, stellar_data, output_dir=transit_data["output_dir"])
        shap_plot_path = ml_results.get("shap_plot_path")
        verdict = decide(transit_data, ml_results, known_planets=stellar_data.get("known_planets"))

        kpi_html = _build_kpi_banner(transit_data, stellar_data, ml_results, verdict)
        interactive_fig = create_interactive_transit_plot(transit_data)
        orbit_3d_html = create_3d_orbit_viewer(transit_data, stellar_data)

        generated_pdf, _ = generate_pdf_report(
            clean_target, transit_data, stellar_data, ml_results, transit_data["output_dir"], verdict=verdict
        )

        fallback_warning = (
            "\n> ⚠️ **KATALOG UYARISI:** Yıldız ne NASA `pscomppars` ne de TESS Input Catalog'da bulunamadı; "
            "standart Güneş parametreleri (Fallback) kullanıldı. Yarıçap ve sıcaklık değerleri güvenilmezdir.\n"
            if stellar_data.get("is_fallback") else ""
        )
        extra = transit_data.get("additional_signals") or []
        extra_rows = "".join(
            f"| Doğrulanmamış ek sinyal (TCE) {i + 1} | P = {s['period_days']} gün, derinlik {s['depth_ppm']} ppm, SNR {s['snr']}, {s.get('status', 'TCE')} |\n"
            for i, s in enumerate(extra)
        )
        reasons_md = "\n".join(f"- {r}" for r in verdict["reasons"])

        dashboard_summary = f"""
### 🧭 KURAL TABANLI STATÜ: {verdict['status']}
{reasons_md}

### 📄 OTOMATİK RAPOR PAKETİ
- **PDF İnceleme Notu:** `observations/{clean_target}/AstrAI_Research_Note.pdf` *(Sol panelden indirebilirsiniz)*
- **Overleaf AAS LaTeX Kodu:** `observations/{clean_target}/AstrAI_Research_Note.tex`
{fallback_warning}
---
### 🛡️ SAHTE POZİTİF TESTLERİ
| Test Protokolü | Ölçüm Sonucu |
| :--- | :--- |
| **2D CCD Piksel Kayması (Centroid)** | `{transit_data['centroid_status']}` |
| **NASA Tek-Çift Derinlik Testi (Odd-Even)** | `{transit_data.get('odd_even_status', '-')}` |
| **İkincil Tutulma (Faz 0.5)** | `{transit_data.get('secondary_status', '-')}` |
| **Periyot Düzeltmesi** | `{transit_data.get('period_correction') or 'Yok'}` |
| **SHAP Pozitif Katkılar (Gezegen Lehine)** | `{", ".join(ml_results.get('top_positive_features', [])) or 'N/A'}` |
| **SHAP Negatif Unsurlar (Zorlayıcı)** | `{", ".join(ml_results.get('top_negative_features', [])) or 'N/A'}` |
{extra_rows}
---
"""
        transit_data["ml_decision"] = ml_results["decision"]
        transit_data["ml_confidence"] = ml_results["planet_prob"]
        report_text = generate_astrophysics_report(transit_data, ml_results=ml_results, stellar_data=stellar_data,
                                                   verdict=verdict)

        full_report = dashboard_summary + "\n" + report_text
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(full_report)

        _save_session_cache(session_cache_path, transit_data, stellar_data, ml_results, verdict)

        return (
            kpi_html,
            interactive_fig,
            orbit_3d_html,
            plot_path_str,
            corner_path_str,
            shap_plot_path,
            generated_pdf,
            full_report
        )
    except Exception as e:
        err_msg = f"### ❌ SİSTEM HATASI OLUŞTU\n```text\n{str(e)}\n\n{traceback.format_exc()}\n```"
        print(f"[!] {err_msg}")
        return _build_kpi_banner(), None, None, None, None, None, None, err_msg


def execute_batch_survey(targets_str, progress=gr.Progress()):
    if not targets_str:
        return pd.DataFrame()
    target_list = [t.strip() for t in targets_str.split(",") if t.strip()]
    results = run_blind_survey(target_list, progress_callback=progress)
    return pd.DataFrame(results)


# Gradio Karanlık Uzay Teması Yapılandırması
space_theme = gr.themes.Base(
    primary_hue=gr.themes.colors.sky,
    secondary_hue=gr.themes.colors.indigo,
    neutral_hue=gr.themes.colors.slate,
    font=[gr.themes.GoogleFont("Inter"), "system-ui", "sans-serif"],
    font_mono=[gr.themes.GoogleFont("JetBrains Mono"), "monospace"],
).set(
    body_background_fill="#050811",
    block_background_fill="#0B1120",
    block_border_width="1px",
    block_radius="12px",
    button_primary_background_fill="linear-gradient(135deg, #0284C7 0%, #4F46E5 100%)",
    button_primary_text_color="#FFFFFF",
)

with gr.Blocks(theme=space_theme, css=CUSTOM_CSS, title="AstrAI // Görev Kontrol Merkezi") as demo:
    gr.HTML(HERO_HTML)

    with gr.Tabs():
        # =====================================================================
        # SEKME 1: TEKİL DERİN ANALİZ & GÖREV KONTROL MERKEZİ
        # =====================================================================
        with gr.TabItem("🔬 Görev Kontrol & Tekil Derin Analiz"):
            # Üst Dijital Telemetri Kartları (KPI Ribbon)
            kpi_banner_output = gr.HTML(value=_build_kpi_banner())

            with gr.Row():
                # Sol Kontrol & Bilim Kurulu Sütunu
                with gr.Column(scale=4):
                    with gr.Group():
                        target_input = gr.Textbox(
                            label="🎯 Hedef Yıldız / Gezegen Sistemi",
                            value="Kepler-10",
                            placeholder="Örn: Kepler-10, WASP-12, Kepler-7, TOI-700..."
                        )
                        force_refresh_checkbox = gr.Checkbox(
                            label="🔄 Sıfırdan Analiz Et (Önbelleği Yoksay ve MCMC'yi Yeniden Koş)",
                            value=False
                        )
                        analyze_button = gr.Button(
                            "🚀 OTONOM ANALİZİ BAŞLAT & MAKALE ÜRET",
                            variant="primary",
                            size="lg"
                        )

                    gr.Markdown("⚡ **Hızlı Kalibrasyon Hedefleri (Tek Tıkla Seç):**")
                    with gr.Row():
                        btn_k10 = gr.Button("🪨 Kepler-10 (Karasal)", size="sm")
                        btn_k7 = gr.Button("🪐 Kepler-7 (Sıcak Jüpiter)", size="sm")
                        btn_w12 = gr.Button("🔥 WASP-12 (Ultra-Sıcak)", size="sm")
                        btn_k22 = gr.Button("🌊 Kepler-22 (HZ)", size="sm")

                    btn_k10.click(lambda: "Kepler-10", outputs=target_input)
                    btn_k7.click(lambda: "Kepler-7", outputs=target_input)
                    btn_w12.click(lambda: "WASP-12", outputs=target_input)
                    btn_k22.click(lambda: "Kepler-22", outputs=target_input)

                    pdf_download = gr.File(label="📄 Yayına Hazır Akademik Makale (PDF İndir)")

                # Sağ Görsel Telemetri & Simülasyon Sütunu
                with gr.Column(scale=8):
                    with gr.Tabs():
                        with gr.TabItem("🌐 3D Yörünge Telemetrisi & İnteraktif Işık Eğrisi"):
                            output_3d = gr.HTML(label="3D Yörünge Simülatörü")
                            output_interactive = gr.Plot(label="İnteraktif Faz Katlanmış Işık Eğrisi")

                        with gr.TabItem("📐 NASA 3-Panel Fotometri & 4D MCMC Corner Plot"):
                            with gr.Row():
                                output_plot = gr.Image(label="Zaman Serisi + MCMC Fit + 2D CCD Diyafram", type="filepath")
                                output_corner = gr.Image(label="4-Boyutlu Bayesian MCMC Posterior (Corner)", type="filepath")

                        with gr.TabItem("🧠 Açıklanabilir Yapay Zeka (SHAP XAI)"):
                            output_shap = gr.Image(label="XGBoost Karar Mekanizması (SHAP Katkı Analizi)", type="filepath")

            # Alt Tam Genişlik: 3 Ajanlı Bilim Kurulu Münazara Raporu
            gr.Markdown("### 🏛️ Otonom 3-Ajanlı Bilim Kurulu Münazara Tutanağı ve Hakem Konsensüsü")
            output_report = gr.Markdown(
                value="*Analiz başlatıldığında Teorisyen, Şüpheci Denetçi ve Baş Hakem ajanların bilimsel münazarası burada görüntülenecektir.*",
                elem_classes=["markdown-report-box"]
            )

            analyze_button.click(
                fn=run_astrai_pipeline,
                inputs=[target_input, force_refresh_checkbox],
                outputs=[
                    kpi_banner_output,
                    output_interactive,
                    output_3d,
                    output_plot,
                    output_corner,
                    output_shap,
                    pdf_download,
                    output_report
                ]
            )

        # =====================================================================
        # SEKME 2: ÇOKLU HEDEF OTONOM TARAMA ROBOTU (BATCH SURVEY)
        # =====================================================================
        with gr.TabItem("🔭 Çoklu Hedef Otonom Gezegen Avcısı (Batch Survey)"):
            gr.Markdown(
                "### ⚡ Paralel Çoklu Yıldız Tarama ve Keşif Triyaj Motoru\n"
                "Virgülle ayrılmış yıldız listesini paralel iş parçacıklarıyla (ThreadPool) NASA MAST arşivinden indirir, "
                "ana analizle aynı BLS araması ve sahte pozitif testlerini (tek-çift, ikincil tutulma, centroid) çalıştırır; statüyü kural tabanlı karar mantığı belirler (MCMC ve Gemini atlanır)."
            )
            with gr.Row():
                batch_input = gr.Textbox(
                    label="Taranacak Yıldız Listesi (Virgülle ayırın)",
                    value="Kepler-7, Kepler-10, Kepler-8, WASP-12",
                    lines=2,
                    scale=4
                )
                survey_button = gr.Button("⚡ PARALEL TARAMAYI BAŞLAT", variant="primary", scale=1)

            survey_table = gr.Dataframe(
                label="Otonom Keşif ve Triyaj Sonuç Tablosu",
                interactive=False,
                wrap=True
            )

            survey_button.click(
                fn=execute_batch_survey,
                inputs=[batch_input],
                outputs=[survey_table]
            )

def share_enabled():
    """GRADIO_SHARE=true verilmedikçe uygulama sadece yerel ağda açılır (herkese açık tünel yok)."""
    return os.getenv("GRADIO_SHARE", "false").strip().lower() in ("true", "1", "yes")


if __name__ == "__main__":
    demo.launch(share=share_enabled())