import inspect

import numpy as np
import pytest

from astrai.microlens.fit import PSPLFit, fit_pspl
from astrai.microlens.schema import MLLightCurve
from tests.microlens.synth_ml import add_outlier, make_flat, make_pspl


def test_recovers_pspl():
    f = fit_pspl(make_pspl(u0=0.1, tE=20, noise_mag=0.01))
    assert f.converged
    assert abs(f.t0 - 36.0) < 0.05
    assert abs(f.u0 - 0.1) < 0.01
    assert abs(f.tE / 20.0 - 1.0) < 0.05
    assert f.delta_chi2 > 1000
    assert not f.at_bound


def test_flat_curve_small_delta():
    f = fit_pspl(make_flat())
    assert f.delta_chi2 < 50
    assert np.isfinite(f.chi2) and np.isfinite(f.chi2_flat)


def test_short_event():
    f = fit_pspl(make_pspl(tE=0.5, u0=0.05))
    assert f.converged
    assert f.tE < 1.0


def test_never_uses_label():
    params = inspect.signature(fit_pspl).parameters
    for name in ("t0", "u0", "tE", "t_0", "u_0", "t_E", "label", "truth"):
        assert name not in params
    assert list(params) == ["lc", "band"]


def test_does_not_read_meta():
    lc = make_pspl()
    lc.meta = dict(t0=0.0, u0=2.0, tE=400.0)  # yanlış "gerçek": fit etkilenmemeli
    f = fit_pspl(lc)
    assert abs(f.t0 - 36.0) < 0.05


def test_bounds_respected():
    f = fit_pspl(make_pspl(u0=0.1, tE=20))
    assert 1e-4 <= f.u0 <= 3.0
    assert 0.05 <= f.tE <= 500.0


def test_empty_curve_no_raise():
    lc = MLLightCurve("e", np.array([]), np.array([]), np.array([]), np.array([]))
    f = fit_pspl(lc)
    assert isinstance(f, PSPLFit)
    assert not f.converged
    assert f.delta_chi2 == 0.0


def test_few_points_no_raise():
    lc = make_pspl()
    small = MLLightCurve("e", lc.t[:3], lc.mag[:3], lc.mag_err[:3], lc.band[:3])
    f = fit_pspl(small)
    assert not f.converged
    assert np.isfinite(f.delta_chi2)


def test_unknown_band_no_raise():
    f = fit_pspl(make_pspl(), band="F087")
    assert not f.converged
    assert f.delta_chi2 == 0.0


def test_default_band_is_most_populated():
    lc = make_pspl()
    n = len(lc.t)
    band = np.array(["W146"] * n, dtype=object)
    band[::50] = "F087"  # azınlık bant: gürültülü sabit değer, seçilmemeli
    mag = lc.mag.copy()
    mag[::50] = 25.0
    lc2 = MLLightCurve("e", lc.t, mag, lc.mag_err, band)
    f = fit_pspl(lc2)
    assert f.converged
    assert abs(f.t0 - 36.0) < 0.05
    assert f.dof == int(np.sum(band == "W146")) - 5


def test_chi2_matches_mulensmodel():
    import MulensModel as mm

    # Pozitif harmanlama (fs = 0,7 → fb > 0): fb ≥ 0 kısıtı devrede değil, iki çözüm aynı.
    lc = make_pspl(u0=0.1, tE=20, noise_mag=0.01, fs=0.7)
    f = fit_pspl(lc)
    assert f.fb > 0
    data = mm.MulensData([lc.t, lc.mag, lc.mag_err], phot_fmt="mag")
    model = mm.Model(dict(t_0=f.t0, u_0=f.u0, t_E=f.tE))
    ev = mm.Event(datasets=data, model=model)
    assert abs(ev.get_chi2() - f.chi2) / f.chi2 < 1e-6
    fs, fb = ev.get_flux_for_dataset(0)
    assert abs(float(np.ravel(fs)[0]) - f.fs) / abs(f.fs) < 1e-6
    assert abs(float(fb) - f.fb) <= 1e-6 * abs(f.fs) + 1e-9


