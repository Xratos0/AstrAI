"""Kademe 2: periyot araması (uzun periyot, hassasiyet, hız) ve periyot katı/yarısı çözümü."""
import time

import numpy as np
import pytest

import transit_analyzer as ta
from synth import make_lc


def test_search_period_is_precise():
    res = ta.search_transit(ta.prepare_light_curve(make_lc(3.0, 0.01, 3.0)))
    assert res["period"] == pytest.approx(3.0, rel=1e-4)


def test_search_finds_long_period_planet():
    res = ta.search_transit(ta.prepare_light_curve(make_lc(80.0, 0.002, 9.0, seed=2)))
    assert res["detected"]
    assert res["period"] == pytest.approx(80.0, rel=1e-3)


def test_search_finds_kepler22_like_planet_on_full_kepler_baseline():
    lc = make_lc(290.0, 5e-4, 7.4, baseline=1400.0, noise=1e-4, seed=3)
    t0 = time.time()
    res = ta.search_transit(ta.prepare_light_curve(lc))
    elapsed = time.time() - t0
    assert res["detected"]
    assert res["period"] == pytest.approx(290.0, rel=1e-3)
    assert elapsed < 90, f"arama çok yavaş: {elapsed:.0f} s"


# ---------- periyot katı / yarısı ----------

def _resolve(lc, period, t0=1.3, dur_h=3.0):
    flat = ta.prepare_light_curve(lc)
    return ta.resolve_period_alias(flat.time.value, flat.flux.value, period, t0, dur_h / 24.0)


def test_half_period_alias_is_doubled():
    res = _resolve(make_lc(4.0, 0.01, 3.0), 2.0)
    assert res["period"] == pytest.approx(4.0, rel=1e-6)
    assert res["action"] == "DOUBLED"


def test_double_period_alias_is_halved():
    # Gerçek periyot 2 gün; 4 güne katlanınca faz 0.5'te aynı derinlikte ikinci bir geçiş var
    res = _resolve(make_lc(2.0, 0.01, 3.0), 4.0)
    assert res["period"] == pytest.approx(2.0, rel=1e-6)
    assert res["action"] == "HALVED"


def test_eclipsing_binary_period_is_kept():
    res = _resolve(make_lc(2.0, 0.02, 3.0, odd_depth=0.008, seed=3), 2.0)
    assert res["period"] == pytest.approx(2.0, rel=1e-6)
    assert res["action"] == "KEPT"


def test_true_planet_period_is_kept():
    res = _resolve(make_lc(3.0, 0.01, 3.0), 3.0)
    assert res["action"] == "KEPT"


def test_secondary_eclipse_is_reported():
    res = ta.secondary_eclipse_test(*_flat_arrays(make_lc(3.0, 0.02, 3.0, secondary_depth=0.004, seed=5)),
                                    3.0, 1.3, 0.125)
    assert res["verdict"] == "SECONDARY"
    assert res["status"].startswith("ŞÜPHELİ")


def test_no_secondary_for_planet():
    res = ta.secondary_eclipse_test(*_flat_arrays(make_lc(3.0, 0.01, 3.0)), 3.0, 1.3, 0.125)
    assert res["verdict"] == "OK"


# ---------- çoklu gezegen ----------

def test_additional_planet_is_found_after_masking_first():
    from synth import inject
    lc = inject(make_lc(3.0, 0.005, 3.0, seed=8), 17.0, 0.002, 5.0, t0=0.7)
    flat = ta.prepare_light_curve(lc)
    extra = ta.find_additional_signals(flat, [(3.0, 1.3, 3.0 / 24.0)])
    assert len(extra) >= 1
    assert extra[0]["period"] == pytest.approx(17.0, rel=1e-3)


def test_clean_additional_planet_is_plain_tce():
    from synth import inject
    lc = inject(make_lc(3.0, 0.005, 3.0, seed=8), 17.0, 0.002, 5.0, t0=0.7)
    extra = ta.find_additional_signals(ta.prepare_light_curve(lc), [(3.0, 1.3, 3.0 / 24.0)])
    assert extra[0]["status"] == "TCE"
    assert extra[0]["odd_even_verdict"] != "EB" and extra[0]["secondary_verdict"] != "SECONDARY"
    assert "ses_mes" in extra[0]


def test_additional_eclipsing_binary_signal_is_flagged():
    from synth import inject
    lc = inject(make_lc(3.0, 0.005, 3.0, seed=8), 11.0, 0.004, 4.0, t0=0.7, odd_depth=0.0015)
    extra = ta.find_additional_signals(ta.prepare_light_curve(lc), [(3.0, 1.3, 3.0 / 24.0)])
    eb = [s for s in extra if s["period"] == pytest.approx(11.0, rel=1e-2)
          or s["period"] == pytest.approx(22.0, rel=1e-2)]
    assert eb, f"P=11/22 sinyali bulunamadı: {extra}"
    s = eb[0]
    assert s["odd_even_verdict"] == "EB" or s["secondary_verdict"] == "SECONDARY"
    assert "SAHTE POZİTİF" in s["status"]


def test_single_planet_has_no_additional_signals():
    flat = ta.prepare_light_curve(make_lc(3.0, 0.005, 3.0, seed=8))
    assert ta.find_additional_signals(flat, [(3.0, 1.3, 3.0 / 24.0)]) == []


def test_secondary_eclipse_is_not_reported_as_extra_planet():
    lc = make_lc(4.0, 0.02, 3.0, secondary_depth=0.008, seed=3)
    flat = ta.prepare_light_curve(lc)
    assert ta.find_additional_signals(flat, [(4.0, 1.3, 3.0 / 24.0)]) == []


def _add_dip(lc, center, depth, width):
    out = lc.copy()
    t = lc.time.value
    out.flux = lc.flux.value - depth * (np.abs(t - center) < width / 2)
    return out


def test_signal_dominated_by_single_events_is_rejected_in_favor_of_real_planet():
    """Kepler-22 vakası: iki tekil sistematik düşüş, gerçek 290 günlük gezegeni bastırmamalı."""
    lc = make_lc(290.0, 5e-4, 7.4, baseline=1400.0, noise=1e-4, seed=3, t0=60.0)
    lc = _add_dip(lc, 450.0, 1.25e-3, 1.6)
    lc = _add_dip(lc, 1458.0, 0.85e-3, 1.6)
    res = ta.search_transit(ta.prepare_light_curve(lc))
    assert res["detected"]
    assert res["period"] == pytest.approx(290.0, rel=1e-3)


def test_alias_doubling_is_skipped_when_too_few_transits_remain():
    # Olaylar t=50 ve 350'de; P=150'ye katlanınca tek numaralılar boş görünür, ama 2P=300'de
    # yalnızca 2 olay kalır (uzun periyot için minimum 3) -> periyot ikiye katlanmamalı
    lc = make_lc(300.0, 1e-3, 8.0, baseline=600.0, noise=1e-4, t0=50.0)
    flat = ta.prepare_light_curve(lc)
    res = ta.resolve_period_alias(flat.time.value, flat.flux.value, 150.0, 50.0, 8.0 / 24.0)
    assert res["action"] == "KEPT"


def _flat_arrays(lc):
    flat = ta.prepare_light_curve(lc)
    return flat.time.value, flat.flux.value
