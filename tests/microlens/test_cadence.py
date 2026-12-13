import numpy as np

from astrai.microlens.cadence import (
    near_season_edge,
    peak_coverage,
    season_windows,
    truncate,
)
from astrai.microlens.schema import MLLightCurve
from tests.microlens.synth_ml import make_pspl, with_gap


def test_truncate():
    lc = make_pspl()
    out = truncate(lc, 30.0)
    assert out is not lc
    assert len(out.t) < len(lc.t)
    assert out.t.max() <= 30.0
    assert len(out.mag) == len(out.mag_err) == len(out.band) == len(out.t)
    assert out.event_id == lc.event_id
    assert len(lc.t) > len(out.t)  # orijinal değişmedi


def test_truncate_before_first_point():
    lc = make_pspl()
    out = truncate(lc, lc.t.min() - 10.0)
    assert len(out.t) == 0


def test_season_windows_two_seasons():
    a = np.arange(0.0, 72.0, 0.1)
    b = np.arange(172.0, 244.0, 0.1)
    w = season_windows(np.concatenate([a, b]))
    assert len(w) == 2
    assert w[0][0] == a[0] and w[0][1] == a[-1]
    assert w[1][0] == b[0] and w[1][1] == b[-1]


def test_season_windows_empty():
    assert season_windows(np.array([])) == []


def test_peak_coverage_gap():
    lc = make_pspl()
    assert peak_coverage(lc, 36.0, 6.0) > 0.95
    gapped = with_gap(lc, 30.0, 42.0)
    assert 0.0 <= peak_coverage(gapped, 36.0, 6.0) <= 0.05


def test_peak_coverage_edge_cases():
    lc = make_pspl()
    assert peak_coverage(lc, 36.0, 0.0) == 0.0
    empty = MLLightCurve("e", [], [], [], [])
    assert peak_coverage(empty, 36.0, 6.0) == 0.0
    # pencere tamamen veri dışında
    assert peak_coverage(lc, 500.0, 6.0) == 0.0


def test_near_edge():
    w = [(0.0, 72.0), (172.0, 244.0)]
    assert near_season_edge(0.3, w)
    assert near_season_edge(71.8, w)
    assert not near_season_edge(36.0, w)
    assert near_season_edge(100.0, w)  # pencerelerin dışı
    assert near_season_edge(36.0, [])  # pencere yok: dışarıda
