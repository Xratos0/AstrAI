"""Yapısal centroid verdict'i: testlerin dönüşleri ve analyze_segments dalları (çevrimdışı)."""
import pytest

import transit_analyzer as ta
from synth import make_lc, make_tpf_cubes, with_centroids

P, T0, DUR = 3.0, 1.3, 3.0 / 24.0
SUN = {"teff_k": 5778.0, "radius_srad": 1.0, "mass_smass": 1.0, "logg": 4.44, "is_fallback": False}


def _hj(shift_px=0.0):
    return with_centroids(make_lc(3.0, 0.01, 3.0, seed=1), period=3.0, shift_px=shift_px)


def _analyze(provider, lc=None):
    return ta.analyze_segments([lc or _hj()], "Kepler", "SYN", dict(SUN), fast=True, centroid_provider=provider)


# ---------- centroid_test ----------

def test_centroid_test_untested_path():
    r = ta.centroid_test([make_lc(3.0, 0.01, 3.0, seed=1)], P, T0, DUR, "Kepler")  # centroid sütunu yok
    assert r["verdict"] == "UNTESTED" and r["status"].startswith("TEST EDİLEMEDİ")


def test_centroid_test_ok_path():
    r = ta.centroid_test([_hj()], P, T0, DUR, "Kepler")
    assert r["verdict"] == "OK" and r["status"].startswith("TEMİZ")


def test_centroid_test_shift_path():
    r = ta.centroid_test([_hj(shift_px=0.5)], P, T0, DUR, "Kepler")
    assert r["verdict"] == "SHIFT" and r["status"].startswith("ŞÜPHELİ")


# ---------- difference_image_test ----------

def test_difference_image_untested_path():
    r = ta.difference_image_test(make_tpf_cubes(on="none"), P, T0, DUR, "Kepler")
    assert r["verdict"] == "UNTESTED" and r["status"].startswith("TEST EDİLEMEDİ")
    assert ta.difference_image_test(None, P, T0, DUR, "Kepler")["verdict"] == "UNTESTED"


def test_difference_image_shift_path():
    r = ta.difference_image_test(make_tpf_cubes(on="neighbor", depth_total=1e-3), P, T0, DUR, "Kepler")
    assert r["verdict"] == "SHIFT" and r["status"].startswith("ŞÜPHELİ")


def test_difference_image_ok_path():
    r = ta.difference_image_test(make_tpf_cubes(on="target", depth_total=1e-3), P, T0, DUR, "Kepler")
    assert r["verdict"] == "OK" and r["status"].startswith("TEMİZ")


def test_diff_image_verdict_wrapper_returns_text():
    assert ta.diff_image_verdict(None, None, 0, "Kepler").startswith("TEST EDİLEMEDİ")


# ---------- analyze_segments dalları ----------

def test_provider_token_shift_is_used():
    text = "ŞÜPHELİ (Fark görüntüsü ofseti 8.0\")"
    res = _analyze(lambda p, t, d: {"status": text, "verdict": "SHIFT", "offset_arcsec": 8.0, "z": 40.0,
                                    "quarters_used": 4, "method": "difference_image"})
    assert res["centroid_status"] == text and res["centroid_verdict"] == "SHIFT"


def test_provider_shift_text_without_token_uses_legacy_fallback():
    text = "ŞÜPHELİ (Fark görüntüsü ofseti 8.0\")"
    res = _analyze(lambda p, t, d: {"status": text, "offset_arcsec": 8.0, "z": 40.0})
    assert res["centroid_status"] == text and res["centroid_verdict"] == "SHIFT"


def test_provider_ok_text_without_token_uses_legacy_fallback():
    text = "TEMİZ (Fark görüntüsü ofseti 0.2\")"
    res = _analyze(lambda p, t, d: {"status": text})
    assert res["centroid_status"] == text and res["centroid_verdict"] == "OK"


def test_provider_untested_text_without_token_keeps_light_curve():
    lc_only = _analyze(None)
    res = _analyze(lambda p, t, d: {"status": "TEST EDİLEMEDİ (piksel verisi yok)"})
    assert res["centroid_status"] == lc_only["centroid_status"]
    assert res["centroid_verdict"] == lc_only["centroid_verdict"] == "OK"
    assert res["centroid_method"] == "light_curve"


def test_provider_untested_token_keeps_light_curve_shift():
    lc = _hj(shift_px=0.5)
    lc_only = _analyze(None, lc)
    res = _analyze(lambda p, t, d: {"status": "TEMİZ (yanlış)", "verdict": "UNTESTED"}, lc)
    assert lc_only["centroid_verdict"] == "SHIFT"
    assert res["centroid_status"] == lc_only["centroid_status"] and res["centroid_verdict"] == "SHIFT"


def test_provider_unrecognised_text_without_token_is_adopted_with_none_verdict():
    res = _analyze(lambda p, t, d: {"status": "BİLİNMEYEN METİN", "method": "difference_image"})
    assert res["centroid_status"] == "BİLİNMEYEN METİN"
    assert res["centroid_verdict"] is None


def test_provider_unknown_token_falls_back_to_text():
    text = "ŞÜPHELİ (Fark görüntüsü ofseti 8.0\")"
    res = _analyze(lambda p, t, d: {"status": text, "verdict": "shift", "method": "difference_image"})
    assert res["centroid_status"] == text and res["centroid_verdict"] == "SHIFT"


def test_provider_ok_token_with_untested_text_keeps_light_curve():
    lc_only = _analyze(None)
    res = _analyze(lambda p, t, d: {"status": "TEST EDİLEMEDİ (piksel verisi yok)", "verdict": "OK"})
    assert res["centroid_status"] == lc_only["centroid_status"]
    assert res["centroid_method"] == "light_curve"
