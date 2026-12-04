import html
import sys

from display import fmt_measure, to_float, NOT_MEASURED
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def create_interactive_transit_plot(transit_data):
    """
    Görev kontrol temasıyla tam uyumlu, 2 panelli interaktif Plotly grafiği üretir.
    """
    target = transit_data.get("target", "Target")
    t_data = transit_data.get("folded_t")
    f_data = transit_data.get("folded_f")
    t_model = transit_data.get("model_t")
    f_model = transit_data.get("model_f")
    snr_txt = fmt_measure(transit_data.get("snr"), ".1f", "σ")

    if t_data is None or len(t_data) == 0 or t_model is None or len(t_model) == 0:
        # Gerçek fotometri yoksa asla yapay veri üretme: boş grafik + açıklama göster
        fig = go.Figure()
        fig.add_annotation(
            text=f"{target}: Gösterilecek veri yok (faz katlanmış fotometri bulunamadı veya önbellekte saklanmamış).",
            showarrow=False, x=0.5, y=0.5, xref="paper", yref="paper", font=dict(size=15, color="#E2E8F0"),
        )
        fig.update_layout(template="plotly_dark", paper_bgcolor="#070B14", plot_bgcolor="#0B1120", height=300,
                          xaxis=dict(visible=False), yaxis=dict(visible=False))
        return fig
    else:
        t_data = np.asarray(t_data, dtype=float)
        f_data = np.asarray(f_data, dtype=float)
        t_model = np.asarray(t_model, dtype=float)
        f_model = np.asarray(f_model, dtype=float)

    fig = make_subplots(
        rows=2, cols=1,
        subplot_titles=(
            f"🪐 {target} // Faz Katlanmış Işık Eğrisi & 4D Limb-Darkened MCMC Modeli (SNR: {snr_txt})",
            "📉 Rezidüel Analizi (Gözlem - Model [ppt])"
        ),
        row_heights=[0.72, 0.28],
        vertical_spacing=0.13
    )

    fig.add_trace(
        go.Scatter(
            x=t_data,
            y=f_data,
            mode='markers',
            marker=dict(size=4.5, color='#F43F5E', opacity=0.55),
            name='Teleskop Fotometrisi',
            hovertemplate='<b>Faz:</b> %{x:.4f} Gün<br><b>Normalize Akı:</b> %{y:.6f}<extra></extra>'
        ),
        row=1, col=1
    )

    fig.add_trace(
        go.Scatter(
            x=t_model,
            y=f_model,
            mode='lines',
            line=dict(color='#38BDF8', width=3.2),
            name='Limb-Darkened MCMC Modeli',
            hovertemplate='<b>Model Faz:</b> %{x:.4f} Gün<br><b>Model Akı:</b> %{y:.6f}<extra></extra>'
        ),
        row=1, col=1
    )

    interp_model = np.interp(t_data, t_model, f_model)
    residuals = (f_data - interp_model) * 1000.0  # ppt

    fig.add_trace(
        go.Scatter(
            x=t_data,
            y=residuals,
            mode='markers',
            marker=dict(size=3.5, color='#818CF8', opacity=0.65),
            name='Rezidüel (O-C)',
            hovertemplate='<b>Faz:</b> %{x:.4f} Gün<br><b>Sapma:</b> %{y:.3f} ppt<extra></extra>'
        ),
        row=2, col=1
    )
    fig.add_hline(y=0, line_dash="dash", line_color="#64748B", row=2, col=1)

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#070B14",
        plot_bgcolor="#0B1120",
        font=dict(family="Inter, sans-serif", color="#E2E8F0"),
        height=500,
        margin=dict(l=50, r=30, t=55, b=45),
        legend=dict(orientation="h", yanchor="bottom", y=1.03, xanchor="right", x=1),
        hovermode="closest"
    )

    fig.update_xaxes(title_text="Yörünge Fazı (Gün)", row=2, col=1, gridcolor="#1E293B", zerolinecolor="#334155")
    fig.update_xaxes(gridcolor="#1E293B", zerolinecolor="#334155", row=1, col=1)
    fig.update_yaxes(title_text="Normalize Akı", row=1, col=1, gridcolor="#1E293B")
    fig.update_yaxes(title_text="O - C (ppt)", row=2, col=1, gridcolor="#1E293B")

    return fig


