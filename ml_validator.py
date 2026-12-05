import sys
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import shap

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

BASE_DIR = Path(__file__).resolve().parent
MODEL_FILES = {
    "physical": ("exoplanet_classifier.pkl", "feature_names.pkl", "feature_medians.pkl"),
    "legacy": ("exoplanet_classifier_legacy.pkl", "feature_names_legacy.pkl", "feature_medians_legacy.pkl"),
}
_CACHE = {}


def _load_model(name):
    """Modeli (ve kendi SHAP açıklayıcısını) tembel yükler, önbelleğe alır."""
    if name not in MODEL_FILES:
        raise ValueError(f"Bilinmeyen model: {name!r} (geçerli: {sorted(MODEL_FILES)})")
    if name not in _CACHE:
        mp, fp, dp = (BASE_DIR / f for f in MODEL_FILES[name])
        if not mp.exists() or not fp.exists():
            raise FileNotFoundError(f"Model veya öznitelik dosyaları eksik! ({mp}, {fp})")
        mdl = joblib.load(mp)
        _CACHE[name] = (mdl, joblib.load(fp), joblib.load(dp) if dp.exists() else {}, shap.TreeExplainer(mdl))
    return _CACHE[name]


FEATURE_DESCRIPTIONS = {
    'koi_period': 'Yörünge Periyodu (Gün)',
    'koi_duration': 'Geçiş Süresi (Saat)',
    'koi_depth': 'Geçiş Derinliği (ppm)',
    'koi_prad': 'Gezegen Yarıçapı (R_Dünya)',
    'koi_teq': 'Denge Sıcaklığı (K)',
    'koi_insol': 'Yıldız Akısı (Güneş = 1)',
    'koi_model_snr': 'Sinyal SNR Değeri',
    'koi_steff': 'Yıldız Sıcaklığı (K)',
    'koi_slogg': 'Yıldız Yerçekimi (log g)',
    'koi_srad': 'Yıldız Yarıçapı (R_Güneş)'
}


