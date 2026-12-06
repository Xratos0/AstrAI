"""live_jobs testleri için sahte çalışan süreç.

Kullanım: python fake_live_worker.py <mod> <olay_dosyası>
Modlar: ok, error, crash, sleep, spawn_child_sleep, done_sleep
"""
import json
import subprocess
import sys
import tempfile
import time

STEPS = ("star", "download", "search", "checks", "difference_image", "fit", "classify", "note")


def main():
    mode, events_path = sys.argv[1], sys.argv[2]
    with open(events_path, "a", encoding="utf-8", buffering=1) as f:
        def write(obj):
            f.write(json.dumps(obj) + "\n")
            f.flush()

        # TMP yönlendirmesinin işe yaradığını testin görebilmesi için
        write({"event": "tmpdir", "path": tempfile.gettempdir()})
        if mode == "ok":
            for code in STEPS:
                if code == "difference_image":
                    continue
                write({"event": "step", "code": code, "state": "start"})
                if code == "checks":  # gerçek işçideki gibi iç içe
                    write({"event": "step", "code": "difference_image", "state": "start"})
                    write({"event": "step", "code": "difference_image", "state": "skipped"})
                write({"event": "step", "code": code, "state": "done"})
            write({"event": "done", "slug": "fake"})
            return 0
        if mode == "error":
            write({"event": "step", "code": "star", "state": "start"})
            write({"event": "error", "code": "not_found"})
            return 1
        if mode == "crash":
            return 3
        if mode == "sleep":
            write({"event": "step", "code": "star", "state": "start"})
            time.sleep(60)
            return 0
        if mode == "done_sleep":  # bitiş olayını yazar ama süreç çıkmaz
            write({"event": "done", "slug": "fake"})
            time.sleep(60)
            return 0
        if mode == "spawn_child_sleep":
            child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
            write({"event": "child", "pid": child.pid})
            time.sleep(60)
            return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
