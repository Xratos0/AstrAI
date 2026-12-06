"""Canlı analiz çalışan süreci: gerçek hattı koşar, adım olaylarını JSON-satırı dosyasına yazar,
sonuç paketini `live/<slug>/` altına atomik biçimde bırakır.

Kullanım: python -m api.live_worker --target "<ad>" --slug <slug> --live-root <dir> --events <file>
Çıkış kodu: 0 başarı, 1 hata. Traceback yalnızca stderr'e (sunucu günlüğü) gider.
"""
import argparse
import json
import os
import shutil
import sys
import tempfile
import traceback
from pathlib import Path

from api.package import build_package, to_json
from api.pipeline_run import code_commit, now_iso, run_pipeline

NOT_FOUND_MARKER = "uygun ışık eğrisi bulunamadı"
_NETWORK_MODULES = ("requests", "urllib3", "urllib", "http", "astroquery")


def classify_error(exc):
    """İstisnayı olay kodlarına eşler: not_found | network | internal."""
    if isinstance(exc, ValueError) and NOT_FOUND_MARKER in str(exc):
        return "not_found"
    # Hata zinciri boyunca ağ kaynaklı bir istisna var mı?
    seen = set()
    e = exc
    while e is not None and id(e) not in seen:
        seen.add(id(e))
        if isinstance(e, (ConnectionError, TimeoutError)):
            return "network"
        mod = type(e).__module__ or ""
        if mod.split(".")[0] in _NETWORK_MODULES:
            return "network"
        e = e.__cause__ or e.__context__
    return "internal"


class _EventWriter:
    """Satır başına bir JSON; her satır yazılır yazılmaz flush edilir."""

    def __init__(self, path):
        self._f = open(path, "a", encoding="utf-8", buffering=1)

    def write(self, obj):
        self._f.write(json.dumps(obj, ensure_ascii=False) + "\n")
        self._f.flush()

    def close(self):
        self._f.close()


def _redirect_env_cache(tmp):
    """astropy/astroquery önbelleği XDG_CACHE_HOME'dan çözülür; önceki değerleri döndürür."""
    old = {k: os.environ.get(k) for k in ("XDG_CACHE_HOME",)}
    os.environ["XDG_CACHE_HOME"] = tmp
    return old


def _point_lightkurve(tmp):
    """lightkurve önbelleğini tmp'ye yönlendirir; önceki değeri döndürür (geri almak için)."""
    import lightkurve
    old = lightkurve.conf.cache_dir
    lightkurve.conf.cache_dir = tmp
    return old


def _restore_lightkurve(old):
    import lightkurve
    lightkurve.conf.cache_dir = old


def _publish(tmp_dir, final_dir):
    """tmp_dir -> final_dir; eski sonuç varsa yer değiştirme başarısız olursa geri konur."""
    if not final_dir.exists():
        os.replace(tmp_dir, final_dir)
        return
    aside = final_dir.with_name(f".old-{final_dir.name}-{os.getpid()}")
    shutil.rmtree(aside, ignore_errors=True)
    os.replace(final_dir, aside)
    try:
        os.replace(tmp_dir, final_dir)
    except BaseException:
        os.replace(aside, final_dir)
        raise
    shutil.rmtree(aside, ignore_errors=True)


def run_job(target, slug, live_root, events_path, run=run_pipeline):
    """Tek analiz işi. 0 başarı, 1 hata."""
    live_root = Path(live_root)
    live_root.mkdir(parents=True, exist_ok=True)
    events = _EventWriter(events_path)
    cache = tempfile.mkdtemp(prefix="astrai-live-")  # lightkurve/astroquery içe aktarılmadan önce
    stage = live_root / f".tmp-{slug}-{os.getpid()}"
    old_env = _redirect_env_cache(cache)
    old_lk = None
    lk_set = False
    try:
        try:
            old_lk = _point_lightkurve(cache)
            lk_set = True

            def progress(code, state):
                events.write({"event": "step", "code": code, "state": state})

            transit, stellar, ml, verdict, pdf, tex = run(target, progress=progress)

            shutil.rmtree(stage, ignore_errors=True)
            stage.mkdir(parents=True)
            files = {"pdf": None, "tex": None}
            for key, src in (("pdf", pdf), ("tex", tex)):
                if src and Path(src).exists():
                    name = f"note.{key}"
                    shutil.copyfile(src, stage / name)
                    files[key] = name
            meta = {"slug": slug, "generated_at": now_iso(), "code_commit": code_commit()}
            pkg = build_package(transit, stellar, ml, None, meta, files=files, mode="live")
            (stage / "package.json").write_text(to_json(pkg), encoding="utf-8")
            _publish(stage, live_root / slug)
            events.write({"event": "done", "slug": slug})
            return 0
        except Exception as exc:
            traceback.print_exc(file=sys.stderr)
            events.write({"event": "error", "code": classify_error(exc)})
            return 1
    finally:
        shutil.rmtree(stage, ignore_errors=True)
        if lk_set:
            try:
                _restore_lightkurve(old_lk)
            except Exception:
                pass
        for k, v in old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(cache, ignore_errors=True)
        events.close()


def main(argv=None):
    ap = argparse.ArgumentParser(description="Canlı analiz çalışan süreci.")
    ap.add_argument("--target", required=True)
    ap.add_argument("--slug", required=True)
    ap.add_argument("--live-root", required=True)
    ap.add_argument("--events", required=True)
    a = ap.parse_args(argv)
    return run_job(a.target, a.slug, Path(a.live_root), Path(a.events))


if __name__ == "__main__":
    sys.exit(main())
