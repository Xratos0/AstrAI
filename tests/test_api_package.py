import json

import numpy as np
import pytest

from api.package import PACKAGE_SCHEMA, build_package, downsample_series, to_json

META = {"slug": "kepler-10", "generated_at": "2026-12-05T10:00:00Z", "code_commit": "abc1234"}
STELLAR = {"source": "NASA Exoplanet Archive (Kepler-10)", "teff_k": np.float64(5627.0),
           "radius_srad": 1.065, "mass_smass": 0.91, "logg": 4.34, "is_fallback": False,
           "known_planets": []}
ML = {"planet_prob": np.float64(93.5), "estimated_radius_earth": 1.47, "estimated_teq_k": 1830.0,
      "feature_impacts": [{"feature": "snr", "value": np.float64(40.0), "shap": 0.31},
                          {"feature": "depth", "value": float("nan"), "shap": -0.05}]}
P, T0, DUR_H = 3.0, 1.0, 2.4


def _lc():
    t = np.linspace(0.0, 90.0, 60000)
    f = 1.0 + 1e-4 * np.sin(t)
    f[5] = np.nan  # tek bir nan nokta
    return t, f


def _transit():
    t, f = _lc()
    ft = np.linspace(-0.3, 0.3, 200)
    return {
        "target": "Kepler-10", "mission": "Kepler", "detected": True, "snr": np.float64(40.0),
        "n_transits": np.int64(30), "period_correction": None, "period_days": np.float64(P),
        "t0": np.float64(T0), "transit_depth_percent": 0.0152, "depth_err_plus": 0.001,
        "depth_err_minus": 0.002, "rp_rs_ratio": 0.0123, "rp_rs_err": [0.0004, 0.0005],
        "impact_param_b": 0.3, "impact_param_b_err": [0.1, 0.1], "inclination_deg": 88.0,
        "inclination_deg_err": [1.0, 1.2], "a_rs": 4.9, "a_rs_err": [0.2, 0.3], "a_rs_prior": 4.8,
        "transit_duration_hours": DUR_H, "duration_hours_err": [0.1, 0.1],
        "transit_duration_days": DUR_H / 24, "semi_major_axis_au": 0.0168,
        "additional_signals": [{"period_days": 45.3, "depth_ppm": 300.0, "duration_hours": 3.0,
                                "snr": 9.0, "n_transits": 2, "extra": "x"}],
        "centroid_method": "light_curve", "centroid_shift_arcsec": 0.01,
        "centroid_offset_arcsec": None, "centroid_z": None,
        "odd_even_verdict": "OK", "odd_even_status": "TEMİZ (...)", "odd_even_sigma": 0.4,
        "secondary_verdict": "OK", "secondary_status": "TEMİZ (...)", "secondary_sigma": 0.5,
        "centroid_status": "TEMİZ (...)",
        "plot_path": r"C:\x\observations\a.png", "output_dir": r"C:\x\observations",
        "lc_t": t, "lc_f": f, "folded_t": ft, "folded_f": 1.0 - 1e-4 * (np.abs(ft) < 0.05),
        "model_t": ft, "model_f": 1.0 - 1e-4 * (np.abs(ft) < 0.05),
    }


def _no_signal():
    t, f = _lc()
    return {"target": "KIC 1", "mission": "Kepler", "detected": False, "detection_status": "SİNYAL YOK",
            "best_candidate_period_days": 2.0, "snr": 4.2, "n_transits": 0, "lc_t": t, "lc_f": f,
            "plot_path": r"C:\x\observations\a.png", "output_dir": r"C:\x\observations"}


def test_package_is_strict_json():
    pkg = build_package(_transit(), STELLAR, ML, None, META)
    s = to_json(pkg)
    back = json.loads(s)
    assert back["schema"] == PACKAGE_SCHEMA
    assert "NaN" not in s and "Infinity" not in s
    assert len(s.encode()) < 1_500_000
    assert back["meta"]["mode"] == "recorded" and back["meta"]["target"] == "Kepler-10"
    assert back["params"]["depth_ppm"]["value"] == pytest.approx(152.0)
    assert back["params"]["depth_ppm"]["err"] == pytest.approx([20.0, 10.0])
    assert back["params"]["rp_earth"] == 1.47 and back["params"]["teq_k"] == 1830.0
    assert back["ml"]["features"][1]["value"] is None
    assert back["files"] == {"pdf": None, "tex": None}
    assert back["additional_signals"][0] == {"period_days": 45.3, "depth_ppm": 300.0,
                                              "duration_hours": 3.0, "snr": 9.0, "n_transits": 2}


