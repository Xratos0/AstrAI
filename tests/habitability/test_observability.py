import math

import pytest

from astrai.habitability import observability as O
from astrai.habitability import physics as P


def _tsm(rade, mass=2.0, teq=500.0, rstar=0.5, jmag=10.0):
    return O.tsm(rade, mass, teq, rstar, jmag)


@pytest.mark.parametrize("rade,scale", [(1.0, 0.190), (2.0, 1.26), (3.0, 1.28), (5.0, 1.15)])
def test_tsm_scale_bins(rade, scale):
    expected = scale * rade**3 * 500.0 / (2.0 * 0.5**2) * 10 ** (-10.0 / 5)
    assert _tsm(rade) == pytest.approx(expected)


def test_tsm_no_mass_none():
    assert O.tsm(1.0, None, 500.0, 0.5, 10.0) is None
    assert O.tsm(1.0, float("nan"), 500.0, 0.5, 10.0) is None
    assert O.TSM_NO_MASS_FLAG == "tsm_no_mass"


def test_tsm_outside_calibration_none():
    assert _tsm(12.0) is None


def test_esm_positive_finite():
    v = O.esm(1.0, 0.12, 400.0, 2566.0, 10.3)
    assert v is not None and v > 0 and math.isfinite(v)


def test_esm_missing_input_none():
    assert O.esm(1.0, 0.12, 400.0, 2566.0, None) is None


def test_jwst_observable_threshold():
    assert O.jwst_observable(1.0, 11.0, None) is True
    assert O.jwst_observable(1.0, 9.0, None) is False
    assert O.jwst_observable(3.0, 91.0, None) is True
    assert O.jwst_observable(3.0, 89.0, None) is False
    assert O.jwst_observable(1.0, None, 8.0) is True
    assert O.jwst_observable(1.0, 9.0, 7.0) is False
    assert O.jwst_observable(3.0, 50.0, 20.0) is False  # ESM yolu yalnızca rade < 1.5


def test_jwst_observable_boundaries_kempton():
    # Kempton vd. 2018: TSM eşiğin "üstünde" (kesin >); ESM ≥ 7,5
    assert O.jwst_observable(1.0, 10.0, None) is False
    assert O.jwst_observable(3.0, 90.0, None) is False
    assert O.jwst_observable(1.0, None, 7.5) is True


def test_tsm_nonpositive_inputs_none():
    assert O.tsm(0.0, 1.0, 500.0, 0.5, 10.0) is None
    assert O.tsm(-1.0, 1.0, 500.0, 0.5, 10.0) is None
    assert O.tsm(1.0, 1.0, 0.0, 0.5, 10.0) is None
    assert O.tsm(1.0, 1.0, -5.0, 0.5, 10.0) is None


def test_tsm_reference_value():
    # TRAPPIST-1 b, yayımlanmış parametreler (sabit girdiler)
    teq = float(P.teq(2566.0, 0.1192, 0.01154, albedo=0.0))
    val = O.tsm(1.116, 1.374, teq, 0.1192, 11.354)
    assert 10 < val < 60
    assert val == pytest.approx(PINNED_TSM, rel=1e-6)


PINNED_TSM = 28.83581577616397  # bir kez hesaplandı (2026-12-19), kaynak: bu test girdileri
