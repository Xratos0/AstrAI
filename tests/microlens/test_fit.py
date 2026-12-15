import inspect

import numpy as np

from astrai.microlens.fit import PSPLFit, fit_pspl
from astrai.microlens.schema import MLLightCurve
from tests.microlens.synth_ml import make_flat, make_pspl


def test_recovers_pspl():
    f = fit_pspl(make_pspl(u0=0.1, tE=20, noise_mag=0.01))
    assert f.converged
    assert abs(f.t0 - 36.0) < 0.05
    assert abs(f.u0 - 0.1) < 0.01
    assert abs(f.tE / 20.0 - 1.0) < 0.05
    assert f.delta_chi2 > 1000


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

    lc = make_pspl(u0=0.1, tE=20, noise_mag=0.01)
    f = fit_pspl(lc)
    data = mm.MulensData([lc.t, lc.mag, lc.mag_err], phot_fmt="mag")
    model = mm.Model(dict(t_0=f.t0, u_0=f.u0, t_E=f.tE))
    ev = mm.Event(datasets=data, model=model)
    assert abs(ev.get_chi2() - f.chi2) / f.chi2 < 1e-6
    fs, fb = ev.get_flux_for_dataset(0)
    assert abs(float(np.ravel(fs)[0]) - f.fs) / abs(f.fs) < 1e-6
    assert abs(float(fb) - f.fb) <= 1e-6 * abs(f.fs) + 1e-9
