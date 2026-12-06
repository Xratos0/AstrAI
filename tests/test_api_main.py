"""api/main.py: demo verisini sunan hafif FastAPI servisi testleri."""
import json

import pytest
from fastapi.testclient import TestClient

from api.main import create_app

INDEX = [{"slug": "toi-700", "target": "TOI-700", "mission": "TESS",
          "role": "demo", "status_code": "ok", "generated_at": "2026-01-01"}]
PACKAGE = {"target": "TOI-700", "verdict": "candidate"}


@pytest.fixture
def demo_root(tmp_path):
    root = tmp_path / "demo"
    (root / "toi-700").mkdir(parents=True)
    (root / "index.json").write_text(json.dumps(INDEX), encoding="utf-8")
    (root / "benchmark.json").write_text(json.dumps({"n": 3}), encoding="utf-8")
    (root / "toi-700" / "package.json").write_text(json.dumps(PACKAGE), encoding="utf-8")
    (root / "toi-700" / "note.pdf").write_bytes(b"%PDF-1.4 fake")
    (root / "toi-700" / "note.tex").write_text(r"\documentclass{article}", encoding="utf-8")
    # indekste olmayan ama diskte duran dizin
    (root / "gizli").mkdir()
    (root / "gizli" / "package.json").write_text("{}", encoding="utf-8")
    return root


@pytest.fixture
def client(demo_root):
    return TestClient(create_app(demo_root, demo_root.parent / "live"))


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"ok": True, "mode": "demo", "live": True}


def test_targets_list(client):
    assert client.get("/api/targets").json() == [{**e, "source": "demo"} for e in INDEX]


def test_targets_list_without_index(tmp_path):
    c = TestClient(create_app(tmp_path / "yok", tmp_path / "live"))
    assert c.get("/api/targets").json() == []


def test_target_package_roundtrip(client):
    r = client.get("/api/targets/toi-700")
    assert r.status_code == 200
    assert r.json() == PACKAGE


def test_unknown_target_404(client):
    r = client.get("/api/targets/baska")
    assert r.status_code == 404
    assert r.json() == {"detail": "unknown_target"}
    # diskte var ama indekste yok
    assert client.get("/api/targets/gizli").status_code == 404


def test_benchmark(client):
    assert client.get("/api/benchmark").json() == {"n": 3}


def test_benchmark_missing(tmp_path):
    r = TestClient(create_app(tmp_path, tmp_path / "live")).get("/api/benchmark")
    assert r.status_code == 404
    assert r.json() == {"detail": "benchmark_unavailable"}


def test_file_kind_whitelist(client):
    assert client.get("/api/targets/toi-700/files/exe").status_code == 404
    assert client.get("/api/targets/..%2F..%2Fenv/files/pdf").status_code == 404
    assert client.get("/api/targets/TOI_700/files/pdf").status_code == 404
    r = client.get("/api/targets/toi-700/files/pdf")
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/pdf"
    t = client.get("/api/targets/toi-700/files/tex")
    assert t.status_code == 200
    assert t.headers["content-type"].startswith("text/plain")


def test_file_missing(client, demo_root):
    (demo_root / "toi-700" / "note.pdf").unlink()
    assert client.get("/api/targets/toi-700/files/pdf").status_code == 404


def test_cache_reads_once(demo_root):
    c = TestClient(create_app(demo_root, demo_root.parent / "live"))
    assert c.get("/api/targets/toi-700").json() == PACKAGE
    (demo_root / "toi-700" / "package.json").write_text("{}", encoding="utf-8")
    assert c.get("/api/targets/toi-700").json() == PACKAGE


def test_no_secret_in_any_response(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "sk-test-123")
    for path in ["/api/health", "/api/targets", "/api/targets/toi-700",
                 "/api/targets/yok", "/api/benchmark",
                 "/api/targets/toi-700/files/pdf", "/api/targets/toi-700/files/tex",
                 "/api/targets/toi-700/files/exe"]:
        assert b"sk-test-123" not in client.get(path).content
