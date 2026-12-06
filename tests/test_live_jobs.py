import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

try:  # psutil isteğe bağlı (requirements.txt'te yok)
    import psutil
except ImportError:
    psutil = None

from api.live_jobs import STEP_CODES, BusyError, LiveJobs, default_command

FAKE = str(Path(__file__).resolve().parent / "fake_live_worker.py")


def _fake(mode):
    def command(target, slug, events):
        return [sys.executable, FAKE, mode, str(events)]
    return command


def _wait(fn, timeout=10.0):
    """fn() doğru olana dek kısa aralıklarla yoklar; son değeri döndürür."""
    end = time.monotonic() + timeout
    while True:
        v = fn()
        if v or time.monotonic() > end:
            return v
        time.sleep(0.05)


def _wait_state(jobs, job_id, timeout=10.0):
    _wait(lambda: jobs.get(job_id)["state"] != "running", timeout)
    return jobs.get(job_id)


def _alive(pid):
    if psutil is not None:
        try:
            p = psutil.Process(pid)
            return p.is_running() and p.status() != psutil.STATUS_ZOMBIE
        except psutil.NoSuchProcess:
            return False
    if os.name == "nt":
        # Windows'ta os.kill(pid, 0) süreci öldürür; tasklist ile bakılır
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH", "/FO", "CSV"],
                             capture_output=True, text=True).stdout
        return f'"{pid}"' in out
    try:
        if os.waitpid(pid, os.WNOHANG)[0] == pid:  # kendi çocuğumuzsa zombiyi topla
            return False
    except ChildProcessError:
        pass
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    try:  # Linux: zombi süreç ölü sayılır
        with open(f"/proc/{pid}/stat") as f:
            return f.read().split(")")[-1].split()[0] != "Z"
    except OSError:
        return True


def _events(jobs, job_id):
    path = jobs.events_root / job_id / "events.jsonl"
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


_created = []


@pytest.fixture
def make_jobs(tmp_path):
    def make(mode, **kw):
        j = LiveJobs(tmp_path / "live", tmp_path / "events", command=_fake(mode), **kw)
        _created.append(j)
        return j
    yield make
    # Yarım kalan sahte süreçler süre bütçesini yemesin
    while _created:
        j = _created.pop()
        for job_id in list(j._jobs):
            j.cancel(job_id)


def test_lifecycle_done(make_jobs):
    jobs = make_jobs("ok")
    summary = jobs.start("Kepler-10", "kepler-10")
    assert summary["state"] == "running"
    assert summary["target"] == "Kepler-10" and summary["slug"] == "kepler-10"
    assert len(summary["job_id"]) == 12
    assert [s["code"] for s in summary["steps"]] == list(STEP_CODES)
    job = _wait_state(jobs, summary["job_id"])
    assert job["state"] == "done"
    assert job["error_code"] is None
    states = {s["code"]: s["state"] for s in job["steps"]}
    assert states.pop("difference_image") == "skipped"
    assert set(states.values()) == {"done"}
    assert job["started_at"]


def test_steps_pending_and_running(make_jobs):
    jobs = make_jobs("sleep")
    job_id = jobs.start("x", "x")["job_id"]
    job = _wait(lambda: (lambda j: j if j["steps"][0]["state"] == "running" else None)(jobs.get(job_id)))
    assert job["state"] == "running"
    assert [s["state"] for s in job["steps"][1:]] == ["pending"] * (len(STEP_CODES) - 1)


def test_busy(make_jobs):
    jobs = make_jobs("sleep")
    first = jobs.start("a", "a")["job_id"]
    with pytest.raises(BusyError) as ei:
        jobs.start("b", "b")
    assert ei.value.job_id == first


def test_finished_job_does_not_block(make_jobs):
    jobs = make_jobs("crash")
    first = jobs.start("a", "a")["job_id"]
    # get çağrılmadan bitmiş iş yeni işi engellememeli
    _wait(lambda: jobs._jobs[first].proc.poll() is not None)
    second = jobs.start("b", "b")
    assert second["job_id"] != first
    assert jobs.get(first)["state"] == "failed"


def test_error_code_passthrough(make_jobs):
    jobs = make_jobs("error")
    job = _wait_state(jobs, jobs.start("x", "x")["job_id"])
    assert job["state"] == "failed"
    assert job["error_code"] == "not_found"


def test_crash_is_internal(make_jobs):
    jobs = make_jobs("crash")
    job = _wait_state(jobs, jobs.start("x", "x")["job_id"])
    assert job["state"] == "failed"
    assert job["error_code"] == "internal"


def test_tmp_redirected_to_job_dir(make_jobs):
    jobs = make_jobs("ok")
    job_id = jobs.start("x", "x")["job_id"]
    _wait_state(jobs, job_id)
    tmp_ev = [e for e in _events(jobs, job_id) if e["event"] == "tmpdir"][0]
    assert Path(tmp_ev["path"]).resolve() == (jobs.events_root / job_id / "tmp").resolve()


