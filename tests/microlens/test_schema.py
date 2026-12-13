import numpy as np
import pytest

from astrai.microlens.schema import MLClass, MLLightCurve, class_from_lens


def test_lightcurve_sorts_and_drops_nonfinite():
    lc = MLLightCurve(
        event_id="e1",
        t=[3.0, 1.0, 2.0, 4.0],
        mag=[19.0, 18.0, np.nan, 20.0],
        mag_err=[0.1, 0.1, 0.1, 0.1],
        band=["W146", "W146", "W146", "F087"],
    )
    assert list(lc.t) == [1.0, 3.0, 4.0]
    assert list(lc.mag) == [18.0, 19.0, 20.0]
    assert list(lc.band) == ["W146", "W146", "F087"]
    assert len(lc.mag_err) == 3


def test_lightcurve_length_mismatch():
    with pytest.raises(ValueError):
        MLLightCurve("e", [1.0, 2.0], [1.0], [0.1, 0.1], ["a", "a"])


def test_class_from_lens():
    assert class_from_lens(1, None, False) == MLClass.SINGLE_LENS
    assert class_from_lens(2, 0.001, False) == MLClass.PLANETARY_ANOMALY
    assert class_from_lens(2, 0.3, False) == MLClass.BINARY_STAR
    assert class_from_lens(2, None, False) == MLClass.BINARY_STAR
    assert class_from_lens(1, None, True) == MLClass.VARIABLE_OR_ARTIFACT
    with pytest.raises(ValueError):
        class_from_lens(3, 0.1, False)
