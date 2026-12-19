import numpy as np
import pytest

from astrai.habitability import constants as C
from astrai.habitability import physics as P


def arr(x, n=50):
    return np.full(n, float(x))


def test_seff_sun():
    assert P.seff(np.array([5780.0]), "runaway_greenhouse")[0] == pytest.approx(1.107)
    assert P.seff(np.array([5780.0]), "maximum_greenhouse")[0] == pytest.approx(0.356)


def test_seff_unknown_boundary():
    with pytest.raises(KeyError):
        P.seff(np.array([5780.0]), "nope")


def test_kopparapu_coefficients_match_paper_table1():
    assert C.KOPPARAPU_2014["recent_venus"] == (1.776, 2.136e-4, 2.533e-8, -1.332e-11, -3.097e-15)
    assert C.KOPPARAPU_2014["runaway_greenhouse"] == (1.107, 1.332e-4, 1.580e-8, -8.308e-12, -1.931e-15)
    assert C.KOPPARAPU_2014["maximum_greenhouse"] == (0.356, 6.171e-5, 1.698e-9, -3.198e-12, -5.575e-16)
    assert C.KOPPARAPU_2014["early_mars"] == (0.320, 5.547e-5, 1.526e-9, -2.874e-12, -5.011e-16)
    assert C.TEFF_RANGE == (2600.0, 7200.0)


def test_earth_in_conservative_hz():
    assert P.p_in_hz(arr(1.0), arr(5772.0), "conservative") == 1.0


def test_venus_flux_outside_both_and_s1p5_only_optimistic():
    assert P.p_in_hz(arr(1.91), arr(5772.0), "conservative") == 0.0
    assert P.p_in_hz(arr(1.91), arr(5772.0), "optimistic") == 0.0
    assert P.p_in_hz(arr(1.5), arr(5772.0), "conservative") == 0.0
    assert P.p_in_hz(arr(1.5), arr(5772.0), "optimistic") == 1.0


def test_p_in_hz_unknown_kind():
    with pytest.raises(ValueError):
        P.p_in_hz(arr(1.0), arr(5772.0), "x")


def test_hz_extrapolated_focus2():
    assert P.hz_extrapolated(arr(5772.0)) is False
    assert P.hz_extrapolated(arr(2400.0)) is True
    assert P.hz_extrapolated(arr(7500.0)) is True
    # sınır dışı yıldızda HZ yine hesaplanır (NaN değil)
    p = P.p_in_hz(arr(0.3), arr(2400.0), "optimistic")
    assert 0.0 <= p <= 1.0


def test_insolation_fallback_order():
    a, lum, rs, te = arr(2.0), arr(4.0), arr(1.0), arr(5772.0)
    S, how = P.insolation(arr(7.0), a, lum, rs, te)
    assert how == "insol" and S[0] == 7.0
    S, how = P.insolation(None, a, lum, rs, te)
    assert how == "lum_a2" and S[0] == pytest.approx(1.0)
    S, how = P.insolation(None, a, None, rs, te)
    assert how == "rstar_teff_a2" and S[0] == pytest.approx(0.25)
    S, how = P.insolation(None, None, lum, rs, te)
    assert S is None and how == "none"
    S, how = P.insolation(None, a, None, None, te)
    assert S is None and how == "none"
    S, how = P.insolation(None, a, None, rs, None)
    assert S is None and how == "none"


def test_rocky_limit_earth():
    assert P.rocky_radius_limit(np.array([1.0]))[0] == pytest.approx(1.07)


def test_p_rocky_branches():
    p, fl = P.p_rocky(arr(1.0), arr(1.0), False)
    assert p == 1.0 and fl == set()
    p, fl = P.p_rocky(arr(1.5), arr(1.0), False)
    assert p == 0.0
    p, fl = P.p_rocky(arr(1.5), None, False)
    assert p == 1.0 and fl == set()
    p, fl = P.p_rocky(arr(1.7), None, False)
    assert p == 0.0
    p, fl = P.p_rocky(None, arr(2.0), False)
    assert p == 1.0 and "msini_only" not in fl
    p, fl = P.p_rocky(None, arr(2.0), True)
    assert p == 1.0 and "msini_only" in fl
    p, fl = P.p_rocky(None, arr(5.0), True)
    assert p == 0.0
    assert P.p_rocky(None, None, False) == (None, set())
    assert "üst" in P.MSINI_REASON and "yaşan" not in P.MSINI_REASON.lower()


def test_p_subneptune_zone():
    assert P.p_subneptune_zone(arr(2.0)) == 1.0
    assert P.p_subneptune_zone(arr(1.6)) == 0.0
    assert P.p_subneptune_zone(arr(2.5)) == 1.0
    assert P.p_subneptune_zone(arr(3.0)) == 0.0
    assert P.p_subneptune_zone(None) is None


def test_teq_earth():
    t = P.teq(arr(5772.0), arr(1.0), arr(1.0))
    assert t[0] == pytest.approx(278.0, abs=2.0)
    assert P.teq(arr(5772.0), arr(1.0), arr(1.0), albedo=0.3)[0] < t[0]
