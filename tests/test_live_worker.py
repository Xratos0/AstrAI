import json
import os
import tempfile
from pathlib import Path

import pytest

from api import live_worker
from api.live_worker import run_job
from api.package import build_package


def _fake_ok(tmp_path):
    def run(query, progress=None):
        for code in ("star", "download"):
            progress(code, "start")
            progress(code, "done")
        pdf = tmp_path / "src.pdf"
        pdf.write_bytes(b"%PDF-fake")
        transit = {"target": query, "mission": "Kepler", "detected": False}
        return transit, {}, None, None, str(pdf), None
    return run


def _raising(exc):
    def run(query, progress=None):
        progress("star", "start")
        raise exc
    return run


def _events(path):
    return [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines()]


@pytest.fixture(autouse=True)
def _no_lightkurve(monkeypatch):
    # Hızlı birim testler: lightkurve içe aktarılmaz (gerçek yönlendirme ayrı testte)
    monkeypatch.setattr(live_worker, "_point_lightkurve", lambda tmp: None)
    monkeypatch.setattr(live_worker, "_restore_lightkurve", lambda old: None)


def test_success_writes_package_and_events(tmp_path):
    ev = tmp_path / "ev.jsonl"
    rc = run_job("X-1", "live-x-1", tmp_path / "live", ev, run=_fake_ok(tmp_path))
    assert rc == 0
    evs = _events(ev)
    assert evs[0] == {"event": "step", "code": "star", "state": "start"}
    assert evs[-1] == {"event": "done", "slug": "live-x-1"}
    assert all(e["event"] == "step" for e in evs[:-1])
    d = tmp_path / "live" / "live-x-1"
    pkg = json.loads((d / "package.json").read_text(encoding="utf-8"))
    assert pkg["meta"]["mode"] == "live"
    assert pkg["meta"]["slug"] == "live-x-1"
    assert pkg["llm"] is None
    assert (d / "note.pdf").read_bytes() == b"%PDF-fake"
    assert [p.name for p in (tmp_path / "live").iterdir()] == ["live-x-1"]  # geçici dizin kalmadı


def test_not_found_maps_error(tmp_path):
    ev = tmp_path / "ev.jsonl"
    exc = ValueError("HATA: 'X' için arşivde uygun ışık eğrisi bulunamadı.")
    rc = run_job("X", "live-x", tmp_path / "live", ev, run=_raising(exc))
    assert rc == 1
    assert _events(ev)[-1] == {"event": "error", "code": "not_found"}
    assert not (tmp_path / "live" / "live-x").exists()


def test_network_and_internal_codes(tmp_path):
    ev = tmp_path / "ev1.jsonl"
    assert run_job("X", "s", tmp_path / "live", ev, run=_raising(ConnectionError("x"))) == 1
    assert _events(ev)[-1] == {"event": "error", "code": "network"}
    ev = tmp_path / "ev2.jsonl"
    assert run_job("X", "s", tmp_path / "live", ev, run=_raising(RuntimeError("x"))) == 1
    assert _events(ev)[-1] == {"event": "error", "code": "internal"}


@pytest.mark.parametrize("make", [
    lambda: __import__("requests").exceptions.ReadTimeout("x"),
    lambda: __import__("urllib.error", fromlist=["URLError"]).URLError("x"),
    lambda: TimeoutError("x"),
])
def test_network_variants(tmp_path, make):
    ev = tmp_path / "ev.jsonl"
    run_job("X", "s", tmp_path / "live", ev, run=_raising(make()))
    assert _events(ev)[-1]["code"] == "network"


def test_failure_keeps_previous_result(tmp_path):
    old = tmp_path / "live" / "live-x"
    old.mkdir(parents=True)
    (old / "package.json").write_bytes(b'{"old": true}\n')
    run_job("X", "live-x", tmp_path / "live", tmp_path / "ev.jsonl", run=_raising(RuntimeError("x")))
    assert (old / "package.json").read_bytes() == b'{"old": true}\n'
    assert [p.name for p in (tmp_path / "live").iterdir()] == ["live-x"]


def test_success_replaces_previous_result(tmp_path):
    old = tmp_path / "live" / "live-x"
    old.mkdir(parents=True)
    (old / "package.json").write_bytes(b'{"old": true}\n')
    (old / "stale.txt").write_text("x")
    assert run_job("X", "live-x", tmp_path / "live", tmp_path / "ev.jsonl", run=_fake_ok(tmp_path)) == 0
    assert json.loads((old / "package.json").read_text(encoding="utf-8"))["meta"]["mode"] == "live"
    assert not (old / "stale.txt").exists()
    assert [p.name for p in (tmp_path / "live").iterdir()] == ["live-x"]


def test_temp_cache_removed(tmp_path):
    seen = []

    def run_ok(query, progress=None):
        d = os.environ["XDG_CACHE_HOME"]
        assert Path(d).is_dir() and Path(d).name.startswith("astrai-live-")
        seen.append(d)
        return _fake_ok(tmp_path)(query, progress)

    def run_bad(query, progress=None):
        seen.append(os.environ["XDG_CACHE_HOME"])
        raise RuntimeError("x")

    before = os.environ.get("XDG_CACHE_HOME")
    run_job("X", "a", tmp_path / "live", tmp_path / "e1", run=run_ok)
    run_job("X", "b", tmp_path / "live", tmp_path / "e2", run=run_bad)
    assert len(seen) == 2 and not any(Path(d).exists() for d in seen)
    assert os.environ.get("XDG_CACHE_HOME") == before  # ortam geri alındı


def test_lightkurve_cache_points_into_temp_dir(tmp_path, monkeypatch):
    # Gerçek yönlendirme: lightkurve.conf.cache_dir çalışma sırasında geçici dizinin içinde
    monkeypatch.undo()
    lk = pytest.importorskip("lightkurve")
    before = lk.conf.cache_dir
    seen = {}

    def run(query, progress=None):
        seen["lk"] = lk.conf.cache_dir
        seen["tmp"] = os.environ["XDG_CACHE_HOME"]
        from lightkurve.config import get_cache_dir
        seen["resolved"] = get_cache_dir()
        from astropy.config import get_cache_dir as astropy_cache
        seen["astropy"] = astropy_cache("astroquery")
        raise RuntimeError("x")

    run_job("X", "s", tmp_path / "live", tmp_path / "e", run=run)
    tmp = Path(seen["tmp"]).resolve()
    assert Path(seen["lk"]).resolve() == tmp
    assert Path(seen["resolved"]).resolve() == tmp
    assert tmp in Path(seen["astropy"]).resolve().parents
    assert lk.conf.cache_dir == before


def test_build_package_mode_default():
    t = {"target": "X", "mission": "Kepler", "detected": False}
    pkg = build_package(t, {}, None, None, {"slug": "x"})
    assert pkg["meta"]["mode"] == "recorded"
    assert build_package(t, {}, None, None, {"slug": "x"}, mode="live")["meta"]["mode"] == "live"
