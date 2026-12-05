"""Kademe 2: yıldız yoğunluğu kısıtlı MCMC uydurma ve derinlik hata payları."""
import numpy as np
import pytest

import transit_analyzer as ta

SUN = {"teff_k": 5778.0, "radius_srad": 1.0, "mass_smass": 1.0, "logg": 4.44}


def _physical_case(period=3.0, k=0.1, b=0.3, noise=3e-4, seed=0):
    """Güneş benzeri yıldızda fiziksel olarak tutarlı geçiş (süre a/R* ve b'den türetilir)."""
    a_rs = ta.a_over_rstar(period, SUN["mass_smass"], SUN["radius_srad"])
    dur = ta.t14_days(period, a_rs, k, b)
    u1, u2 = ta.estimate_limb_darkening(SUN["teff_k"])
    rng = np.random.default_rng(seed)
    t = np.sort(rng.uniform(-0.3, 0.3, 3000))  # faz katlanmış zaman (gün)
    f = ta.limb_darkened_transit_flux(t, 0.0, k, dur, b, u1, u2) + rng.normal(0, noise, t.size)
    return t, f, dur, u1, u2


def test_t14_matches_textbook_value_for_hot_jupiter():
    a_rs = ta.a_over_rstar(3.0, 1.0, 1.0)
    assert a_rs == pytest.approx(8.75, rel=0.02)
    assert ta.t14_days(3.0, a_rs, 0.1, 0.3) * 24 == pytest.approx(2.78, rel=0.03)


def test_fit_recovers_geometry_with_density_prior():
    t, f, dur, u1, u2 = _physical_case()
    fit = ta.fit_transit(t, f, period=3.0, duration_guess=dur * 1.6, depth_guess=0.012,
                         stellar=SUN, u1=u1, u2=u2, seed=1)
    assert fit["duration"] == pytest.approx(dur, rel=0.10)
    assert fit["rp_rs"] == pytest.approx(0.1, rel=0.05)
    assert fit["b"] == pytest.approx(0.3, abs=0.25)


def test_fit_handles_long_cadence_smearing_of_short_transit():
    """Kepler-10 b benzeri: 1.8 saatlik geçiş, 29.4 dk pozlamayla bulanıklaşır. Model bunu hesaba katmalı."""
    period, k, b = 0.8375, 0.0127, 0.3
    star = {"teff_k": 5708.0, "radius_srad": 1.065, "mass_smass": 0.913, "logg": 4.34}
    a_rs = ta.a_over_rstar(period, star["mass_smass"], star["radius_srad"])
    dur = ta.t14_days(period, a_rs, k, b)
    u1, u2 = ta.estimate_limb_darkening(star["teff_k"])
    exp = 29.4 / 1440.0
    rng = np.random.default_rng(4)
    t = np.sort(rng.uniform(-0.25, 0.25, 6000))
    # Gözlem: her nokta pozlama süresi boyunca ortalanmış akı
    offsets = (np.arange(15) + 0.5) / 15 - 0.5
    f = np.mean([ta.limb_darkened_transit_flux(t + o * exp, 0.0, k, dur, b, u1, u2) for o in offsets], axis=0)
    f = f + rng.normal(0, 2e-5, t.size)
    fit = ta.fit_transit(t, f, period=period, duration_guess=dur, depth_guess=k * k, stellar=star,
                         u1=u1, u2=u2, seed=5, exposure_time=exp)
    assert fit["rp_rs"] == pytest.approx(k, rel=0.08)
    assert fit["b"] < 0.7


def test_fit_is_robust_to_baseline_offset():
    """WASP-12 vakası: düzleştirme sonrası taban akısı 1.0 değil 0.9985 kalırsa geometri bozulmamalı."""
    t, f, dur, u1, u2 = _physical_case(noise=2e-4, seed=8)
    f = f * 0.9985
    fit = ta.fit_transit(t, f, period=3.0, duration_guess=dur, depth_guess=0.012,
                         stellar=SUN, u1=u1, u2=u2, seed=9)
    assert fit["duration"] == pytest.approx(dur, rel=0.10)
    assert fit["b"] == pytest.approx(0.3, abs=0.25)


def test_depth_error_bars_are_consistent_with_depth():
    t, f, dur, u1, u2 = _physical_case(noise=1e-3, seed=2)
    fit = ta.fit_transit(t, f, period=3.0, duration_guess=dur, depth_guess=0.012,
                         stellar=SUN, u1=u1, u2=u2, seed=3)
    lo, hi = fit["depth"] - fit["depth_err_minus"], fit["depth"] + fit["depth_err_plus"]
    assert lo < fit["depth"] < hi
    ratio = fit["depth_err_plus"] / fit["depth_err_minus"]
    assert 1 / 3 < ratio < 3, f"asimetrik hata payı: +{fit['depth_err_plus']} / -{fit['depth_err_minus']}"
    true_center_depth = 1 - ta.limb_darkened_transit_flux(np.array([0.0]), 0.0, 0.1, dur, 0.3, u1, u2)[0]
    assert abs(fit["depth"] - true_center_depth) < 4 * max(fit["depth_err_plus"], fit["depth_err_minus"])