def test_cancel_kills_tree(make_jobs):
    jobs = make_jobs("spawn_child_sleep")
    job_id = jobs.start("x", "x")["job_id"]
    parent = jobs._jobs[job_id].proc.pid
    ev = _wait(lambda: [e for e in _events(jobs, job_id) if e["event"] == "child"])
    child = ev[0]["pid"]
    assert _alive(parent) and _alive(child)
    job = jobs.cancel(job_id)
    assert job["state"] == "cancelled"
    assert job["error_code"] == "cancelled"
    assert _wait(lambda: not _alive(parent) and not _alive(child), timeout=5)
    assert not (jobs.events_root / job_id / "tmp").exists()
    # Bitmiş işi yeniden iptal etmek durumu değiştirmez
    assert jobs.cancel(job_id)["state"] == "cancelled"
    assert jobs.get(job_id)["state"] == "cancelled"


def test_timeout(make_jobs):
    jobs = make_jobs("spawn_child_sleep", timeout_s=1)
    job_id = jobs.start("x", "x")["job_id"]
    parent = jobs._jobs[job_id].proc.pid
    child = _wait(lambda: [e for e in _events(jobs, job_id) if e["event"] == "child"])[0]["pid"]
    job = _wait_state(jobs, job_id, timeout=5)
    assert job["state"] == "failed"
    assert job["error_code"] == "timeout"
    assert _wait(lambda: not _alive(parent) and not _alive(child), timeout=5)
    assert not (jobs.events_root / job_id / "tmp").exists()


def test_unknown_job(make_jobs):
    jobs = make_jobs("ok")
    assert jobs.get("nope") is None
    assert jobs.cancel("nope") is None


def test_startup_sweeps_stale_dirs(tmp_path):
    live = tmp_path / "live"
    for name in (".tmp-a-1", ".old-keep-2", "keep"):
        (live / name).mkdir(parents=True)
        (live / name / "f.txt").write_text("x")
    LiveJobs(live, tmp_path / "events", command=_fake("ok"))
    assert sorted(p.name for p in live.iterdir()) == ["keep"]


def test_default_command(tmp_path):
    cmd = default_command("Kepler-10", "kepler-10", tmp_path / "e.jsonl", live_root=tmp_path / "live")
    assert cmd == [sys.executable, "-m", "api.live_worker", "--target", "Kepler-10", "--slug", "kepler-10",
                   "--live-root", str(tmp_path / "live"), "--events", str(tmp_path / "e.jsonl")]


@pytest.mark.parametrize("mode", ["ok", "error", "crash"])
def test_tmp_removed_on_natural_finish(make_jobs, mode):
    jobs = make_jobs(mode)
    job_id = jobs.start("x", "x")["job_id"]
    (jobs.events_root / job_id / "tmp" / "leftover.bin").write_bytes(b"x")  # öldürülmüş önbellek gibi
    _wait_state(jobs, job_id)
    assert not (jobs.events_root / job_id / "tmp").exists()


def test_cancel_removes_live_staging(make_jobs):
    jobs = make_jobs("sleep")
    job_id = jobs.start("x", "x")["job_id"]
    stage = jobs.live_root / ".tmp-x-99999"
    stage.mkdir()
    (stage / "package.json").write_text("{}")
    (jobs.live_root / "keep").mkdir()
    jobs.cancel(job_id)
    assert not stage.exists()
    assert (jobs.live_root / "keep").exists()


def test_startup_sweeps_events_tmp(tmp_path):
    events = tmp_path / "events"
    (events / "oldjob" / "tmp" / "astrai-live-x").mkdir(parents=True)
    (events / "oldjob" / "events.jsonl").write_text("")
    LiveJobs(tmp_path / "live", events, command=_fake("ok"))
    assert not (events / "oldjob" / "tmp").exists()
    assert (events / "oldjob" / "events.jsonl").exists()


def test_startup_restores_orphaned_old(tmp_path):
    live = tmp_path / "live"
    (live / ".old-kepler-10-1234").mkdir(parents=True)
    (live / ".old-kepler-10-1234" / "package.json").write_text("prev")
    # Sonucu yerinde olan slug'ın .old kopyası silinir
    (live / "toi-700").mkdir()
    (live / ".old-toi-700-55").mkdir()
    LiveJobs(live, tmp_path / "events", command=_fake("ok"))
    assert (live / "kepler-10" / "package.json").read_text() == "prev"
    assert sorted(p.name for p in live.iterdir()) == ["kepler-10", "toi-700"]


def test_cancel_after_terminal_event_keeps_real_state(make_jobs, monkeypatch):
    import api.live_jobs as lj
    monkeypatch.setattr(lj, "_EXIT_GRACE_S", 0.3)
    jobs = make_jobs("done_sleep")
    job_id = jobs.start("x", "x")["job_id"]
    _wait(lambda: any(e["event"] == "done" for e in _events(jobs, job_id)))
    job = jobs.cancel(job_id)
    assert job["state"] == "done"
    assert job["error_code"] is None
    assert not _alive(jobs._jobs[job_id].proc.pid)
    assert jobs.get(job_id)["state"] == "done"


def test_cancel_restores_orphaned_old(make_jobs):
    jobs = make_jobs("sleep")
    job_id = jobs.start("x", "x")["job_id"]
    old = jobs.live_root / ".old-kepler-10-4321"
    old.mkdir()
    (old / "package.json").write_text("prev")
    dup = jobs.live_root / ".old-toi-700-55"  # sonucu yerinde olan slug: silinir
    dup.mkdir()
    (jobs.live_root / "toi-700").mkdir()
    jobs.cancel(job_id)
    assert (jobs.live_root / "kepler-10" / "package.json").read_text() == "prev"
    assert not old.exists() and not dup.exists()
