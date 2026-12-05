"""Normal mod hızı: paralel indirme (zaman sıralı) ve tembel TPF."""
import os
import random
import threading
import time
from types import SimpleNamespace

import numpy as np

import pytest

import transit_analyzer as ta
from synth import make_lc

SUN = {"teff_k": 5778.0, "radius_srad": 1.0, "mass_smass": 1.0, "logg": 4.44, "is_fallback": False}


class _Seg:
    def __init__(self, start):
        self.start = start
        self.time = SimpleNamespace(value=np.array([start, start + 0.5]))


class _Row:
    def __init__(self, start, fail=False, delay=0.0):
        self.start, self.fail, self.delay = start, fail, delay
        self.dirs = []

    def download(self, download_dir=None):
        time.sleep(self.delay)
        self.dirs.append(download_dir)
        if self.fail:
            raise RuntimeError("indirme hatası")
        return _Seg(self.start)


class _Search:
    def __init__(self, rows):
        self.rows = rows

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, i):
        return self.rows[i]


def _patch_search(monkeypatch, rows):
    monkeypatch.setattr(ta.lk, "search_lightcurve", lambda *a, **k: _Search(rows))


def test_parallel_download_preserves_time_order(monkeypatch):
    rng = random.Random(1)
    starts = [5.0, 1.0, 4.0, 0.0, 3.0, 2.0]
    rows = [_Row(s, delay=rng.uniform(0.0, 0.2)) for s in starts]
    _patch_search(monkeypatch, rows)
    segs, mission = ta.fetch_light_curves("X", download_dir="D")
    assert mission == "Kepler"
    assert len(segs) == 6
    assert [s.start for s in segs] == sorted(starts)
    assert [r.dirs for r in rows] == [[os.path.join("D", f"seg{i:02d}")] for i in range(6)]


def test_parallel_download_is_concurrent(monkeypatch):
    rows = [_Row(float(i), delay=0.3) for i in range(4)]
    _patch_search(monkeypatch, rows)
    t0 = time.perf_counter()
    ta.fetch_light_curves("X", download_dir="D")
    assert time.perf_counter() - t0 < 0.9  # sıralı olsaydı >= 1.2 s


class _FlakyRow(_Row):
    """İlk n çağrı başarısız, sonra başarılı."""

    def __init__(self, start, fail_times):
        super().__init__(start)
        self.fail_times, self.calls = fail_times, 0

    def download(self, download_dir=None):
        self.calls += 1
        if self.calls <= self.fail_times:
            raise RuntimeError("geçici hata")
        return super().download(download_dir)


def test_failed_segment_is_retried_once_and_all_returned(monkeypatch):
    rows = [_Row(2.0), _FlakyRow(1.0, 1), _Row(0.0)]
    _patch_search(monkeypatch, rows)
    segs, _ = ta.fetch_light_curves("X")
    assert [s.start for s in segs] == [0.0, 1.0, 2.0]
    assert rows[1].calls == 2


def test_persistent_failure_raises_with_count(monkeypatch):
    rows = [_Row(0.0), _Row(1.0, fail=True), _Row(2.0), _Row(3.0, fail=True)]
    _patch_search(monkeypatch, rows)
    with pytest.raises(RuntimeError, match=r"2/4 segment"):
        ta.fetch_light_curves("X")


def test_all_downloads_failing_raises(monkeypatch):
    _patch_search(monkeypatch, [_Row(0.0, fail=True), _Row(1.0, fail=True)])
    with pytest.raises(RuntimeError, match=r"2/2 segment"):
        ta.fetch_light_curves("X")


