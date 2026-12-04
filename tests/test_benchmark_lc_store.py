"""benchmark.lc_store: akış modu indirme ve dev önbelleği (ağsız, sahte indirme)."""
import os
from pathlib import Path

import numpy as np
import pytest

from benchmark import lc_store
from tests.synth import make_lc, with_centroids

N_SEG, N_PTS = 18, 3600


def _fake_segments(n_seg=N_SEG, n_pts=N_PTS):
    segs = []
    for i in range(n_seg):
        lc = make_lc(period=5.0, depth=0.01, dur_hours=3.0, baseline=n_pts * 29.4 / 1440.0,
                     noise=1e-4, seed=i)
        lc = lc[:n_pts]
        lc.time = lc.time + 100.0 * i
        lc = with_centroids(lc, seed=i)
        lc.flux = lc.flux.value * 5.0e4
        segs.append(lc)
    return segs


def _make_fake(record, segs=None, fail=False):
    def fake(target, download_dir=None):
        record.append((target, download_dir))
        Path(download_dir, "raw.fits").write_bytes(b"x" * 1000)
        if fail:
            raise RuntimeError("indirme hatası")
        return (segs if segs is not None else _fake_segments(2, 50)), "Kepler"
    return fake


def test_raw_download_dir_removed_after_success(monkeypatch, tmp_path):
    rec = []
    monkeypatch.setattr(lc_store, "fetch_light_curves", _make_fake(rec))
    lc_store.get_segments(1, tmp_path)
    assert rec[0][0] == "KIC 1"
    assert not os.path.exists(rec[0][1])


def test_raw_download_dir_removed_after_failure(monkeypatch, tmp_path):
    rec = []
    monkeypatch.setattr(lc_store, "fetch_light_curves", _make_fake(rec, fail=True))
    with pytest.raises(RuntimeError):
        lc_store.get_segments(1, tmp_path)
    assert not os.path.exists(rec[0][1])
    assert list(tmp_path.iterdir()) == []


def test_cache_roundtrip_preserves_arrays(monkeypatch, tmp_path):
    segs = _fake_segments()
    rec = []
    monkeypatch.setattr(lc_store, "fetch_light_curves", _make_fake(rec, segs))
    first, m1 = lc_store.get_segments(42, tmp_path)
    again, m2 = lc_store.get_segments(42, tmp_path)
    assert len(rec) == 1  # ikinci çağrı önbellekten
    assert m1 == m2 == "Kepler" and isinstance(m2, str)
    assert len(again) == N_SEG
    for orig, new in zip(segs, again):
        np.testing.assert_array_equal(new.time.value, orig.time.value)
        np.testing.assert_allclose(new.flux.value, orig.flux.value, rtol=1e-6)
        np.testing.assert_allclose(new.flux_err.value, orig.flux_err.value, rtol=1e-6)
        np.testing.assert_allclose(new["centroid_col"].value if hasattr(new["centroid_col"], "value")
                                   else new["centroid_col"], orig["centroid_col"].value
                                   if hasattr(orig["centroid_col"], "value") else orig["centroid_col"],
                                   rtol=1e-6)
        assert "centroid_row" in new.columns


def test_cache_file_is_small(monkeypatch, tmp_path):
    monkeypatch.setattr(lc_store, "fetch_light_curves", _make_fake([], _fake_segments()))
    lc_store.get_segments(7, tmp_path)
    f = tmp_path / f"KIC7_v{lc_store.CACHE_VERSION}.npz"
    assert f.exists()
    assert f.stat().st_size <= 2.5 * 1024 * 1024
    assert [p.name for p in tmp_path.iterdir()] == [f.name]  # geçici dosya kalmadı


def test_old_cache_version_ignored(monkeypatch, tmp_path):
    (tmp_path / "KIC1_v0.npz").write_bytes(b"eski")
    rec = []
    monkeypatch.setattr(lc_store, "fetch_light_curves", _make_fake(rec))
    lc_store.get_segments(1, tmp_path)
    assert len(rec) == 1