def test_at_bound_field_backward_compatible():
    f = PSPLFit(36.0, 0.1, 20.0, 1.0, 0.0, 10.0, 20.0, 5, True)
    assert f.at_bound is False


def test_at_bound_flags_pinned_tE():
    # Gerçek tE alt sınırın altında: fit tE = 0,05'e dayanır ve bayrak kalkar.
    f = fit_pspl(make_pspl(tE=0.02, u0=0.05))
    assert f.converged
    assert f.tE == 0.05 or abs(np.log10(f.tE / 0.05)) < 1e-3
    assert f.at_bound


def test_single_outliers_do_not_capture_t0():
    # Olaydan parlak, tek noktalık aykırılar (kozmik ışın): t0 başlangıcı onlara kaymamalı.
    lc = make_pspl(u0=0.5, tE=5.0, season_days=72.0)
    for tt in (5.0, 10.0, 15.0, 60.0, 65.0):
        lc = add_outlier(lc, int(np.argmin(np.abs(lc.t - tt))), delta_mag=-2.0)
    f = fit_pspl(lc)
    assert f.converged
    assert abs(f.t0 - 36.0) < 0.1
    assert abs(f.tE / 5.0 - 1.0) < 0.1


def test_weak_long_event_multi_season():
    # İki sezon, olay ikinci sezonda, zayıf (u0 = 1) ve uzun (tE = 40).
    a = make_pspl(t0=150.0, u0=1.0, tE=40.0, season_days=72.0, seed=1)
    lc = make_pspl(t0=150.0 - 120.0, u0=1.0, tE=40.0, season_days=72.0, seed=2)
    t = np.concatenate([a.t, lc.t + 120.0])
    mag = np.concatenate([a.mag, lc.mag])
    both = MLLightCurve("e", t, mag, np.concatenate([a.mag_err, lc.mag_err]),
                        np.concatenate([a.band, lc.band]))
    f = fit_pspl(both)
    assert f.converged
    assert abs(f.t0 - 150.0) < 2.0
    assert abs(f.tE / 40.0 - 1.0) < 0.2


def test_sparse_curve_uses_brightest_points_fallback():
    # ~2 günde bir nokta: hiçbir kutuda 3 nokta yok → en parlak noktalar yedeği; hata yok.
    lc = make_pspl(u0=0.1, tE=20.0, cadence_min=2880.0, season_days=200.0, t0=100.0)
    f = fit_pspl(lc)
    assert isinstance(f, PSPLFit)
    assert f.converged
    assert abs(f.t0 - 100.0) < 2.0


def test_negative_blend_clamped_to_zero():
    # fs = 1,3 → gerçek harmanlama akısı negatif; serbest çözüm fb < 0 verir.
    from astrai.microlens.fit import MAG_ZP, _magnification

    lc = make_pspl(u0=0.3, tE=10.0, noise_mag=0.01, fs=1.3)
    f = fit_pspl(lc)
    assert f.converged
    assert f.fb == 0.0
    # fs, fb = 0 ile yeniden çözülmüş olmalı; χ² doğrudan artıklardan hesaplananla aynı.
    flux = 10.0 ** (-0.4 * (lc.mag - MAG_ZP))
    w = 1.0 / (flux * lc.mag_err * 0.4 * np.log(10.0)) ** 2
    a = _magnification(lc.t, f.t0, f.u0, f.tE)
    fs = float((w * a) @ flux) / float((w * a) @ a)
    assert abs(f.fs - fs) / fs < 1e-9
    chi2 = float(w @ (flux - fs * a) ** 2)
    assert abs(f.chi2 - chi2) / chi2 < 1e-9
    # Serbest çözüm burada gerçekten negatif harmanlama verir (kısıt boşuna değil).
    abar = float(w @ a) / float(w.sum())
    fmean = float(w @ flux) / float(w.sum())
    ac = a - abar
    fs_free = float((w * ac) @ (flux - fmean)) / float((w * ac) @ ac)
    assert fmean - fs_free * abar < 0


