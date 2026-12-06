"""api/main.py: canlı analiz uç noktaları (sahte işçi komutlu gerçek LiveJobs)."""
import json
import subprocess
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.live_jobs import LiveJobs
from api.main import create_app

FAKE = str(Path(__file__).resolve().parent / "fake_live_worker.py")


def _fake(mode):
    def command(target, slug, events):
        return [sys.executable, FAKE, mode, str(events)]
    return command


def _package(target="Kepler 5", generated_at="2026-02-01T00:00:00Z", status="fp_suspect"):
    return {"verdict": {"status_code": status}, "meta": {"slug": "x", "target": target, "mission": "Kepler",
                     "generated_at": generated_at, "mode": "live"}}


@pytest.fixture
def env(tmp_path):
    made = []

    def make(mode="ok"):
        live = tmp_path / "live"
        jobs = LiveJobs(live, tmp_path / "events", command=_fake(mode))
        made.append(jobs)
        return TestClient(create_app(tmp_path / "demo", live, jobs)), live, jobs

    yield make
    for j in made:  # asılı kalan sahte süreçler testten sonra öldürülür
        if j._current:
            j.cancel(j._current)


def _wait_state(client, job_id, want, timeout=15.0):
    end = time.time() + timeout
    while time.time() < end:
        s = client.get(f"/api/live/{job_id}").json()
        if s["state"] == want:
            return s
        time.sleep(0.05)
    raise AssertionError(f"{want} olmadı: {s}")


def test_start_poll_and_listing(env):
    client, live, _ = env("ok")
    r = client.post("/api/live", json={"target": "Kepler 5"})
    assert r.status_code == 202
    body = r.json()
    assert body["slug"] == "live-kepler-5"
    _wait_state(client, body["job_id"], "done")
    # sahte işçi paket yazmaz; paketi biz koyarız
    (live / "live-kepler-5").mkdir()
    (live / "live-kepler-5" / "package.json").write_text(json.dumps(_package()), encoding="utf-8")
    items = client.get("/api/targets").json()
    live_items = [i for i in items if i["source"] == "live"]
    assert live_items == [{"slug": "live-kepler-5", "target": "Kepler 5", "mission": "Kepler",
                           "role": None, "source": "live", "status_code": "fp_suspect",
                           "generated_at": "2026-02-01T00:00:00Z"}]
    assert client.get("/api/targets/live-kepler-5").json() == _package()


def test_live_package_not_cached(env):
    client, live, _ = env("ok")
    d = live / "live-x"
    d.mkdir(parents=True)
    (d / "package.json").write_text(json.dumps({"v": 1}), encoding="utf-8")
    assert client.get("/api/targets/live-x").json() == {"v": 1}
    (d / "package.json").write_text(json.dumps({"v": 2}), encoding="utf-8")
    assert client.get("/api/targets/live-x").json() == {"v": 2}
    (d / "note.pdf").write_bytes(b"%PDF-1.4 a")
    assert client.get("/api/targets/live-x/files/pdf").content == b"%PDF-1.4 a"
    (d / "note.pdf").write_bytes(b"%PDF-1.4 b")
    assert client.get("/api/targets/live-x/files/pdf").content == b"%PDF-1.4 b"
    assert client.get("/api/targets/live-yok").status_code == 404
    assert client.get("/api/targets/live-x/files/exe").status_code == 404


def test_listing_skips_hidden_and_sorts(env):
    client, live, _ = env("ok")
    for name, ts in (("live-a", "2026-01-01T00:00:00Z"), ("live-b", "2026-03-01T00:00:00Z"),
                     (".tmp-live-c-1", "2026-09-01T00:00:00Z"), (".old-live-d-1", "2026-09-01T00:00:00Z")):
        (live / name).mkdir(parents=True)
        (live / name / "package.json").write_text(json.dumps(_package(name, ts)), encoding="utf-8")
    slugs = [i["slug"] for i in client.get("/api/targets").json() if i["source"] == "live"]
    assert slugs == ["live-b", "live-a"]


def test_busy_then_new_start(env):
    client, _, _ = env("sleep")
    first = client.post("/api/live", json={"target": "Kepler 5"}).json()
    r = client.post("/api/live", json={"target": "Kepler 10"})
    assert r.status_code == 409
    assert r.json() == {"detail": "busy", "job_id": first["job_id"]}
    c = client.delete(f"/api/live/{first['job_id']}")
    assert c.status_code == 200 and c.json()["state"] == "cancelled"
    assert client.post("/api/live", json={"target": "Kepler 10"}).status_code == 202


