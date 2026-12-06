"""Canlı analiz iş yöneticisi: çalışan süreci başlatır, olay dosyasından ilerlemeyi okur,
iptal ve zaman aşımında süreç ağacını öldürür.

Yalnızca standart kütüphane kullanır (api/main.py hafif kalsın). Durum tembel türetilir:
arka plan iş parçacığı yoktur, her `get` olay dosyasındaki yeni satırları okur, süreci yoklar
ve süreyi denetler. Aynı anda tek iş çalışabilir; biten işlerin kayıtları bellekte kalır.
"""
import functools
import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

STEP_CODES = ("star", "download", "search", "checks", "difference_image", "fit", "classify", "note")
_STEP_STATES = {"start": "running", "done": "done", "skipped": "skipped"}
_REPO_ROOT = Path(__file__).resolve().parent.parent
_IS_WINDOWS = os.name == "nt"
_KILL_WAIT_S = 10
_EXIT_GRACE_S = 5  # son olay okunduktan sonra sürecin kendiliğinden çıkması için bekleme


class BusyError(RuntimeError):
    """Çalışan bir iş varken yeni iş istendi."""

    def __init__(self, job_id):
        super().__init__(f"çalışan iş var: {job_id}")
        self.job_id = job_id


def default_command(target, slug, events, live_root):
    """Gerçek çalışan sürecin komut satırı. live_root, LiveJobs tarafından bağlanır."""
    return [sys.executable, "-m", "api.live_worker", "--target", target, "--slug", slug,
            "--live-root", str(live_root), "--events", str(events)]


def _now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _rmtree_retry(path, tries=5, delay=0.2):
    """Dizini siler; Windows dosya kilitleri için kısa aralıklarla yeniden dener.
    Hâlâ duruyorsa uyarı stderr'e yazılır (sessiz kalmaz). Silindiyse True."""
    path = Path(path)
    for i in range(tries):
        if not path.exists():
            return True
        shutil.rmtree(path, ignore_errors=True)
        if not path.exists():
            return True
        if i < tries - 1:
            time.sleep(delay)
    print(f"live_jobs: silinemedi: {path}", file=sys.stderr)
    return False


def _kill_tree(proc):
    """Süreci ve tüm alt süreçlerini öldürür, çıkışını bekler."""
    if proc.poll() is None:
        try:
            if _IS_WINDOWS:
                # Süreç zaten bitmiş olabilir; taskkill hatası yok sayılır
                subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                               capture_output=True, timeout=_KILL_WAIT_S)
            else:
                os.killpg(proc.pid, signal.SIGKILL)
        except (OSError, subprocess.SubprocessError):
            pass
    try:
        proc.wait(timeout=_KILL_WAIT_S)
    except subprocess.TimeoutExpired:
        proc.kill()
        try:
            proc.wait(timeout=_KILL_WAIT_S)
        except subprocess.TimeoutExpired:
            pass


class _Job:
    def __init__(self, job_id, target, slug, workdir):
        self.job_id = job_id
        self.target = target
        self.slug = slug
        self.workdir = workdir
        self.events_path = workdir / "events.jsonl"
        self.tmp_dir = workdir / "tmp"
        self.started_at = _now_iso()
        self.t0 = time.monotonic()
        self.state = "running"
        self.error_code = None
        self.steps = {code: "pending" for code in STEP_CODES}
        self.proc = None
        self._offset = 0
        self._terminal = None  # olaydan gelen ("done", None) ya da ("failed", kod)

    def read_events(self):
        """Olay dosyasındaki yeni, tamamlanmış satırları işler (yarım satır sonraya kalır)."""
        try:
            with open(self.events_path, "rb") as f:
                f.seek(self._offset)
                chunk = f.read()
        except FileNotFoundError:
            return
        end = chunk.rfind(b"\n")
        if end < 0:
            return
        self._offset += end + 1
        for raw in chunk[:end].split(b"\n"):
            try:
                ev = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, ValueError):
                continue
            if not isinstance(ev, dict):
                continue
            kind = ev.get("event")
            if kind == "step":
                code, st = ev.get("code"), _STEP_STATES.get(ev.get("state"))
                if code in self.steps and st:
                    self.steps[code] = st
            elif kind == "done":
                self._terminal = ("done", None)
            elif kind == "error":
                self._terminal = ("failed", str(ev.get("code") or "internal"))

    def summary(self):
        return {
            "job_id": self.job_id,
            "target": self.target,
            "slug": self.slug,
            "state": self.state,
            "started_at": self.started_at,
            "steps": [{"code": c, "state": self.steps[c]} for c in STEP_CODES],
            "error_code": self.error_code,
        }


