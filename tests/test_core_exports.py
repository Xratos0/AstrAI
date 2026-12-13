"""Arayüzün ihtiyaç duyduğu çekirdek dışa aktarımları: hata payları, ikincil tutulma, tam seri, SHAP."""
import numpy as np
import pytest

import transit_analyzer as ta
from synth import make_lc

SUN = {"teff_k": 5778.0, "radius_srad": 1.0, "mass_smass": 1.0, "logg": 4.44, "is_fallback": False}

ESKI_ANAHTARLAR = (
    "target, mission, detected, detection_status, n_transits, odd_even_verdict, secondary_status, "
    "secondary_verdict, period_correction, additional_signals, centroid_shift_arcsec, centroid_sigma, "
    "centroid_offset_arcsec, centroid_z, centroid_method, centroid_error, t0, a_rs, a_rs_prior, ses_mes, "
    "period_days, transit_depth_percent, depth_err_plus, depth_err_minus, rp_rs_ratio, "
    "transit_duration_hours, inclination_deg, impact_param_b, impact_param_b_err, inclination_deg_err, "
    "snr, scale_height_km, atm_signal_ppm, jwst_status, centroid_status, odd_even_status, odd_even_sigma, "
    "semi_major_axis_au, plot_path, corner_path, output_dir, folded_t, folded_f, model_t, model_f"
).split(", ")


@pytest.fixture(scope="module")
def res(tmp_path_factory):
    lc = make_lc(3.0, 0.01, 3.0, noise=3e-3)  # gürültülü: hata payları yuvarlamada sıfıra düşmesin
    return ta.analyze_segments([lc], "Kepler", "SYN", dict(SUN), fast=True,
                               output_dir=tmp_path_factory.mktemp("exp"))


def _iki_pozitif(v):
    return len(v) == 2 and all(isinstance(x, float) and x > 0 for x in v)


def test_analyze_exports_full_series_and_errors(res):
    assert res["detected"]
    assert len(res["lc_t"]) == len(res["lc_f"]) > 1000
    assert _iki_pozitif(res["rp_rs_err"])
    assert _iki_pozitif(res["a_rs_err"])
    assert _iki_pozitif(res["duration_hours_err"])
    assert res["secondary_sigma"] is None or isinstance(res["secondary_sigma"], float)
    assert res["secondary_depth_ppm"] is None or isinstance(res["secondary_depth_ppm"], float)
    assert res["transit_duration_days"] == pytest.approx(res["transit_duration_hours"] / 24, abs=0.005 / 24 + 1e-9)  # saat 2 ondalığa yuvarlı


def test_centroid_verdict_key(res):
    assert res["centroid_verdict"] in {"OK", "SHIFT", "UNTESTED"}


def test_period_correction_info_key(res):
    assert "period_correction_info" in res and res["period_correction_info"] is None


def test_existing_keys_unchanged(res):
    assert set(ESKI_ANAHTARLAR) <= set(res.keys())


def test_no_signal_exports_series(tmp_path):
    rng = np.random.default_rng(1)
    lc = make_lc(3.0, 0.0, 3.0, noise=1e-4, seed=5)
    lc.flux = 1.0 + rng.normal(0.0, 1e-4, len(lc.flux)) * lc.flux.unit
    r = ta.analyze_segments([lc], "Kepler", "SYN", dict(SUN), fast=True, output_dir=tmp_path)
    assert r["detected"] is False
    assert len(r["lc_t"]) > 0 and len(r["lc_t"]) == len(r["lc_f"])


def test_ml_feature_impacts():
    from ml_validator import evaluate_exoplanet_signal, _load_model
    t_data = {"period_days": 0.8373, "transit_depth_percent": 0.0152, "rp_rs_ratio": 0.0125,
              "transit_duration_hours": 1.92, "snr": 42.5}
    s_data = {"radius_srad": 1.065, "teff_k": 5627.0, "logg": 4.34, "mass_smass": 0.91}
    r = evaluate_exoplanet_signal(t_data, s_data, output_dir=None)
    # fiziksel modelin özellik sayısı 9 (koi_srad dahil değil): model özellik listesiyle karşılaştır
    names = _load_model("physical")[1]
    assert len(r["feature_impacts"]) == len(names)
    assert [it["feature"] for it in r["feature_impacts"]] == list(names)
    for it in r["feature_impacts"]:
        assert set(it) == {"feature", "value", "shap"}
    assert "top_positive_features" in r