@pytest.mark.parametrize("seed", [0, 1])
def test_short_event_sparse_sampling_uses_peak_point(seed):
    # Review Focus 4: 12 saatlik kadans, tE = 0,2 gün → zirvede tek parlak nokta; 3 noktalık
    # kutu yok. Fit t0 için en parlak noktayı aday almalı (yoksa olay hiç bulunmuyordu).
    lc = make_pspl(tE=0.2, u0=0.5, cadence_min=720.0, season_days=300.0, t0=36.1, seed=seed)
    f = fit_pspl(lc)
    assert f.converged
    assert abs(f.t0 - 36.1) < 0.5
    flat = fit_pspl(make_flat(cadence_min=720.0, season_days=300.0, seed=seed))
    assert flat.delta_chi2 < 50
    assert f.delta_chi2 > 500


# --- Tur 2: dayanıklı (soft_l1) PSPL yeniden fiti -------------------------------------------------

def _bumped(lc, amp_flux, dt, width):
    """Akı uzayında Gauss tümsek eklenmiş eğri (taban akısı 1 birim = 20 mag)."""
    from astrai.microlens.fit import MAG_ZP

    flux = 10.0 ** (-0.4 * (lc.mag - MAG_ZP))
    f_base = 10.0 ** (-0.4 * (20.0 - MAG_ZP))
    flux = flux + amp_flux * f_base * np.exp(-0.5 * ((lc.t - 36.0 - dt) / width) ** 2)
    return MLLightCurve(lc.event_id, lc.t, MAG_ZP - 2.5 * np.log10(flux), lc.mag_err, lc.band)


def test_robust_api_signature():
    from astrai.microlens.fit import fit_pspl_pair, fit_pspl_robust

    params = inspect.signature(fit_pspl_robust).parameters
    assert list(params) == ["lc", "start", "band"]
    assert params["start"].default is None
    for name in ("t0", "u0", "tE", "label", "truth"):
        assert name not in params
    assert list(inspect.signature(fit_pspl_pair).parameters) == ["lc", "band", "when"]


def test_robust_recovers_clean_pspl():
    from astrai.microlens.fit import fit_pspl_robust

    lc = make_pspl(u0=0.1, tE=20, noise_mag=0.01)
    std = fit_pspl(lc)
    rob = fit_pspl_robust(lc, std)
    assert isinstance(rob, PSPLFit) and rob.converged and not rob.at_bound
    assert abs(rob.t0 - 36.0) < 0.05
    assert abs(rob.u0 - 0.1) < 0.01
    assert abs(rob.tE / 20.0 - 1.0) < 0.05
    assert rob.fb >= 0.0
    # Aynı noktalar, aynı düz model: chi2_flat ve dof standart fitle aynı.
    assert rob.chi2_flat == std.chi2_flat and rob.dof == std.dof
    # chi2 dayanıklı kayıp değil, aynı noktalarda düz Σr² (temiz eğride standarda çok yakın).
    assert abs(rob.chi2 - std.chi2) / std.chi2 < 0.01


def test_robust_chi2_is_plain_sum_of_squares():
    from astrai.microlens.fit import MAG_ZP, _magnification, fit_pspl_robust

    lc = _bumped(make_pspl(u0=0.5, tE=3.0, noise_mag=0.01, seed=3), 0.8, 0.5, 0.1)
    rob = fit_pspl_robust(lc)
    flux = 10.0 ** (-0.4 * (lc.mag - MAG_ZP))
    sig = flux * lc.mag_err * 0.4 * np.log(10.0)
    r = (flux - rob.fs * _magnification(lc.t, rob.t0, rob.u0, rob.tE) - rob.fb) / sig
    assert abs(float(r @ r) - rob.chi2) / rob.chi2 < 1e-9