def evaluate_exoplanet_signal(transit_data, stellar_data, output_dir=None, model: str = "physical"):
    """
    Sinyal işleme ve NASA Exoplanet katalog verilerini birleştirerek
    XGBoost modelinden ötegezegen doğrulama olasılık skoru üretir ve
    SHAP (Açıklanabilir Yapay Zeka - XAI) analiz grafiğini kaydeder.
    """
    clf, feature_names, feature_medians, explainer = _load_model(model)
    period = float(transit_data.get("period_days", 1.0))
    duration = float(transit_data.get("transit_duration_hours", 2.0))
    depth_percent = float(transit_data.get("transit_depth_percent", 0.01))
    depth_ppm = depth_percent * 10000.0  # Yüzdeyi ppm'e çevir

    # Yıldız parametreleri
    r_star = float(stellar_data.get("radius_srad") or 1.0)
    teff = float(stellar_data.get("teff_k") or 5778.0)
    logg = float(stellar_data.get("logg") or 4.44)
    m_star = float(
        stellar_data.get("mass_smass") or np.clip((10.0 ** (logg - 4.437)) * (r_star ** 2), 0.08, 10.0)
    )

    # Gezegen yarıçapı tahmini (Dünya yarıçapı cinsinden):
    # Eğer MCMC'den doğrudan limb-darkening düzeltmeli rp_rs_ratio geldiyse onu kullan
    rp_rs = transit_data.get("rp_rs_ratio")
    if rp_rs is not None and float(rp_rs) > 0:
        r_planet_earth = float(rp_rs) * (r_star * 109.076)
    else:
        r_planet_earth = np.sqrt(max(0.0, depth_percent) / 100.0) * (r_star * 109.076)

    # Kepler 3. Yasası ile yıldız kütlesini içeren yarı-büyük eksen (AU)
    a_au = float(transit_data.get("semi_major_axis_au") or 0.0)
    if a_au <= 0:
        a_au = float((m_star * ((period / 365.25) ** 2)) ** (1.0 / 3.0)) if period > 0 else 0.05

    # Denge sıcaklığı (Albedo = 0, tam ısı dağılımı f = 1/4: NASA KOI standardı)
    t_eq = teff * np.sqrt((r_star * 0.00465047) / (2.0 * a_au)) if a_au > 0 else 1000.0
    insol = (r_star ** 2) * ((teff / 5778.0) ** 4) / (a_au ** 2) if a_au > 0 else 1.0

    # Dinamik SNR
    provided_snr = transit_data.get("snr")
    if provided_snr is not None and np.isfinite(provided_snr) and provided_snr > 0:
        model_snr = float(provided_snr)
    else:
        model_snr = max(5.0, min(120.0, float(depth_ppm / 70.0)))

    features = {
        'koi_period': period,
        'koi_duration': duration,
        'koi_depth': depth_ppm,
        'koi_prad': r_planet_earth,
        'koi_teq': t_eq,
        'koi_insol': insol,
        'koi_model_snr': model_snr,
        'koi_steff': teff,
        'koi_slogg': logg,
        'koi_srad': r_star
    }

    # NaN / Inf koruması (Eğitim medyanları ile doldur)
    for k, v in features.items():
        if v is None or not np.isfinite(v):
            features[k] = float(feature_medians.get(k, 1.0))

    input_df = pd.DataFrame([features])[feature_names]

    # Model tahmini
    prob_confirmed = float(clf.predict_proba(input_df)[0][1])
    prob_false_positive = 1.0 - prob_confirmed

    # Sınıflandırıcı bir olasılık verir; tek başına gezegen onayı değildir
    decision = "GEZEGEN LEHİNE (ML)" if prob_confirmed >= 0.50 else "SAHTE POZİTİF LEHİNE (ML)"

    # SHAP (Explainable AI - XAI) Katkı Analizi & Görselleştirme
    shap_plot_path = None
    top_pos_features = []
    top_neg_features = []
    raw_impacts = []  # arayüz için ham SHAP listesi (model özellik sırasıyla)

    try:
        sv = explainer(input_df)
        shap_vals = sv.values[0]
        # Eğer çok boyutlu dönerse pozitif sınıfı (index 1) seç
        if np.ndim(shap_vals) > 1:
            shap_vals = shap_vals[:, 1]

        feature_impacts = []
        for feat, val, s_val in zip(feature_names, input_df.iloc[0], shap_vals):
            desc = FEATURE_DESCRIPTIONS.get(feat, feat)
            feature_impacts.append({
                "feature": feat,
                "desc": desc,
                "value": float(val),
                "shap": float(s_val)
            })

        raw_impacts = [{"feature": f["feature"], "value": f["value"], "shap": f["shap"]}
                       for f in feature_impacts]
        feature_impacts.sort(key=lambda x: x["shap"], reverse=True)
        top_pos = [f for f in feature_impacts if f["shap"] > 0][:3]
        top_neg = [f for f in feature_impacts if f["shap"] < 0][-3:]

        top_pos_features = [f"{x['desc']} (+{x['shap']:.2f})" for x in top_pos]
        top_neg_features = [f"{x['desc']} ({x['shap']:.2f})" for x in top_neg]

        if output_dir:
            out_path = Path(output_dir)
            out_path.mkdir(parents=True, exist_ok=True)
            shap_plot_path = str(out_path / "shap_explanation.png")

            sorted_impacts = sorted(feature_impacts, key=lambda x: abs(x["shap"]))
            labels = [f"{x['desc']}\n({x['value']:.2f})" for x in sorted_impacts]
            values = [x["shap"] for x in sorted_impacts]
            colors = ["#10B981" if v >= 0 else "#EF4444" for v in values]

            fig, ax = plt.subplots(figsize=(9, 6))
            ax.barh(labels, values, color=colors, alpha=0.85)
            ax.axvline(0, color="gray", linestyle="--", linewidth=0.8)
            ax.set_xlabel("SHAP Değeri (Log-Odds Katkısı: Yeşil = Gezegen Lehine, Kırmızı = Aleyhine)")
            ax.set_title(
                f"AstrAI Açıklanabilir Yapay Zeka (SHAP XAI) Analizi\n"
                f"Karar: {decision} (%{prob_confirmed * 100:.1f})",
                fontsize=11, fontweight="bold"
            )
            plt.tight_layout()
            fig.savefig(shap_plot_path, dpi=130)
            plt.close(fig)

    except Exception as e:
        print(f"[!] SHAP analizi uyarısı: {e}")

    return {
        "decision": decision,
        "planet_prob": round(prob_confirmed * 100, 2),
        "false_positive_prob": round(prob_false_positive * 100, 2),
        "estimated_radius_earth": round(float(r_planet_earth), 2),
        "estimated_teq_k": round(float(t_eq), 1),
        "snr_used": round(model_snr, 1),
        "is_stellar_fallback": bool(stellar_data.get("is_fallback", False)),
        "shap_plot_path": shap_plot_path,
        "top_positive_features": top_pos_features,
        "top_negative_features": top_neg_features,
        "feature_impacts": raw_impacts
    }


if __name__ == "__main__":
    t_data = {
        "period_days": 0.8373,
        "transit_depth_percent": 0.0152,
        "rp_rs_ratio": 0.0125,
        "transit_duration_hours": 1.92,
        "snr": 42.5
    }
    s_data = {"radius_srad": 1.065, "teff_k": 5627.0, "logg": 4.34, "mass_smass": 0.91}
    res = evaluate_exoplanet_signal(t_data, s_data, output_dir="observations/test_shap")
    print(res)
    if Path("observations/test_shap").exists():
        import shutil
        shutil.rmtree("observations/test_shap")