class LiveJobs:
    def __init__(self, live_root, events_root, command=default_command, timeout_s=1200):
        self.live_root = Path(live_root)
        self.events_root = Path(events_root)
        if command is default_command:
            command = functools.partial(default_command, live_root=self.live_root)
        self._command = command
        self.timeout_s = timeout_s
        self._jobs = {}
        self._current = None
        self._lock = threading.Lock()
        self.live_root.mkdir(parents=True, exist_ok=True)
        self.events_root.mkdir(parents=True, exist_ok=True)
        self._sweep_stale()

    def _sweep_stale(self):
        """Açılışta hiçbir çalışan işe ait olamayan artıkları temizler.

        - live_root/.tmp-*: yarım kalmış yayın hazırlığı, silinir.
        - live_root/.old-<slug>-<pid>: <slug>/ yoksa önceki sonuç geri konur, varsa silinir.
        - events_root/*/tmp: öldürülmüş işçilerin indirme önbelleği, silinir.
        """
        self._sweep_live_stale()
        for tmp in self.events_root.glob("*/tmp"):
            if tmp.is_dir():
                _rmtree_retry(tmp)

    def _sweep_live_stale(self):
        """live_root altındaki .tmp-* (silinir) ve .old-<slug>-<pid> (geri konur ya da silinir) artıkları."""
        for p in sorted(self.live_root.iterdir()):
            if not p.is_dir():
                continue
            if p.name.startswith(".tmp-"):
                _rmtree_retry(p)
            elif p.name.startswith(".old-"):
                slug = p.name[len(".old-"):].rsplit("-", 1)[0]
                final = self.live_root / slug
                if slug and not final.exists():
                    try:
                        os.replace(p, final)  # yer değiştirme yarıda kalmış: eski sonucu koru
                        continue
                    except OSError:
                        pass
                _rmtree_retry(p)

    def start(self, target, slug):
        with self._lock:
            if self._current is not None:
                cur = self._jobs[self._current]
                self._refresh(cur)
                if cur.state == "running":
                    raise BusyError(cur.job_id)
            job_id = uuid.uuid4().hex[:12]
            workdir = self.events_root / job_id
            job = _Job(job_id, target, slug, workdir)
            job.tmp_dir.mkdir(parents=True)
            job.events_path.touch()
            env = dict(os.environ)
            for k in ("TMP", "TEMP", "TMPDIR"):
                env[k] = str(job.tmp_dir)  # işçinin mkdtemp önbelleği iş dizinine düşsün
            kwargs = {}
            if _IS_WINDOWS:
                kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
            else:
                kwargs["start_new_session"] = True  # süreç grubu olarak öldürülebilsin
            argv = self._command(target, slug, job.events_path)
            with open(workdir / "worker.log", "wb") as log:
                job.proc = subprocess.Popen(argv, cwd=_REPO_ROOT, env=env, stdin=subprocess.DEVNULL,
                                            stdout=log, stderr=subprocess.STDOUT, **kwargs)
            # Ebeveynin günlük tutamacı kapandı; dosya yalnızca çocuktadır
            self._jobs[job_id] = job
            self._current = job_id
            return job.summary()

    def get(self, job_id):
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return None
            self._refresh(job)
            return job.summary()

    def cancel(self, job_id):
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return None
            self._refresh(job)
            if job.state == "running":
                if job._terminal is not None:
                    # Bitiş olayı okundu: iş gerçekte bitti, iptal edilmiş sayılmaz
                    state, code = job._terminal
                    try:
                        job.proc.wait(timeout=_EXIT_GRACE_S)
                    except subprocess.TimeoutExpired:
                        self._kill(job, state, code)
                    else:
                        self._refresh(job)
                else:
                    self._kill(job, "cancelled", "cancelled")
            return job.summary()

    def shutdown(self):
        """Sunucu kapanırken çalışan işi (varsa) süreç ağacıyla öldürür."""
        with self._lock:
            cur = self._jobs.get(self._current) if self._current else None
        if cur is not None:
            self.cancel(cur.job_id)

    def _refresh(self, job):
        """Durumu olaylardan, süreç çıkışından ve süreden türetir. Bitmiş durum değişmez."""
        if job.state != "running":
            return
        job.read_events()
        if job.proc.poll() is not None:
            job.read_events()  # çıkıştan hemen önce yazılmış satırlar
            state, code = job._terminal or ("failed", "internal")
            self._finish(job, state, code)
        elif time.monotonic() - job.t0 > self.timeout_s:
            self._kill(job, "failed", "timeout")

    def _kill(self, job, state, code):
        _kill_tree(job.proc)
        job.read_events()
        # Sert öldürme işçinin finally'sini atlar; aynı anda tek iş çalıştığından
        # live_root/.tmp-* ve .old-* artıkları yalnızca bu işe aittir
        self._sweep_live_stale()
        self._finish(job, state, code)

    def _finish(self, job, state, code):
        _rmtree_retry(job.tmp_dir)  # her bitiş durumunda indirme önbelleği kalmasın
        job.state = state
        job.error_code = code
        if self._current == job.job_id:
            self._current = None