def test_robust_resists_short_anomaly():
    # PSPL (u0 = 0,5, tE = 3) + zirveden 0,5 gün sonra 0,1 gün genişlikte, taban akısının
    # 0,8'i kadar tümsek. Standart fit tümseğe çekilir (u0 ≈ 0,39, tE ≈ 3,3); dayanıklı fit
    # gerçek değerlere döner.
    from astrai.microlens.fit import fit_pspl_robust

    lc = _bumped(make_pspl(u0=0.5, tE=3.0, noise_mag=0.01, seed=3), 0.8, 0.5, 0.1)
    std = fit_pspl(lc)
    rob = fit_pspl_robust(lc, std)
    assert rob.converged
    assert abs(std.u0 - 0.5) > 0.05 and abs(std.tE / 3.0 - 1.0) > 0.05  # ön koşul: çekilme
    assert abs(rob.u0 - 0.5) < 0.5 * abs(std.u0 - 0.5)
    assert abs(rob.tE / 3.0 - 1.0) < 0.05
    assert abs(rob.t0 - 36.0) < abs(std.t0 - 36.0)


def test_robust_start_none_matches_pair_and_pair_keeps_standard_fit():
    from astrai.microlens.fit import fit_pspl_pair, fit_pspl_robust

    lc = _bumped(make_pspl(u0=0.5, tE=3.0, noise_mag=0.01, seed=3), 0.8, 0.5, 0.1)
    std, rob = fit_pspl_pair(lc)
    assert std == fit_pspl(lc)  # standart fit birebir aynı (alan alan)
    assert rob == fit_pspl_robust(lc)
    assert rob == fit_pspl_robust(lc, std)


def test_robust_negative_blend_clamped_and_bounds():
    from astrai.microlens.fit import fit_pspl_robust

    lc = make_pspl(u0=0.3, tE=10.0, noise_mag=0.01, fs=1.3)  # serbest çözüm fb < 0
    rob = fit_pspl_robust(lc)
    assert rob.converged
    assert rob.fb >= 0.0
    assert 1e-4 <= rob.u0 <= 3.0 and 0.05 <= rob.tE <= 500.0
    blended = fit_pspl_robust(make_pspl(u0=0.1, tE=20.0, fs=0.4))
    assert abs(blended.fb / (blended.fs + blended.fb) - 0.6) < 0.05


def test_robust_at_bound_flag():
    from astrai.microlens.fit import fit_pspl_robust

    rob = fit_pspl_robust(make_pspl(tE=0.02, u0=0.05))
    assert rob.at_bound


def test_robust_no_raise_on_bad_input():
    from astrai.microlens.fit import fit_pspl_pair, fit_pspl_robust

    empty = MLLightCurve("e", np.array([]), np.array([]), np.array([]), np.array([]))
    for lc in (empty, MLLightCurve("e", *(a[:4] for a in (make_pspl().t, make_pspl().mag,
                                                             make_pspl().mag_err, make_pspl().band)))):
        rob = fit_pspl_robust(lc)
        assert isinstance(rob, PSPLFit) and not rob.converged
        assert np.isfinite(rob.chi2) and rob.delta_chi2 == 0.0
        std, rob2 = fit_pspl_pair(lc)
        assert not std.converged and not rob2.converged
    # Kullanılamayan başlangıç (NaN) yalnızca ızgara başlangıçlarına düşer, hata vermez.
    lc = make_pspl()
    nan = float("nan")
    rob = fit_pspl_robust(lc, PSPLFit(nan, nan, nan, nan, nan, 1.0, 2.0, 5, False))
    assert rob.converged and abs(rob.t0 - 36.0) < 0.05
    assert fit_pspl_robust(make_pspl(), band="F087").converged is False


def test_robust_does_not_read_meta():
    from astrai.microlens.fit import fit_pspl_robust

    lc = make_pspl()
    r0 = fit_pspl_robust(lc)
    lc.meta = dict(t0=0.0, u0=2.0, tE=400.0)
    assert fit_pspl_robust(lc) == r0


def test_pair_skips_robust_when_predicate_false():
    from astrai.microlens.fit import fit_pspl_pair

    lc = make_pspl()
    std, rob = fit_pspl_pair(lc, when=lambda f: False)
    assert std == fit_pspl(lc) and rob is None
    std2, rob2 = fit_pspl_pair(lc, when=lambda f: True)
    assert std2 == std and rob2 == fit_pspl_pair(lc)[1]