def test_fit_reports_b_uncertainty():
    t, f, dur, u1, u2 = _physical_case(noise=1e-3)
    fit = ta.fit_transit(t, f, period=3.0, duration_guess=dur * 1.6, depth_guess=0.012,
                         stellar=SUN, u1=u1, u2=u2, seed=1)
    assert fit["b_err_minus"] > 0 and fit["b_err_plus"] > 0
    assert fit["b"] - 3 * fit["b_err_minus"] <= 0.3 <= fit["b"] + 3 * fit["b_err_plus"]
    assert fit["inclination_err_minus"] > 0 and fit["inclination_err_plus"] > 0


def test_fit_terminates_when_catalog_orbit_lies_inside_star():
    """KIC 8179190 vakası: R* = 5.2 R_sun, P = 0.66 g -> katalog a/R* < 1. Uydurma sonsuz döngüye girmemeli."""
    giant = {"teff_k": 6901.0, "radius_srad": 5.23, "mass_smass": 1.5, "logg": 3.2}
    assert ta.a_over_rstar(0.66, giant["mass_smass"], giant["radius_srad"]) < 1.0
    u1, u2 = ta.estimate_limb_darkening(giant["teff_k"])
    rng = np.random.default_rng(2)
    t = np.sort(rng.uniform(-0.2, 0.2, 2000))
    f = ta.limb_darkened_transit_flux(t, 0.0, 0.03, 0.08, 0.3, u1, u2) + rng.normal(0, 2e-4, t.size)
    fit = ta.fit_transit(t, f, period=0.66, duration_guess=0.08, depth_guess=9e-4, stellar=giant,
                         u1=u1, u2=u2, seed=1, nwalkers=16, nsteps=200, burn=50)
    assert np.isfinite(fit["rp_rs"])
    assert fit["a_rs"] > 1.0


def test_fit_is_fast_when_folded_transit_contains_tens_of_thousands_of_points():
    """Kısa periyot + uzun geçiş: katlanmış veride ~40 bin geçiş-içi nokta. Tam MCMC makul sürede bitmeli."""
    import time
    t, f, dur, u1, u2 = _physical_case(noise=1e-3, seed=11)
    rng = np.random.default_rng(12)
    t = np.sort(rng.uniform(-0.3, 0.3, 60000))
    f = ta.limb_darkened_transit_flux(t, 0.0, 0.1, dur, 0.3, u1, u2) + rng.normal(0, 1e-3, t.size)
    t0 = time.time()
    fit = ta.fit_transit(t, f, period=3.0, duration_guess=dur * 3, depth_guess=0.012, stellar=SUN,
                         u1=u1, u2=u2, seed=3, exposure_time=29.4 / 1440.0)
    elapsed = time.time() - t0
    assert elapsed < 90, f"uydurma çok yavaş: {elapsed:.0f} s"
    assert fit["rp_rs"] == pytest.approx(0.1, rel=0.05)
    assert 0 < fit["depth_err_plus"] < 0.1 * fit["depth"]


def test_inclination_central_value_is_posterior_median_so_interval_brackets_it(monkeypatch):
    """inclination_deg, hata çubuklarının merkezi olan i50 olmalı (arccos(medyan b / medyan a) değil)."""
    rng = np.random.default_rng(3)
    n = 400
    b_s = rng.uniform(0.0, 0.95, n)
    a_s = 4.0 + 12.0 * b_s ** 2  # b ile a ilişkili: medyan(b)/medyan(a) != medyan(b/a)
    chain = np.column_stack([rng.normal(0, 1e-4, n), np.full(n, 0.1), b_s, np.log(a_s), np.zeros(n)])
    i50 = float(np.percentile(np.degrees(np.arccos(np.clip(b_s / a_s, 0, 1))), 50))
    old = float(np.degrees(np.arccos(np.median(b_s) / np.median(a_s))))
    assert abs(i50 - old) > 0.05  # test gerçekten ayırt edici

    class FakeSampler:
        def __init__(self, *a, **k):
            self.acceptance_fraction = np.array([0.3])

        def run_mcmc(self, *a, **k):
            pass

        def get_chain(self, **k):
            return chain

    monkeypatch.setattr(ta.emcee, "EnsembleSampler", FakeSampler)
    t, f, dur, u1, u2 = _physical_case()
    fit = ta.fit_transit(t, f, period=3.0, duration_guess=dur * 1.6, depth_guess=0.012,
                         stellar=SUN, u1=u1, u2=u2, seed=1)
    assert fit["inclination_deg"] == pytest.approx(i50)