def test_no_cache_dir_leaves_nothing(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    rec = []
    monkeypatch.setattr(lc_store, "fetch_light_curves", _make_fake(rec))
    segs, mission = lc_store.get_segments(1, None)
    assert mission == "Kepler" and len(segs) == 2
    assert list(tmp_path.iterdir()) == []
    assert not os.path.exists(rec[0][1])


def test_missing_centroids_become_nan(monkeypatch, tmp_path):
    segs = [make_lc(5.0, 0.01, 3.0, baseline=10.0)]
    monkeypatch.setattr(lc_store, "fetch_light_curves", _make_fake([], segs))
    lc_store.get_segments(3, tmp_path)
    out, _ = lc_store.get_segments(3, tmp_path)
    assert np.isnan(np.asarray(out[0]["centroid_col"].value if hasattr(out[0]["centroid_col"], "value")
                               else out[0]["centroid_col"])).all()


def _col(seg, name):
    c = seg[name]
    return np.asarray(c.value if hasattr(c, "value") else c)


def test_masked_values_become_nan(monkeypatch, tmp_path):
    from astropy.utils.masked import Masked
    import astropy.units as u
    import lightkurve as lk
    t = np.arange(3, dtype=float)
    flux = Masked(np.array([1.0, 2.0, 3.0]) * u.electron / u.s, mask=[False, True, False])
    lc = lk.LightCurve(time=t, flux=flux)
    lc["centroid_col"] = Masked(np.array([5.0, 6.0, 7.0]), mask=[False, False, True])
    monkeypatch.setattr(lc_store, "fetch_light_curves", _make_fake([], [lc]))
    for _ in range(2):  # taze ve önbellekli
        out, _m = lc_store.get_segments(5, tmp_path)
        f = np.asarray(out[0].flux.value, dtype=float)
        assert np.isnan(f[1]) and f[0] == 1.0 and f[2] == 3.0
        c = _col(out[0], "centroid_col").astype(float)
        assert np.isnan(c[2]) and c[0] == 5.0 and c[1] == 6.0


def test_rmtree_retried_after_one_failure(monkeypatch, tmp_path):
    rec = []
    monkeypatch.setattr(lc_store, "fetch_light_curves", _make_fake(rec))
    monkeypatch.setattr(lc_store, "RMTREE_WAIT", 0)
    real = lc_store.shutil.rmtree
    calls = []

    def flaky(p, *a, **k):
        calls.append(p)
        if len(calls) == 1:
            raise PermissionError("açık tutamaç")
        return real(p, *a, **k)

    monkeypatch.setattr(lc_store.shutil, "rmtree", flaky)
    lc_store.get_segments(1, None)
    assert len(calls) == 2
    assert not os.path.exists(rec[0][1])


def test_rmtree_always_failing_warns_not_crashes(monkeypatch):
    rec = []
    monkeypatch.setattr(lc_store, "fetch_light_curves", _make_fake(rec))
    monkeypatch.setattr(lc_store, "RMTREE_WAIT", 0)

    def boom(p, *a, **k):
        raise PermissionError("kilitli")

    monkeypatch.setattr(lc_store.shutil, "rmtree", boom)
    try:
        with pytest.warns(UserWarning, match="silinemedi") as w:
            segs, _ = lc_store.get_segments(1, None)
        assert len(segs) == 2
        assert any(rec[0][1] in str(x.message) for x in w)
    finally:
        monkeypatch.undo()
        import shutil
        shutil.rmtree(rec[0][1], ignore_errors=True)


@pytest.mark.parametrize("use_cache", [True, False])
def test_fresh_and_cached_segments_identical(monkeypatch, tmp_path, use_cache):
    segs = _fake_segments(3, 200)
    monkeypatch.setattr(lc_store, "fetch_light_curves", _make_fake([], segs))
    cd = tmp_path if use_cache else None
    fresh, _ = lc_store.get_segments(9, cd)
    if not use_cache:
        cd = tmp_path
        lc_store.get_segments(9, cd)  # önbelleği doldur
    cached, _ = lc_store.get_segments(9, cd)
    assert len(fresh) == len(cached) == 3
    for a, b in zip(fresh, cached):
        np.testing.assert_array_equal(a.time.value, b.time.value)
        np.testing.assert_array_equal(a.flux.value, b.flux.value)
        np.testing.assert_array_equal(_col(a, "centroid_col"), _col(b, "centroid_col"))
        np.testing.assert_array_equal(_col(a, "centroid_row"), _col(b, "centroid_row"))


def test_reloaded_segments_work_with_centroid_test(monkeypatch, tmp_path):
    import transit_analyzer as ta
    segs = []
    for i in range(2):
        lc = make_lc(3.0, 0.01, 3.0, baseline=60.0, seed=i)
        segs.append(with_centroids(lc, shift_px=0.2, period=3.0, t0=1.3, dur_hours=3.0, seed=i))
    monkeypatch.setattr(lc_store, "fetch_light_curves", _make_fake([], segs))
    lc_store.get_segments(11, tmp_path)
    out, mission = lc_store.get_segments(11, tmp_path)  # önbellekten
    res = ta.centroid_test(out, 3.0, 1.3, 0.125, mission)
    assert "TEST EDİLEMEDİ" not in res["status"]
    assert res["status"] != ta.UNTESTED
