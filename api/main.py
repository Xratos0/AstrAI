"""Demo verisini (paketler, ölçüt özeti, not dosyaları) sunan hafif FastAPI servisi.

Bilerek hafif: bilim modüllerini içe aktarmaz, yalnızca JSON okur ve PDF/TeX sunar.
"""
import json
import re
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from api.live_jobs import BusyError, LiveJobs
from target_names import live_slug

_SLUG_RE = re.compile(r"[a-z0-9-]+")
_TARGET_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._+-]{0,39}")
_REPO_ROOT = Path(__file__).resolve().parents[1]
# kind -> (dosya adı, medya türü); dosya adı asla istemciden alınmaz
_FILES = {
    "pdf": ("note.pdf", "application/pdf"),
    "tex": ("note.tex", "text/plain; charset=utf-8"),
}


class _LiveRequest(BaseModel):
    target: object = None  # tür denetimi uç noktada yapılır (422 invalid_target)


def create_app(demo_root: Path | None = None, live_root: Path | None = None,
               jobs: LiveJobs | None = None) -> FastAPI:
    # uvicorn web/ dizininden başlatılabilir; yol bu dosyaya göre çözülür
    root = Path(demo_root) if demo_root is not None else _REPO_ROOT / "demo"
    root = root.resolve()
    live = Path(live_root) if live_root is not None else _REPO_ROOT / "live"
    live = live.resolve()
    holder = {"jobs": jobs}  # LiveJobs ilk canlı istekte kurulur (açılışta dizin oluşturmasın)

    jobs_lock = threading.Lock()

    def _jobs() -> LiveJobs:
        # çift kurulum yarışı: kilit içinde yeniden denetlenir
        if holder["jobs"] is None:
            with jobs_lock:
                if holder["jobs"] is None:
                    holder["jobs"] = LiveJobs(live, live / ".jobs")
        return holder["jobs"]

    def _unknown_job():
        return HTTPException(status_code=404, detail="unknown_job")

    @asynccontextmanager
    async def lifespan(_app):
        yield
        if holder["jobs"] is not None:  # kapanışta çalışan analiz süreci yetim kalmasın
            holder["jobs"].shutdown()

    app = FastAPI(title="AstrAI demo API", lifespan=lifespan)
    cache: dict = {}  # ilk istekte okunur, bellekte tutulur

    def _read(key: str, path: Path):
        if key not in cache:
            try:
                cache[key] = json.loads(path.read_text(encoding="utf-8"))
            except (FileNotFoundError, NotADirectoryError):
                cache[key] = None
        return cache[key]

    def _index() -> list:
        data = _read("index", root / "index.json")
        return data if isinstance(data, list) else []

    def _check_slug(slug: str) -> None:
        if not _SLUG_RE.fullmatch(slug):
            raise HTTPException(status_code=404, detail="unknown_target")
        if slug.startswith("live-"):
            return  # canlı paketler indekste değil, diskte aranır
        if not any(isinstance(e, dict) and e.get("slug") == slug for e in _index()):
            raise HTTPException(status_code=404, detail="unknown_target")

    def _base(slug: str) -> Path:
        return live if slug.startswith("live-") else root

    def _safe_path(slug: str, name: str) -> Path:
        base = _base(slug)
        path = (base / slug / name).resolve()
        if not path.is_relative_to(base):
            raise HTTPException(status_code=404, detail="unknown_target")
        return path

    def _live_items() -> list:
        items = []
        try:
            dirs = [d for d in live.iterdir() if d.is_dir()]
        except OSError:
            return items
        for d in dirs:
            # gizli dizinler (.jobs, .tmp-*, .old-*) paket değildir
            if d.name.startswith(".") or not (_SLUG_RE.fullmatch(d.name) and d.name.startswith("live-")):
                continue
            try:
                if not d.resolve().is_relative_to(live):  # sembolik bağ: ayrıntı uç noktasıyla tutarlı
                    continue
            except OSError:
                continue
            try:
                pkg = json.loads((d / "package.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            meta = pkg.get("meta") if isinstance(pkg, dict) else None
            if not isinstance(meta, dict):
                continue
            verdict = pkg.get("verdict")
            status = verdict.get("status_code") if isinstance(verdict, dict) else None
            target, gen, mission = meta.get("target"), meta.get("generated_at"), meta.get("mission")
            # bozuk tek paket listeyi düşürmesin: beklenen alanlar metin değilse atla
            if not (isinstance(target, str) and isinstance(gen, str) and isinstance(status, str)
                    and (mission is None or isinstance(mission, str))):
                continue
            items.append({"slug": d.name, "target": target, "mission": mission,
                          "role": None, "source": "live", "status_code": status,
                          "generated_at": gen})
        items.sort(key=lambda e: e["generated_at"], reverse=True)
        return items

    @app.get("/api/health")
    def health():
        return {"ok": True, "mode": "demo", "live": True}

    @app.get("/api/targets")
    def targets():
        demo = [{**e, "source": "demo"} if isinstance(e, dict) else e for e in _index()]
        return demo + _live_items()

    @app.post("/api/live", status_code=202)
    def live_start(body: _LiveRequest):
        name = body.target
        if not isinstance(name, str) or not _TARGET_RE.fullmatch(name):
            raise HTTPException(status_code=422, detail="invalid_target")
        slug = live_slug(name)
        try:
            summary = _jobs().start(name, slug)
        except BusyError as exc:
            return JSONResponse(status_code=409, content={"detail": "busy", "job_id": exc.job_id})
        except OSError:
            # süreç başlatılamadı: izsiz 500
            return JSONResponse(status_code=500, content={"detail": "internal"})
        return {"job_id": summary["job_id"], "slug": slug}

    @app.get("/api/live/{job_id}")
    def live_get(job_id: str):
        summary = _jobs().get(job_id)
        if summary is None:
            raise _unknown_job()
        return summary

    @app.delete("/api/live/{job_id}")
    def live_cancel(job_id: str):
        summary = _jobs().cancel(job_id)
        if summary is None:
            raise _unknown_job()
        return summary

    @app.get("/api/targets/{slug}")
    def target(slug: str):
        _check_slug(slug)
        path = _safe_path(slug, "package.json")
        if slug.startswith("live-"):
            # canlı paket tazelenebilir: önbelleğe alınmaz, her istekte okunur
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                data = None
        else:
            data = _read(f"pkg:{slug}", path)
        if data is None:
            raise HTTPException(status_code=404, detail="unknown_target")
        return data

    @app.get("/api/benchmark")
    def benchmark():
        data = _read("benchmark", root / "benchmark.json")
        if data is None:
            raise HTTPException(status_code=404, detail="benchmark_unavailable")
        return data

    @app.get("/api/targets/{slug}/files/{kind}")
    def target_file(slug: str, kind: str):
        _check_slug(slug)
        if kind not in _FILES:
            raise HTTPException(status_code=404, detail="file_not_found")
        name, media = _FILES[kind]
        path = _safe_path(slug, name)
        if not path.is_file():
            raise HTTPException(status_code=404, detail="file_not_found")
        return FileResponse(path, media_type=media)

    return app


app = create_app()