def test_no_paths_or_turkish_reasons():
    s = to_json(build_package(_transit(), STELLAR, ML, None, META))
    for bad in ("observations", ":\\\\", "TEMİZ", "ŞÜPHELİ"):
        assert bad not in s


def test_downsample_keeps_transits_full_res():
    t, f = _lc()
    t_bin, f_bin, t_tr, f_tr = downsample_series(t, f, P, T0, 0.1)
    assert len(t_bin) <= 4000 and len(t_bin) == len(f_bin)
    ph = np.abs(((t - T0 + P / 2) % P) - P / 2)
    expected = t[(ph < 0.15) & np.isfinite(f)]
    assert set(expected) <= set(t_tr)
    assert t_tr == sorted(t_tr) and len(t_tr) == len(f_tr)


def test_missing_values_are_null():
    tr = _transit()
    del tr["rp_rs_err"]
    pkg = build_package(tr, STELLAR, None, None, META)
    assert pkg["params"]["rp_rs"]["err"] is None
    assert pkg["ml"] is None
    assert pkg["params"]["rp_earth"] is None and pkg["params"]["teq_k"] is None


def test_no_signal_package():
    pkg = build_package(_no_signal(), STELLAR, None, None, META)
    assert pkg["verdict"]["status_code"] == "no_signal"
    assert pkg["folded"] is None
    assert pkg["lightcurve"]["transit_t"] == [] and pkg["lightcurve"]["transit_times"] == []
    assert pkg["params"]["period_days"] is None
    assert pkg["detection"]["detected"] is False
    json.loads(to_json(pkg))


def test_star_source_kind():
    def kind(src, fb=False):
        st = dict(STELLAR, source=src, is_fallback=fb)
        return build_package(_transit(), st, ML, None, META)["star"]
    s = kind("NASA Exoplanet Archive (Kepler-10)")
    assert (s["source_kind"], s["source_label"]) == ("nasa", "Kepler-10")
    s = kind("TESS Input Catalog (TIC 123)")
    assert (s["source_kind"], s["source_label"]) == ("tic", "TIC 123")
    s = kind("Standart Güneş Modeli (Fallback - veri yok)", True)
    assert (s["source_kind"], s["source_label"]) == ("solar_fallback", None)


def test_transit_times_and_rounding():
    pkg = build_package(_transit(), STELLAR, ML, {"text": "x", "lang": "tr", "model": "m"}, META)
    tt = pkg["lightcurve"]["transit_times"]
    assert tt[0] == pytest.approx(1.0) and tt[-1] <= 90.0 and len(tt) == 30
    assert pkg["llm"]["lang"] == "tr"
    back = json.loads(to_json(pkg))
    assert all(round(x, 5) == x for x in back["lightcurve"]["t"])
    assert all(round(x, 6) == x for x in back["lightcurve"]["f"])


def test_period_correction_info_passthrough():
    tr = _transit()
    tr["period_correction_info"] = {"from_days": 1.5, "to_days": 3.0, "action": "doubled"}
    pkg = build_package(tr, STELLAR, ML, None, META)
    assert pkg["detection"]["period_correction"] == {"from_days": 1.5, "to_days": 3.0, "action": "doubled"}
    assert build_package(_transit(), STELLAR, ML, None, META)["detection"]["period_correction"] is None


def test_kepler_like_worst_case_size_and_binned_folded():
    rng = np.random.default_rng(0)
    t = np.sort(rng.uniform(0.0, 1460.0, 65000))
    f = 1.0 + rng.normal(0.0, 3e-4, t.size)
    p, t0, dur = 0.84, 0.3, 0.075
    ph = ((t - t0 + p / 2) % p) - p / 2
    w = np.abs(ph) < 0.5
    tr = _transit()
    tr.update(lc_t=t, lc_f=f, period_days=p, t0=t0, transit_duration_hours=dur * 24,
              transit_duration_days=dur, folded_t=ph[w], folded_f=f[w],
              model_t=np.linspace(-0.5, 0.5, 1000), model_f=np.ones(1000))
    pkg = build_package(tr, STELLAR, ML, None, META)
    s = to_json(pkg)
    assert pkg["folded"]["binned"] is True and len(pkg["folded"]["t"]) <= 3000
    assert len(pkg["lightcurve"]["transit_t"]) <= 20000
    assert len(s.encode()) < 1_500_000
    assert build_package(_transit(), STELLAR, ML, None, META)["folded"]["binned"] is False
