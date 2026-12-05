"""Demo verisini (paketler, ölçüt özeti, not dosyaları) sunan hafif FastAPI servisi.

Bilerek hafif: bilim modüllerini içe aktarmaz, yalnızca JSON okur ve PDF/TeX sunar.
"""
import json
import re
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

_SLUG_RE = re.compile(r"^[a-z0-9-]+$")
# kind -> (dosya adı, medya türü); dosya adı asla istemciden alınmaz
_FILES = {
    "pdf": ("note.pdf", "application/pdf"),
    "tex": ("note.tex", "text/plain; charset=utf-8"),
}


def create_app(demo_root: Path | None = None) -> FastAPI:
    # uvicorn web/ dizininden başlatılabilir; yol bu dosyaya göre çözülür
    root = Path(demo_root) if demo_root is not None else Path(__file__).resolve().parents[1] / "demo"
    root = root.resolve()
    app = FastAPI(title="AstrAI demo API")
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
        if not _SLUG_RE.match(slug) or not any(
            isinstance(e, dict) and e.get("slug") == slug for e in _index()
        ):
            raise HTTPException(status_code=404, detail="unknown_target")

    def _safe_path(slug: str, name: str) -> Path:
        path = (root / slug / name).resolve()
        if not path.is_relative_to(root):
            raise HTTPException(status_code=404, detail="unknown_target")
        return path

    @app.get("/api/health")
    def health():
        return {"ok": True, "mode": "demo"}

    @app.get("/api/targets")
    def targets():
        return _index()

    @app.get("/api/targets/{slug}")
    def target(slug: str):
        _check_slug(slug)
        data = _read(f"pkg:{slug}", _safe_path(slug, "package.json"))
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