def test_no_signal_normal_mode_never_fetches_tpf(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    lc = make_lc(3.0, 0.0, 3.0, noise=1e-4, seed=5)
    monkeypatch.setattr(ta, "fetch_light_curves", lambda target: ([lc], "Kepler"))

    def boom(target, mission):
        raise AssertionError("fetch_tpf çağrılmamalı")

    monkeypatch.setattr(ta, "fetch_tpf", boom)
    cube_calls = []  # sağlayıcı istisnaları yutulduğundan çağrı kaydıyla doğrulanır
    monkeypatch.setattr(ta, "load_tpf_cubes", lambda *a, **k: cube_calls.append(a) or [])
    res = ta.analyze_target("SYN-FLAT", stellar_data=dict(SUN))
    assert res["detected"] is False
    assert cube_calls == []


def test_detected_normal_mode_fetches_tpf_once(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    lc = make_lc(3.0, 0.01, 3.0)
    monkeypatch.setattr(ta, "fetch_light_curves", lambda target: ([lc], "Kepler"))
    calls = []
    monkeypatch.setattr(ta, "fetch_tpf", lambda target, mission: calls.append((target, mission)))
    cube_calls = []
    monkeypatch.setattr(ta, "load_tpf_cubes", lambda target, mission, **kw: cube_calls.append((target, mission)) or [])
    res = ta.analyze_target("SYN-HJ", stellar_data=dict(SUN))
    assert res["detected"]
    assert calls == [("SYN-HJ", "Kepler")]
    assert cube_calls == [("SYN-HJ", "Kepler")]  # fark görüntüsü küpleri bir kez
    assert res["centroid_method"] == "light_curve"  # küp yok -> ışık eğrisi sonucu korunur


def test_fast_mode_has_no_difference_image_provider(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    lc = make_lc(3.0, 0.01, 3.0)
    monkeypatch.setattr(ta, "fetch_light_curves", lambda target: ([lc], "Kepler"))
    cube_calls = []  # sağlayıcı istisnaları yutulduğundan çağrı kaydıyla doğrulanır
    monkeypatch.setattr(ta, "load_tpf_cubes", lambda *a, **k: cube_calls.append(a) or [])
    res = ta.analyze_target("SYN-HJ", stellar_data=dict(SUN), fast=True)
    assert res["detected"] and res["centroid_method"] == "light_curve"
    assert cube_calls == []  # hızlı modda piksel küpü indirilmez


def test_chunked_bls_matches_single_call():
    from astropy.timeseries import BoxLeastSquares
    t, f, dy = ta._arrays(make_lc(3.0, 0.01, 3.0, baseline=120.0))
    periods = ta._period_grid(0.5, 20.0, 120.0)
    assert len(periods) > 4 * ta._BLS_MIN_CHUNK
    ref = BoxLeastSquares(t, f, dy).power(periods, ta.SHORT_DURATIONS, oversample=3)
    got = ta._bls_power(t, f, dy, periods, ta.SHORT_DURATIONS, oversample=3)
    for k in ta._BLS_FIELDS:
        np.testing.assert_array_equal(np.asarray(getattr(ref, k)), getattr(got, k))


def test_parallel_download_restores_stdout(monkeypatch):
    import sys

    class _Clobber(_Row):
        def download(self, download_dir=None):
            sys.stdout = open("NUL" if sys.platform == "win32" else "/dev/null", "w")  # lightkurve yarışı
            sys.stdout.close()
            return super().download(download_dir)

    before = sys.stdout
    _patch_search(monkeypatch, [_Clobber(float(i)) for i in range(3)])
    ta.fetch_light_curves("X")
    assert sys.stdout is before


def test_concurrent_fetches_survive_stdout_clobbering(monkeypatch):
    import sys
    import threading

    class _Clobber(_Row):
        def download(self, download_dir=None):
            sys.stdout = open("NUL" if sys.platform == "win32" else "/dev/null", "w")
            sys.stdout.close()
            return super().download(download_dir)

    _patch_search(monkeypatch, [_Clobber(float(i), delay=0.05) for i in range(4)])
    out, errs = [], []

    def work():
        try:
            out.append(len(ta.fetch_light_curves("X")[0]))
        except Exception as e:  # noqa: BLE001
            errs.append(e)

    ths = [threading.Thread(target=work) for _ in range(2)]
    [t.start() for t in ths]
    [t.join() for t in ths]
    assert not errs and out == [4, 4]
    assert not sys.stdout.closed
    print("ok")


class _DirRow(_Row):
    """astroquery gibi: aynı yıldızın çeyrekleri aynı dizin adını exist_ok olmadan oluşturur."""

    def download(self, download_dir=None):
        os.makedirs(os.path.join(download_dir, "mastDownload", "Kepler", "obsdir"))
        time.sleep(0.05)
        return super().download(download_dir)


def test_download_dir_uses_distinct_subdirs(monkeypatch, tmp_path):
    _patch_search(monkeypatch, [_DirRow(float(i)) for i in range(4)])
    segs, _ = ta.fetch_light_curves("X", download_dir=str(tmp_path))
    assert len(segs) == 4


def test_no_download_dir_downloads_sequentially(monkeypatch):
    state = {"now": 0, "max": 0}
    lock = threading.Lock()

    class _Counting(_Row):
        def download(self, download_dir=None):
            with lock:
                state["now"] += 1
                state["max"] = max(state["max"], state["now"])
            time.sleep(0.05)
            with lock:
                state["now"] -= 1
            return super().download(download_dir)

    _patch_search(monkeypatch, [_Counting(float(i)) for i in range(4)])
    segs, _ = ta.fetch_light_curves("X")
    assert len(segs) == 4 and state["max"] == 1


def test_cp1252_stdout_swap_does_not_break_reporting(monkeypatch):
    import sys

    class _Swap(_FlakyRow):
        def download(self, download_dir=None):
            sys.stdout = open(os.devnull, "w", encoding="cp1252")  # lightkurve suppress_stdout benzeri
            return super().download(download_dir)

    before = sys.stdout
    rows = [_Swap(1.0, 1), _Swap(0.0, 0)]
    _patch_search(monkeypatch, rows)
    segs, _ = ta.fetch_light_curves("X", download_dir="D")
    assert len(segs) == 2
    assert sys.stdout is not None and not sys.stdout.closed
    sys.stdout = before


def test_parallel_downloads_with_lightkurve_stdout_suppression_do_not_fail(monkeypatch, capsys):
    """Gerçek lightkurve suppress_stdout dekoratörü iş parçacıklarında iç içe geçince birinin devnull'u
    kapanırken diğeri ona yazıyordu ("I/O operation on closed file") -> her segment gereksiz yere yeniden indirildi."""
    from lightkurve.utils import suppress_stdout

    class _PrintingRow(_Row):
        def __init__(self, start):
            super().__init__(start)
            self.calls = 0

        @suppress_stdout
        def download(self, download_dir=None):
            self.calls += 1
            for _ in range(20):  # astroquery "Downloading URL ..." satırları gibi
                print("Downloading URL ...")
                time.sleep(0.002)
            return _Seg(self.start)

    with capsys.disabled():  # gerçek konsol akışı: yakalama nesnesi yarışı gizliyor
        for _ in range(3):
            rows = [_PrintingRow(float(i)) for i in range(8)]
            _patch_search(monkeypatch, rows)
            segs, _ = ta.fetch_light_curves("X", download_dir="D")
            assert len(segs) == 8
            assert [r.calls for r in rows] == [1] * 8, "yarış nedeniyle yeniden indirme yapıldı"


def test_tess_normal_mode_has_no_difference_image_provider(monkeypatch, tmp_path):
    """Fark görüntüsü eşikleri yalnız Kepler için kalibre; TESS ışık eğrisi centroid'inde kalır."""
    monkeypatch.chdir(tmp_path)
    lc = make_lc(3.0, 0.01, 3.0)
    monkeypatch.setattr(ta, "fetch_light_curves", lambda target: ([lc], "TESS"))
    monkeypatch.setattr(ta, "fetch_tpf", lambda target, mission: None)
    cube_calls = []
    monkeypatch.setattr(ta, "load_tpf_cubes", lambda *a, **k: cube_calls.append(a) or [])
    res = ta.analyze_target("SYN-HJ", stellar_data=dict(SUN))
    assert res["detected"] and res["centroid_method"] == "light_curve"
    assert cube_calls == []
