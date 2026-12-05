import os
import sys
from datetime import datetime
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from display import fmt_measure, to_float, NOT_MEASURED
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image as RLImage, PageBreak
)

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def _register_unicode_font():
    """Türkçe karakterlerin PDF'te siyah kutu olmaması için sistem TTF fontunu kaydeder."""
    font_candidates = [
        ("ArialUni", "C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
        ("SegoeUI", "C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/segoeuib.ttf"),
        ("DejaVu", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ]
    for fam, reg_path, bold_path in font_candidates:
        if os.path.exists(reg_path):
            try:
                pdfmetrics.registerFont(TTFont(fam, reg_path))
                if os.path.exists(bold_path):
                    pdfmetrics.registerFont(TTFont(f"{fam}-Bold", bold_path))
                else:
                    pdfmetrics.registerFont(TTFont(f"{fam}-Bold", reg_path))
                return fam, f"{fam}-Bold"
            except Exception:
                continue
    return "Helvetica", "Helvetica-Bold"


def _ascii_fallback(text):
    """Eğer TTF font bulunamazsa ve Helvetica kullanılırsa Türkçe karakterleri güvenli dönüştürür."""
    tr_map = str.maketrans("ğĞıİöÖüÜşŞçÇ−", "gGiIoOuUsScC-")
    return str(text).translate(tr_map)


def _err_tex(err):
    """[eksi, artı] -> LaTeX '^{+a}_{-b}'; hata yoksa boş dize (değer uydurulmaz)."""
    if not err or len(err) != 2:
        return ""
    return f"^{{+{err[1]:.2f}}}_{{-{err[0]:.2f}}}"


def _err_txt(err):
    """[eksi, artı] -> ' (+a/−b)'; hata yoksa boş dize."""
    if not err or len(err) != 2:
        return ""
    return f" (+{err[1]:.2f}/−{err[0]:.2f})"


def generate_pdf_report(target_name, transit_data, stellar_data, ml_results, output_dir, verdict=None):
    """
    AAS (aastex631) biçiminde Overleaf LaTeX (.tex) ve ReportLab PDF otomatik inceleme notu üretir.
    Kurum bilgisi yalnızca ASTRAI_AFFILIATION ortam değişkeninden gelir (uydurulmaz).
    """
    verdict = verdict or {"status": "BELİRLENMEDİ", "reasons": []}
    verdict_status = verdict.get("status", "BELİRLENMEDİ")
    verdict_reasons = "; ".join(verdict.get("reasons", [])) or "-"
    affiliation = os.getenv("ASTRAI_AFFILIATION", "").strip()
    affiliation_tex = f"\\affiliation{{{affiliation}}}\n" if affiliation else ""
    secondary_stat = transit_data.get("secondary_status", "N/A")
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    pdf_file = str(out_path / "AstrAI_Research_Note.pdf")
    tex_file = str(out_path / "AstrAI_Research_Note.tex")

    period = transit_data.get("period_days")
    depth = transit_data.get("transit_depth_percent")
    depth_plus = transit_data.get("depth_err_plus")
    depth_minus = transit_data.get("depth_err_minus")
    dur_hr = transit_data.get("transit_duration_hours")
    inc = transit_data.get("inclination_deg")
    impact_b = transit_data.get("impact_param_b")
    # Hata çubuğu yalnızca değer ölçülmüşse yazılır
    b_err = transit_data.get("impact_param_b_err") if to_float(impact_b) is not None else None
    inc_err = transit_data.get("inclination_deg_err") if to_float(inc) is not None else None
    b_tex, b_txt = _err_tex(b_err), _err_txt(b_err)
    inc_tex, inc_txt = _err_tex(inc_err), _err_txt(inc_err)
    snr = transit_data.get("snr")
    a_au = transit_data.get("semi_major_axis_au")
    scale_h = transit_data.get("scale_height_km")
    atm_ppm = transit_data.get("atm_signal_ppm")
    jwst_stat = transit_data.get("jwst_status", "N/A")
    centroid_stat = transit_data.get("centroid_status", NOT_MEASURED)
    odd_even_stat = transit_data.get("odd_even_status", NOT_MEASURED)

    teff = stellar_data.get("teff_k")
    r_star = stellar_data.get("radius_srad")
    m_star = stellar_data.get("mass_smass")
    logg = stellar_data.get("logg")
    is_fallback = bool(stellar_data.get("is_fallback"))

    r_earth = ml_results.get("estimated_radius_earth")
    teq_k = ml_results.get("estimated_teq_k")
    ml_dec = ml_results.get("decision", "DEĞERLENDİRİLMEDİ")
    ml_prob = ml_results.get("planet_prob")

    F = fmt_measure

    def deg(value):
        return fmt_measure(value, ".2f", "°")

    def pct(value, spec):
        return "ölçülmedi" if to_float(value) is None else f"%{format(to_float(value), spec)}"

    def mtex(label, value, spec, err_tex="", unit_tex=""):
        """Ölçülmüşse '$label = değer$' (LaTeX matematik); değilse 'label: ölçülmedi' (metin modu)."""
        if to_float(value) is None:
            return f"${label}$: {NOT_MEASURED}"
        return f"${label} = {format(to_float(value), spec)}{err_tex}{unit_tex}$"

    if to_float(depth) is not None:
        depth_err_tex = ""
        if to_float(depth_plus) is not None and to_float(depth_minus) is not None:
            depth_err_tex = f"^{{+{to_float(depth_plus):.4f}}}_{{-{to_float(depth_minus):.4f}}}"
        depth_abs = rf"$\delta = {to_float(depth):.4f}{depth_err_tex}\%$"
        depth_abs_txt = f"%{to_float(depth):.4f}" + (
            f" (+{to_float(depth_plus):.4f}/-{to_float(depth_minus):.4f})"
            if to_float(depth_plus) is not None and to_float(depth_minus) is not None else "")
        depth_pm = f"%{to_float(depth):.4f}" + (
            f" (±{to_float(depth_plus):.4f})" if to_float(depth_plus) is not None else "")
    else:
        depth_abs = rf"$\delta$: {NOT_MEASURED}"
        depth_pm = NOT_MEASURED
        depth_abs_txt = NOT_MEASURED

    abs_p = mtex("P", period, ".5f", unit_tex=r"\,\mathrm{d}")
    abs_i = mtex("i", inc, ".2f", inc_tex, r"^\circ")
    abs_b = mtex("b", impact_b, ".2f", b_tex)
    abs_rp = mtex("R_p", r_earth, ".2f", unit_tex=r"\,R_\oplus")
    ml_prob_tex = F(ml_prob, ".2f", r"\%")

    stellar_assumed_tex = (
        r"\textbf{Note: the stellar parameters used here are an assumption (solar fallback), not catalog values.} "
        if is_fallback else "")
    stellar_assumed_txt = (
        "<b>UYARI: Yıldız parametreleri varsayımdır (Güneş yedek değerleri); katalogdan alınmamıştır.</b><br/><br/>"
        if is_fallback else "")

    def cell_tex(value, spec, err_tex=""):
        if to_float(value) is None:
            return NOT_MEASURED
        return f"${format(to_float(value), spec)}{err_tex}$"

    if is_fallback:
        stellar_intro = ("The host star parameters below are assumed solar values used because no catalog "
                         "entry was available; they are not measurements.")
    else:
        source = str(stellar_data.get("source", ""))
        if "TESS Input Catalog" in source or "TIC" in source:
            catalog_txt = "the TESS Input Catalog (TIC)"
        elif "NASA Exoplanet Archive" in source:
            catalog_txt = "the NASA Exoplanet Archive composite catalog"
        else:
            catalog_txt = "a stellar catalog"
        stellar_intro = f"The host star parameters retrieved from {catalog_txt} are"
    star_parts = [mtex(r"T_{\mathrm{eff}}", teff, ".0f", unit_tex=r"\,\mathrm{K}"),
                  mtex(r"R_\star", r_star, ".3f", unit_tex=r"\,R_\odot"),
                  mtex(r"M_\star", m_star, ".3f", unit_tex=r"\,M_\odot"),
                  mtex(r"\log g", logg, ".2f")]
    star_tex = ", ".join(star_parts) + "."

    # 1. AAS LaTeX (.tex) Dosyasını Üret
    latex_code = f"""\\documentclass[twocolumn]{{aastex631}}
\\usepackage{{graphicx}}
\\usepackage{{amsmath}}

\\begin{{document}}

\\title{{Automated Transit Search, Bayesian Modeling, and False-Positive Vetting of {target_name}}}
\\author{{AstrAI (automated report -- not peer reviewed)}}
{affiliation_tex}\\date{{{datetime.utcnow().strftime('%B %d, %Y')}}}

\\begin{{abstract}}
We present an automated photometric transit search and vetting report for \\textbf{{{target_name}}}. Utilizing space-based time-series photometry, we perform Box Least Squares (BLS) period searches followed by a stellar-density-constrained limb-darkened Bayesian MCMC fit. We derive an orbital period of {abs_p}, a transit depth of {depth_abs}, an orbital inclination of {abs_i} ({abs_b}), and a planetary radius of {abs_rp}. False-positive tests yield: centroid -- {centroid_stat}; odd-even -- {odd_even_stat}; secondary eclipse -- {secondary_stat}. An XGBoost classifier assigns a planetary probability of {ml_prob_tex} ({ml_dec}). Rule-based vetting status: \\textbf{{{verdict_status}}} ({verdict_reasons}). This automated status is not an independent confirmation.
\\end{{abstract}}

\\section{{Stellar and Planetary Parameters}}
{stellar_intro} {stellar_assumed_tex}{star_tex}

\\begin{{deluxetable}}{{lcc}}[ht!]
\\tablecaption{{Derived System and Planetary Parameters for {target_name}}}
\\tablehead{{\\colhead{{Parameter}} & \\colhead{{Value}} & \\colhead{{Unit}}}}
\\startdata
Orbital Period ($P$) & {F(period, '.5f')} & days \\\\
Semi-Major Axis ($a$) & {F(a_au, '.4f')} & AU \\\\
Transit Depth ($\\delta$) & {F(depth, '.4f')} & \\% \\\\
Transit Duration ($T_{{14}}$) & {F(dur_hr, '.2f')} & hours \\\\
Impact Parameter ($b$) & {cell_tex(impact_b, '.2f', b_tex)} & -- \\\\
Orbital Inclination ($i$) & {cell_tex(inc, '.2f', inc_tex)} & deg \\\\
Planetary Radius ($R_p$) & {F(r_earth, '.2f')} & $R_\\oplus$ \\\\
Equilibrium Temp. ($T_{{\\mathrm{{eq}}}}$) & {F(teq_k, '.0f')} & K \\\\
Transit SNR & {F(snr, '.1f')} & -- \\\\
Atmospheric Scale Height ($H$) & {F(scale_h, '.1f')} & km \\\\
Transmission Signal & {F(atm_ppm, '.1f')} & ppm \\\\
XGBoost Planet Probability & {F(ml_prob, '.2f')} & \\% \\\\
\\enddata
\\end{{deluxetable}}

\\section{{Bayesian MCMC and False-Positive Vetting}}
Figure 1 illustrates the detrended light curve, phase-folded Limb-Darkened MCMC fit, and 2D target pixel aperture. Posterior distributions are shown in Figure 2, while Figure 3 details the SHAP feature attributions.

\\begin{{figure*}}[ht!]
\\centering
\\includegraphics[width=0.85\\textwidth]{{transit_plot.png}}
\\caption{{Top: Detrended photometric time series of {target_name}. Middle: Phase-folded transit light curve with the median Limb-Darkened Bayesian MCMC model. Bottom: 2D CCD target pixel file and photometric aperture mask.}}
\\end{{figure*}}

\\begin{{figure}}[ht!]
\\centering
\\includegraphics[width=0.45\\textwidth]{{corner_plot.png}}
\\caption{{Posterior probability distributions from 32-walker Bayesian MCMC sampling.}}
\\end{{figure}}

\\begin{{figure}}[ht!]
\\centering
\\includegraphics[width=0.45\\textwidth]{{shap_explanation.png}}
\\caption{{SHAP Explainable AI feature contribution analysis for {target_name}.}}
\\end{{figure}}

\\end{{document}}
"""
    with open(tex_file, "w", encoding="utf-8") as f:
        f.write(latex_code)

    # 2. ReportLab Akademik PDF Oluşturma
    font_reg, font_bold = _register_unicode_font()
    use_ascii = (font_reg == "Helvetica")

    def clean_txt(val):
        return _ascii_fallback(val) if use_ascii else str(val)

    doc = SimpleDocTemplate(
        pdf_file,
        pagesize=A4,
        rightMargin=1.8 * cm,
        leftMargin=1.8 * cm,
        topMargin=1.8 * cm,
        bottomMargin=1.8 * cm
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'DocTitle', parent=styles['Heading1'], fontName=font_bold, fontSize=15, leading=19, textColor=colors.HexColor("#0F172A"), spaceAfter=8
    )
    sub_style = ParagraphStyle(
        'DocSub', parent=styles['Normal'], fontName=font_reg, fontSize=9.5, leading=13, textColor=colors.HexColor("#475569"), spaceAfter=12
    )
    h2_style = ParagraphStyle(
        'SectionH2', parent=styles['Heading2'], fontName=font_bold, fontSize=11.5, leading=15, textColor=colors.HexColor("#1E3A8A"), spaceBefore=10, spaceAfter=6
    )
    body_style = ParagraphStyle(
        'BodyTxt', parent=styles['Normal'], fontName=font_reg, fontSize=9.5, leading=14, textColor=colors.HexColor("#1E293B"), spaceAfter=8
    )

    story = []
    story.append(Paragraph(clean_txt(f"AstrAI Otomatik İnceleme Notu: {target_name}"), title_style))
    story.append(Paragraph(
        clean_txt(f"Tarih: {datetime.now().strftime('%Y-%m-%d %H:%M')} | Metodoloji: BLS + yoğunluk kısıtlı "
                  f"Limb-Darkened Bayesian MCMC + XGBoost/SHAP | Hakemli yayın değildir"
                  + (f" | {affiliation}" if affiliation else "")),
        sub_style
    ))

    abstract_text = (
        f"{stellar_assumed_txt}<b>KURAL TABANLI STATÜ: {verdict_status}</b> ({verdict_reasons})<br/><br/>"
        f"<b>ÖZET:</b> Bu otomatik rapor, <b>{target_name}</b> için uzay teleskobu fotometrisinde geçiş araması, "
        f"yıldız yoğunluğu kısıtlı Limb-Darkened Bayesian MCMC uydurması ve sahte pozitif testlerinin sonuçlarını sunar. "
        f"Ölçülen yörünge periyodu P = {F(period, '.5f', ' gün')}, geçiş derinliği {depth_abs_txt}, "
        f"yörünge eğim açısı i = {deg(inc)}{inc_txt} (b = {F(impact_b, '.2f')}{b_txt}) ve türetilen yarıçap Rp = {F(r_earth, '.2f', ' R_Dünya')}'dır. "
        f"XGBoost sınıflandırıcısı gezegen olasılığını <b>{pct(ml_prob, '.1f')}</b> ({ml_dec}) olarak vermiştir. "
        f"Bu statü bağımsız bir onay değildir; onay radyal hız veya istatistiksel doğrulama gerektirir."
    )
    story.append(Paragraph(clean_txt(abstract_text), body_style))

    story.append(Paragraph(clean_txt("1. Astrofiziksel ve Yörünge Parametreleri Tablosu"), h2_style))

    table_data = [
        [clean_txt("Parametre"), clean_txt("Ölçülen / Türetilen Değer"), clean_txt("Fiziksel Birim / Durum")],
        [clean_txt("Hedef Yıldız (Host Star)"), clean_txt(target_name), clean_txt(stellar_data.get("source", "NASA TAP"))],
        [clean_txt("Yıldız Parametreleri (Teff / R* / logg)"), clean_txt(f"{F(teff, '.0f', ' K')} / {F(r_star, '.3f', ' R_Sun')} / {F(logg, '.2f')}"), clean_txt(f"M* = {F(m_star, '.2f', ' M_Sun')}" + (" (VARSAYIM)" if is_fallback else ""))],
        [clean_txt("Yörünge Periyodu (P) & Mesafe (a)"), clean_txt(F(period, '.5f', ' Gün')), clean_txt(F(a_au, '.4f', ' AU'))],
        [clean_txt("Geçiş Derinliği & Süresi (T14)"), clean_txt(depth_pm), clean_txt(f"{F(dur_hr, '.2f', ' Saat')} (SNR: {F(snr, '.1f')})")],
        [clean_txt("Yörünge Eğimi (i) & Etki Param. (b)"), clean_txt(f"{deg(inc)}{inc_txt}"), clean_txt(f"b = {F(impact_b, '.2f')}{b_txt}")],
        [clean_txt("Gezegen Yarıçapı (Rp) & Sıcaklık (Teq)"), clean_txt(F(r_earth, '.2f', ' R_Dünya')), clean_txt(F(teq_k, '.0f', ' K'))],
        [clean_txt("2D CCD Centroid Astrometrisi"), clean_txt(centroid_stat), clean_txt("Astrometrik Vetting")],
        [clean_txt("NASA Tek-Çift Derinlik Testi (Odd-Even)"), clean_txt(odd_even_stat), clean_txt("Çift Yıldız Egzamini")],
        [clean_txt("İkincil Tutulma (Faz 0.5)"), clean_txt(secondary_stat), clean_txt("Çift Yıldız Egzamini")],
        [clean_txt("JWST Ölçek Yüksekliği (H) & Sinyal"), clean_txt(f"H = {F(scale_h, '.1f', ' km')} ({F(atm_ppm, '.1f', ' ppm')})"), clean_txt(jwst_stat)],
        [clean_txt("XGBoost + SHAP XAI"), clean_txt(ml_dec), clean_txt(f"{pct(ml_prob, '.1f')} gezegen olasılığı")],
        [clean_txt("Kural Tabanlı Statü"), clean_txt(verdict_status), clean_txt("vetting.decide")]
    ]

    t_table = Table(table_data, colWidths=[6.2 * cm, 5.8 * cm, 5.2 * cm])
    t_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('FONTNAME', (0, 0), (-1, 0), font_bold),
        ('FONTSIZE', (0, 0), (-1, -1), 8.5),
        ('FONTNAME', (0, 1), (-1, -1), font_reg),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.HexColor("#F8FAFC"), colors.HexColor("#EFF6FF")]),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
    ]))
    story.append(t_table)
    story.append(Spacer(1, 10))

    # Görselleri Ekle
    plot_path = transit_data.get("plot_path")
    if plot_path and os.path.exists(plot_path):
        story.append(Paragraph(clean_txt("2. Fotometrik Işık Eğrisi, MCMC Uydurma ve 2D CCD Analizi"), h2_style))
        story.append(RLImage(plot_path, width=16.5 * cm, height=13.2 * cm))

    story.append(PageBreak())

    corner_path = transit_data.get("corner_path")
    shap_path = ml_results.get("shap_plot_path")

    if corner_path and os.path.exists(corner_path):
        story.append(Paragraph(clean_txt("3. Bayesian MCMC Posterior Dağılımı (Corner Plot)"), h2_style))
        story.append(RLImage(corner_path, width=13.5 * cm, height=11.5 * cm))
        story.append(Spacer(1, 8))

    if shap_path and os.path.exists(shap_path):
        story.append(Paragraph(clean_txt("4. SHAP Açıklanabilir Yapay Zeka (XAI) Karar Analizi"), h2_style))
        story.append(RLImage(shap_path, width=14.5 * cm, height=9.5 * cm))

    doc.build(story)
    print(f"[✓] Akademik PDF ve LaTeX makalesi üretildi -> {pdf_file}")
    return pdf_file, tex_file