def create_3d_orbit_viewer(transit_data, stellar_data):
    """
    Canlı fotometrik akı ölçer (Live Flux Telemetry) içeren 3D yörünge ve transit simülatörü.
    """
    target = transit_data.get("target", "Hedef")
    required = {"period_days": "yörünge periyodu", "inclination_deg": "eğim açısı",
                "impact_param_b": "etki parametresi", "transit_depth_percent": "geçiş derinliği",
                "semi_major_axis_au": "yarı-büyük eksen"}
    missing = [label for key, label in required.items() if to_float(transit_data.get(key)) is None]
    if missing:
        # Eksik ölçümü uydurma değerle simüle etme: "veri yok" notu göster
        note = html.escape(f"{target}: 3D yörünge simülasyonu için veri yok (ölçülmedi: {', '.join(missing)}).")
        return ('<div style="padding:18px; border-radius:12px; background:#0F172A; color:#E2E8F0; '
                f'border:1px solid rgba(56,189,248,0.22); font-family:monospace;">{note}</div>')

    period = float(transit_data["period_days"])
    inc = float(transit_data["inclination_deg"])
    impact_b = float(transit_data["impact_param_b"])
    depth_pct = float(transit_data["transit_depth_percent"])
    rp_rs = to_float(transit_data.get("rp_rs_ratio"))
    if rp_rs is None:
        rp_rs = float(np.sqrt(max(1e-5, depth_pct / 100.0)))

    teff_val = to_float(stellar_data.get("teff_k"))
    r_star_val = to_float(stellar_data.get("radius_srad"))
    # Yıldız ölçülmediyse yalnızca çizim ölçeği nötr tutulur; ekranda "ölçülmedi" yazar
    r_star = r_star_val if r_star_val is not None else 1.0
    teff = teff_val if teff_val is not None else 0.0
    assumed = " (varsayım)" if stellar_data.get("is_fallback") else ""
    star_hud = (f"{fmt_measure(teff_val, '.0f', ' K')} ({fmt_measure(r_star_val, '.2f', ' R☉')}){assumed}")
    a_au = float(transit_data["semi_major_axis_au"])
    scale_h_txt = fmt_measure(transit_data.get("scale_height_km"), ".1f", " km")
    jwst_status = html.escape(str(transit_data.get("jwst_status") or NOT_MEASURED))

    if teff_val is None:
        star_color = "#94A3B8"
        star_glow = "rgba(148, 163, 184, 0.55)"
    elif teff >= 7000:
        star_color = "#93C5FD"
        star_glow = "rgba(147, 197, 253, 0.65)"
    elif teff >= 5500:
        star_color = "#FDE047"
        star_glow = "rgba(253, 224, 71, 0.65)"
    elif teff >= 4000:
        star_color = "#FB923C"
        star_glow = "rgba(251, 146, 60, 0.65)"
    else:
        star_color = "#EF4444"
        star_glow = "rgba(239, 68, 68, 0.65)"

    raw_page = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ background: transparent; font-family: 'Inter', system-ui, -apple-system, sans-serif; color: #F1F5F9; }}
  .container {{
    background: linear-gradient(145deg, #070B14 0%, #0F172A 100%);
    border-radius: 12px;
    padding: 14px 16px;
    border: 1px solid rgba(56, 189, 248, 0.22);
    box-shadow: 0 10px 25px rgba(0, 0, 0, 0.6);
  }}
  .header {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; flex-wrap: wrap; gap: 8px; }}
  .title {{ color: #38BDF8; font-size: 14.5px; font-weight: 700; letter-spacing: 0.2px; }}
  .subtitle {{ margin-top: 2px; color: #94A3B8; font-size: 11.5px; font-family: monospace; }}
  .btn-group {{ display: flex; gap: 6px; }}
  button {{
    padding: 5px 12px;
    border-radius: 6px;
    cursor: pointer;
    font-size: 11px;
    font-weight: 600;
    border: 1px solid rgba(56, 189, 248, 0.3);
    transition: all 0.15s;
  }}
  .play-btn {{ background: #0284C7; color: white; }}
  .play-btn:hover {{ background: #0369A1; }}
  .reset-btn {{ background: #1E293B; color: #E2E8F0; }}
  .reset-btn:hover {{ background: #334155; }}
  .viewport {{
    position: relative;
    width: 100%;
    height: 275px;
    background: radial-gradient(circle at center, #0B1325 0%, #03060C 100%);
    border-radius: 8px;
    overflow: hidden;
    border: 1px solid #1E293B;
  }}
  canvas {{ width: 100%; height: 100%; display: block; }}
  .hud {{
    position: absolute;
    bottom: 10px;
    left: 10px;
    background: rgba(9, 13, 24, 0.88);
    backdrop-filter: blur(6px);
    padding: 8px 12px;
    border-radius: 8px;
    border: 1px solid rgba(56, 189, 248, 0.25);
    font-size: 11px;
    line-height: 1.5;
    font-family: monospace;
  }}
  .flux-box {{
    position: absolute;
    top: 10px;
    right: 10px;
    background: rgba(9, 13, 24, 0.88);
    padding: 7px 11px;
    border-radius: 8px;
    font-size: 11px;
    font-family: monospace;
    color: #E2E8F0;
    border: 1px solid rgba(56, 189, 248, 0.25);
    min-width: 185px;
  }}
  .flux-bar-bg {{
    width: 100%;
    height: 6px;
    background: #1E293B;
    border-radius: 4px;
    margin-top: 5px;
    overflow: hidden;
  }}
  .flux-bar-fill {{
    height: 100%;
    width: 100%;
    background: #10B981;
    transition: width 0.08s ease, background 0.15s ease;
  }}
</style>
</head>
<body>
<div class="container">
  <div class="header">
    <div>
      <div class="title">🪐 3D YÖRÜNGE & TRANSİT TELEMETRİ SİMÜLATÖRÜ // {target}</div>
      <div class="subtitle">P = {period:.4f} d | i = {inc:.2f}° | b = {impact_b:.2f} | a = {a_au:.4f} AU | Rp/R* = {rp_rs:.4f}</div>
    </div>
    <div class="btn-group">
      <button class="play-btn" onclick="toggleSim()">⏯ Durdur / Başlat</button>
      <button class="reset-btn" onclick="resetSim()">🎯 Transit Anına Git</button>
    </div>
  </div>

  <div class="viewport">
    <canvas id="orbit_canvas" width="820" height="275"></canvas>

    <div class="hud">
      <div><span style="color: #94A3B8;">YILDIZ:</span> <b style="color: {star_color};">{star_hud}</b></div>
      <div><span style="color: #94A3B8;">DURUM :</span> <b id="hud_status" style="color: #10B981;">🟢 YÖRÜNGEDE</b></div>
      <div><span style="color: #94A3B8;">JWST  :</span> <b style="color: #38BDF8;">{jwst_status} (H={scale_h_txt})</b></div>
    </div>

    <div class="flux-box">
      <div style="display:flex; justify-content:space-between;">
        <span style="color:#94A3B8;">ANLIK AKI:</span>
        <b id="flux_val" style="color:#10B981;">1.00000</b>
      </div>
      <div class="flux-bar-bg">
        <div id="flux_bar" class="flux-bar-fill"></div>
      </div>
    </div>
  </div>
</div>

<script>
  const canvas = document.getElementById('orbit_canvas');
  const ctx = canvas.getContext('2d');

  let animationRunning = true;
  let angle = 0;
  const impactB = {impact_b};
  const rpRsRatio = {rp_rs};
  const maxDepthPct = {depth_pct};

  const centerX = canvas.width / 2;
  const centerY = canvas.height / 2;
  const starRadius = Math.max(25, Math.min(48, 30 * {r_star}));
  const planetRadius = Math.max(4.5, Math.min(18, starRadius * rpRsRatio * 1.8));

  const orbitRadiusX = 265;
  const orbitRadiusY = Math.max(12, Math.min(95, impactB * starRadius));

  function draw() {{
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    ctx.fillStyle = "rgba(255, 255, 255, 0.35)";
    for (let i = 0; i < 40; i++) {{
      const sx = (Math.sin(i * 97) * 0.5 + 0.5) * canvas.width;
      const sy = (Math.cos(i * 31) * 0.5 + 0.5) * canvas.height;
      ctx.fillRect(sx, sy, 1.3, 1.3);
    }}

    ctx.beginPath();
    ctx.ellipse(centerX, centerY, orbitRadiusX, orbitRadiusY, 0, 0, 2 * Math.PI);
    ctx.strokeStyle = "rgba(56, 189, 248, 0.25)";
    ctx.lineWidth = 1.4;
    ctx.setLineDash([5, 5]);
    ctx.stroke();
    ctx.setLineDash([]);

    const planetX = centerX + orbitRadiusX * Math.cos(angle);
    const planetY = centerY + orbitRadiusY * Math.sin(angle);
    const isBehind = Math.sin(angle) < 0;

    const distFromCenter = Math.hypot(planetX - centerX, planetY - centerY);
    const isDiskOverlap = distFromCenter < (starRadius + planetRadius);

    const hudStatus = document.getElementById("hud_status");
    const fluxVal = document.getElementById("flux_val");
    const fluxBar = document.getElementById("flux_bar");

    if (!isBehind && isDiskOverlap) {{
      const overlapFactor = Math.max(0, Math.min(1, 1 - (distFromCenter / (starRadius + planetRadius))));
      const curFlux = 1.0 - (maxDepthPct / 100.0) * overlapFactor;
      hudStatus.innerText = "🔴 TRANSİT AKTİF (-%" + (maxDepthPct * overlapFactor).toFixed(3) + ")";
      hudStatus.style.color = "#EF4444";
      fluxVal.innerText = curFlux.toFixed(5);
      fluxVal.style.color = "#EF4444";
      fluxBar.style.width = Math.max(35, 100 - overlapFactor * 45) + "%";
      fluxBar.style.background = "#EF4444";
    }} else if (isBehind && isDiskOverlap) {{
      hudStatus.innerText = "🟡 İKİNCİL TUTULMA (Occultation)";
      hudStatus.style.color = "#F59E0B";
      fluxVal.innerText = "0.99985";
      fluxVal.style.color = "#F59E0B";
      fluxBar.style.width = "95%";
      fluxBar.style.background = "#F59E0B";
    }} else {{
      hudStatus.innerText = "🟢 YÖRÜNGEDE (Baz Akı)";
      hudStatus.style.color = "#10B981";
      fluxVal.innerText = "1.00000";
      fluxVal.style.color = "#10B981";
      fluxBar.style.width = "100%";
      fluxBar.style.background = "#10B981";
    }}

    if (isBehind) {{
      drawPlanet(planetX, planetY, true);
    }}

    const gradient = ctx.createRadialGradient(centerX, centerY, starRadius * 0.2, centerX, centerY, starRadius * 1.9);
    gradient.addColorStop(0, "{star_color}");
    gradient.addColorStop(0.5, "{star_glow}");
    gradient.addColorStop(1, "rgba(0,0,0,0)");

    ctx.beginPath();
    ctx.arc(centerX, centerY, starRadius * 1.9, 0, 2 * Math.PI);
    ctx.fillStyle = gradient;
    ctx.fill();

    ctx.beginPath();
    ctx.arc(centerX, centerY, starRadius, 0, 2 * Math.PI);
    ctx.fillStyle = "{star_color}";
    ctx.shadowColor = "{star_color}";
    ctx.shadowBlur = 22;
    ctx.fill();
    ctx.shadowBlur = 0;

    if (!isBehind) {{
      drawPlanet(planetX, planetY, false);
    }}

    if (animationRunning) {{
      angle += 0.020;
      if (angle > 2 * Math.PI) angle -= 2 * Math.PI;
    }}
    requestAnimationFrame(draw);
  }}

  function drawPlanet(px, py, behind) {{
    ctx.beginPath();
    ctx.arc(px, py, planetRadius, 0, 2 * Math.PI);
    ctx.fillStyle = behind ? "#475569" : "#0EA5E9";
    ctx.shadowColor = "#38BDF8";
    ctx.shadowBlur = behind ? 0 : 10;
    ctx.fill();
    ctx.shadowBlur = 0;

    ctx.beginPath();
    ctx.arc(px, py, planetRadius + 2.2, 0, 2 * Math.PI);
    ctx.strokeStyle = "rgba(56, 189, 248, 0.5)";
    ctx.lineWidth = 1.2;
    ctx.stroke();
  }}

  window.toggleSim = function() {{ animationRunning = !animationRunning; }};
  window.resetSim = function() {{ angle = Math.PI / 2; }};

  draw();
</script>
</body>
</html>"""

    escaped = html.escape(raw_page, quote=True)
    return f'<iframe srcdoc="{escaped}" style="width: 100%; height: 350px; border: none; border-radius: 12px; background: transparent;" loading="lazy"></iframe>'