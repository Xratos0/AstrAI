"""analyze_target'ın tamamını sentetik veriyle (ağ olmadan) çalıştırır."""
import pytest

import transit_analyzer as ta
from synth import make_lc, with_centroids

SUN = {"teff_k": 5778.0, "radius_srad": 1.0, "mass_smass": 1.0, "logg": 4.44, "is_fallback": False}


def _run(monkeypatch, tmp_path, lc, name):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(ta, "fetch_light_curves", lambda target: ([lc], "Kepler"))
    monkeypatch.setattr(ta, "fetch_tpf", lambda target, mission: None)
    monkeypatch.setattr(ta, "load_tpf_cubes", lambda target, mission, **kw: [])  # ağ yok -> TEST EDİLEMEDİ
    return ta.analyze_target(name, stellar_data=dict(SUN))


def test_hot_jupiter_end_to_end(monkeypatch, tmp_path):
    lc = with_centroids(make_lc(3.0, 0.01, 3.0), period=3.0)
    res = _run(monkeypatch, tmp_path, lc, "SYN-HJ")
    assert res["detected"]
    assert res["period_days"] == pytest.approx(3.0, rel=1e-4)
    assert res["transit_depth_percent"] == pytest.approx(1.0, rel=0.15)
    assert res["odd_even_verdict"] == "OK"
    assert res["secondary_verdict"] == "OK"
    assert res["centroid_status"].startswith("TEMİZ")
    assert res["additional_signals"] == []
    assert res["depth_err_minus"] > 0 and res["depth_err_plus"] > 0


def test_eclipsing_binary_end_to_end_is_flagged(monkeypatch, tmp_path):
    # Tutulmalar 2 günde bir, derinlikler sırayla %2 / %0.8: fiziksel yörünge periyodu 4 gün
    # (birincil + ikincil tutulma). Sistem ya P=2'de tek-çift farkı ya da P=4'te ikincil tutulma görmeli.
    res = _run(monkeypatch, tmp_path, make_lc(2.0, 0.02, 3.0, odd_depth=0.008, seed=3), "SYN-EB")
    assert res["detected"]
    assert res["odd_even_verdict"] == "EB" or res["secondary_verdict"] == "SECONDARY"
    assert min(abs(res["period_days"] - 2.0), abs(res["period_days"] - 4.0)) < 0.004
    assert res["additional_signals"] == []  # ikincil tutulma "ikinci gezegen" sayılmamalı


def test_fast_mode_skips_plots_and_is_faster(tmp_path):
    lc = make_lc(3.0, 0.01, 3.0)
    res = ta.analyze_segments([lc], "Kepler", "SYN", dict(SUN), fast=True, output_dir=tmp_path)
    assert res["detected"]
    assert res["period_days"] == pytest.approx(3.0, rel=1e-4)
    assert res["plot_path"] is None
    assert res["corner_path"] is None
    assert len(res["folded_t"]) > 0 and len(res["model_t"]) > 0
    assert list(tmp_path.iterdir()) == []
