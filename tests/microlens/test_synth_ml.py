import numpy as np
import pytest

from tests.microlens.synth_ml import (
    add_outlier,
    make_binary_star,
    make_flat,
    make_planetary,
    make_pspl,
    make_variable,
    paczynski,
    with_gap,
)


def test_paczynski_value():
    assert paczynski(np.array([0.1]))[0] == pytest.approx(10.0375, rel=1e-4)


def test_pspl_peak_mag():
    lc = make_pspl(noise_mag=0.0)
    i = int(np.argmin(np.abs(lc.t - 36.0)))
    assert lc.mag[i] == pytest.approx(20 - 2.5 * np.log10(10.0375), abs=1e-3)
    assert np.all(lc.mag_err > 0)


def test_planetary_differs_from_pspl():
    base = make_pspl(noise_mag=0.0)
    pl = make_planetary(noise_mag=0.0)
    assert np.max(np.abs(pl.mag - base.mag)) > 0.05


def test_binary_star_differs_from_pspl():
    base = make_pspl(noise_mag=0.0)
    bs = make_binary_star(noise_mag=0.0)
    assert np.max(np.abs(bs.mag - base.mag)) > 0.05


def test_cadence_and_length():
    lc = make_pspl()
    assert abs(len(lc.t) - int(72 * 1440 / 12.1)) <= 1
    assert np.diff(lc.t)[0] == pytest.approx(12.1 / 1440)


def test_seed_reproducible():
    assert np.array_equal(make_pspl(seed=3).mag, make_pspl(seed=3).mag)
    assert not np.array_equal(make_pspl(seed=3).mag, make_pspl(seed=4).mag)


def test_variable_and_flat():
    v = make_variable(noise_mag=0.0)
    assert np.ptp(v.mag) == pytest.approx(0.6, abs=0.01)
    f = make_flat(noise_mag=0.0)
    assert np.ptp(f.mag) == 0.0


def test_outlier_and_gap_do_not_mutate():
    lc = make_pspl(noise_mag=0.0)
    before = lc.mag.copy()
    out = add_outlier(lc, 10, delta_mag=-1.0)
    assert out.mag[10] == pytest.approx(lc.mag[10] - 1.0)
    assert np.array_equal(lc.mag, before)
    g = with_gap(lc, 30.0, 40.0)
    assert len(g.t) < len(lc.t)
    assert not np.any((g.t >= 30.0) & (g.t <= 40.0))
    assert len(lc.t) == len(before)