@pytest.mark.parametrize("name", ["../x", "a" * 41, "x;y", "x\ny", "x\n", "", " x", "-x"])
def test_invalid_names_422(env, tmp_path, name):
    client, _, jobs = env("sleep")
    r = client.post("/api/live", json={"target": name})
    assert r.status_code == 422
    assert r.json() == {"detail": "invalid_target"}
    assert jobs._current is None and not any((tmp_path / "events").iterdir())


@pytest.mark.parametrize("body", [{}, {"target": 5}, {"target": None}, {"target": ["a"]}])
def test_missing_or_non_string_target_422(env, body):
    client, _, jobs = env("sleep")
    r = client.post("/api/live", json=body)
    assert r.status_code == 422
    assert r.json() == {"detail": "invalid_target"}
    assert jobs._current is None


def test_unknown_job_404(env):
    client, _, _ = env("ok")
    for call in (client.get, client.delete):
        r = call("/api/live/yok")
        assert r.status_code == 404
        assert r.json() == {"detail": "unknown_job"}


def test_health_and_lazy_jobs(tmp_path):
    live = tmp_path / "live"
    client = TestClient(create_app(tmp_path / "demo", live))
    assert client.get("/api/health").json() == {"ok": True, "mode": "demo", "live": True}
    assert client.get("/api/targets").json() == []
    assert not live.exists()  # LiveJobs yalnızca canlı istekte kurulur


def test_main_stays_light():
    code = ("import sys, api.main\n"
            "bad = [m for m in ('transit_analyzer','catalog_engine','vetting','lightkurve','pandas',"
            "'api.live_worker','api.pipeline_run') if m in sys.modules]\n"
            "print(bad)\nsys.exit(1 if bad else 0)")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                       cwd=Path(__file__).resolve().parents[1])
    assert r.returncode == 0, r.stdout + r.stderr


def test_lazy_jobs_single_instance_under_concurrency(tmp_path, monkeypatch):
    import threading
    import api.main as m
    built = []
    real = m.LiveJobs

    def slow(*a, **kw):
        time.sleep(0.2)  # yarış penceresini genişlet
        j = real(*a, command=_fake("sleep"), **{k: v for k, v in kw.items() if k != "command"})
        built.append(j)
        return j

    monkeypatch.setattr(m, "LiveJobs", slow)
    client = TestClient(create_app(tmp_path / "demo", tmp_path / "live"))
    codes = []

    def go(i):
        codes.append(client.post("/api/live", json={"target": f"Kepler {i}"}).status_code)

    ts = [threading.Thread(target=go, args=(i,)) for i in range(5)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    try:
        assert len(built) == 1
        assert sorted(codes) == [202, 409, 409, 409, 409]
    finally:
        if built and built[0]._current:
            built[0].cancel(built[0]._current)


def test_malformed_package_does_not_break_listing(env):
    client, live, _ = env("ok")
    for name, pkg in (("live-good", _package("Good", "2026-01-01T00:00:00Z")),
                      ("live-badgen", _package("Bad", 12345)),
                      ("live-badtarget", {"meta": {"target": ["x"], "generated_at": "2026-01-01"}}),
                      ("live-nometa", {"x": 1}),
                      ("live-nostatus", {"verdict": {}, "meta": _package()["meta"]}),
                      ("live-badstatus", {"verdict": {"status_code": 3}, "meta": _package()["meta"]})):
        (live / name).mkdir(parents=True)
        (live / name / "package.json").write_text(json.dumps(pkg), encoding="utf-8")
    r = client.get("/api/targets")
    assert r.status_code == 200
    assert [i["slug"] for i in r.json() if i["source"] == "live"] == ["live-good"]


def test_start_oserror_is_500_internal(tmp_path):
    def boom(target, slug, events):
        return [str(tmp_path / "yok-boyle-bir-program")]
    jobs = LiveJobs(tmp_path / "live", tmp_path / "events", command=boom)
    client = TestClient(create_app(tmp_path / "demo", tmp_path / "live", jobs))
    r = client.post("/api/live", json={"target": "Kepler 5"})
    assert r.status_code == 500
    assert r.json() == {"detail": "internal"}


def test_shutdown_cancels_running_job(env):
    client, _live, jobs = env("sleep")
    with client:
        job_id = client.post("/api/live", json={"target": "Kepler-5"}).json()["job_id"]
        proc = jobs._jobs[job_id].proc
        assert proc.poll() is None
    assert proc.poll() is not None
    assert jobs.get(job_id)["state"] == "cancelled"
