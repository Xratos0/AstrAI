"""Kademe 1: tespit eşiği, tek-çift ve centroid testleri (sentetik veri, ağ yok)."""
import numpy as np
import pytest

import transit_analyzer as ta
from synth import make_lc, with_centroids


def _flat(lc):
    return ta.prepare_light_curve(lc)


# ---------- tespit ----------

def test_search_detects_hot_jupiter():
    res = ta.search_transit(_flat(make_lc(3.0, 0.01, 3.0)))
    assert res["detected"]
    assert res["period"] == pytest.approx(3.0, rel=0.005)


def test_search_rejects_pure_noise():
    res = ta.search_transit(_flat(make_lc(5.0, 0.0, 3.0, seed=4)))
    assert not res["detected"]


def test_analyze_target_on_noise_reports_no_signal(monkeypatch, tmp_path):
    lc = make_lc(5.0, 0.0, 3.0, seed=4)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(ta, "fetch_light_curves", lambda target: ([lc], "Kepler"))
    res = ta.analyze_target("SYN-Noise", stellar_data={"teff_k": 5778, "radius_srad": 1.0, "mass_smass": 1.0, "logg": 4.44})
    assert res["detected"] is False
    assert "SİNYAL YOK" in res["detection_status"]


# ---------- tek-çift ----------

def _odd_even(lc, period, t0=1.3, dur_h=3.0):
    flat = _flat(lc)
    return ta.odd_even_test(flat.time.value, flat.flux.value, period, t0, dur_h / 24.0)


def test_odd_even_flags_eclipsing_binary():
    res = _odd_even(make_lc(2.0, 0.020, 3.0, odd_depth=0.008, seed=3), 2.0)
    assert res["verdict"] == "EB"
    assert res["status"].startswith("ŞÜPHELİ")


def test_odd_even_flags_shallow_eclipsing_binary():
    # Mutlak fark 0.0004 (eski 0.001 kapısının altında) ama 0.1 sigma değil, çok anlamlı
    res = _odd_even(make_lc(2.0, 0.0010, 3.0, odd_depth=0.0006, noise=5e-5, seed=7), 2.0)
    assert res["verdict"] == "EB"


def test_odd_even_flags_small_relative_difference_when_highly_significant():
    # KOI-754.01 vakası: derinlik farkı yalnızca %9 ama 19σ; standart kural yalnızca anlamlılığa bakar
    res = _odd_even(make_lc(2.0, 0.0100, 3.0, odd_depth=0.0091, noise=5e-5, seed=9), 2.0)
    assert res["verdict"] == "EB"


def test_odd_even_clean_planet_text_is_consistent():
    res = _odd_even(make_lc(3.0, 0.010, 3.0), 3.0)
    assert res["verdict"] == "OK"
    assert res["status"].startswith("TEMİZ")
    assert res["sigma"] < 3.0


def test_odd_even_untestable_with_single_transit():
    res = _odd_even(make_lc(200.0, 0.01, 6.0, baseline=150.0), 200.0, dur_h=6.0)
    assert res["verdict"] == "UNTESTED"
    assert res["status"].startswith("TEST EDİLEMEDİ")


def test_odd_even_planet_with_transit_to_transit_scatter_is_ok():
    # Yüksek SNR + geçişten geçişe %8 derinlik saçılması: yalnızca beyaz gürültü hatası EB derdi
    res = _odd_even(make_lc(3.0, 0.010, 3.0, noise=1e-4, epoch_depth_jitter=0.08, seed=2), 3.0)
    assert res["error_model"] == "per_transit"
    assert res["n_odd_epochs"] >= 3 and res["n_even_epochs"] >= 3
    assert res["verdict"] == "OK"
    assert res["sigma"] < 3.0


def test_odd_even_real_eb_stays_eb_with_per_transit_error():
    res = _odd_even(make_lc(2.0, 0.020, 3.0, odd_depth=0.008, seed=3), 2.0)
    assert res["verdict"] == "EB"
    assert res["error_model"] == "per_transit"


def test_odd_even_falls_back_to_white_error_with_few_epochs():
    # baseline 8 gün, P=2 -> yalnızca ~2 tek / ~2-3 çift epok
    res = _odd_even(make_lc(2.0, 0.010, 3.0, baseline=7.0), 2.0)
    assert res["error_model"] == "white"
    assert res["n_odd_epochs"] < 3 or res["n_even_epochs"] < 3


def test_odd_even_detects_half_period_alias():
    # Gerçek periyot 4 gün; 2 güne katlanınca tek geçişler boş kalır
    res = _odd_even(make_lc(4.0, 0.01, 3.0), 2.0)
    assert res["verdict"] == "HALF_PERIOD"


# ---------- centroid ----------

def test_centroid_untested_without_centroid_columns():
    res = ta.centroid_test([make_lc(3.0, 0.01, 3.0)], 3.0, 1.3, 0.125, "Kepler")
    assert res["status"].startswith("TEST EDİLEMEDİ")


def test_centroid_segments_with_different_pixel_origins_are_clean():
    a = with_centroids(make_lc(3.0, 0.01, 3.0, baseline=90, seed=1), col0=100, row0=200)
    b = with_centroids(make_lc(3.0, 0.01, 3.0, baseline=90, seed=2), col0=700, row0=-300)
    b.time = b.time.value + 100.0  # ikinci sektör daha sonra
    res = ta.centroid_test([a, b], 3.0, 1.3, 0.125, "TESS")
    assert res["status"].startswith("TEMİZ")
    assert res["shift_arcsec"] < 1.0


def test_centroid_flags_real_in_transit_shift():
    lc = with_centroids(make_lc(3.0, 0.01, 3.0, seed=1), shift_px=0.3, period=3.0)
    res = ta.centroid_test([lc], 3.0, 1.3, 0.125, "Kepler")
    assert res["status"].startswith("ŞÜPHELİ")
