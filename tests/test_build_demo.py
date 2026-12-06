import json

from scripts.build_demo import DEMO_TARGETS, build_one, write_index

SPEC = {"slug": "x-1", "query": "X-1", "role": "candidate", "expect": {"no_signal"}}


def _fake_run_factory(tmp_path, calls):
    # Sahte hat: ağ yok, sinyal bulunamadı; geçici PDF/TeX üretir
    def run(query):
        calls.append(query)
        pdf = tmp_path / "src.pdf"
        tex = tmp_path / "src.tex"
        pdf.write_bytes(b"%PDF-fake")
        tex.write_text(r"\documentclass{x}", encoding="utf-8")
        transit = {"target": query, "mission": "Kepler", "detected": False}
        return transit, {}, None, None, str(pdf), str(tex)
    return run


def test_build_one_writes_package_and_files(tmp_path):
    out = tmp_path / "demo"
    calls = []
    res = build_one(SPEC, out, run=_fake_run_factory(tmp_path, calls), with_llm=False)
    assert (out / "x-1" / "package.json").exists()
    assert (out / "x-1" / "note.pdf").read_bytes() == b"%PDF-fake"
    assert (out / "x-1" / "note.tex").exists()
    pkg = json.loads((out / "x-1" / "package.json").read_text(encoding="utf-8"))
    assert pkg["schema"] == 1
    assert pkg["meta"]["slug"] == "x-1"
    assert pkg["files"] == {"pdf": "note.pdf", "tex": "note.tex"}
    assert res == {"slug": "x-1", "status_code": "no_signal", "expected": True, "skipped": False}
    bad = dict(SPEC, slug="x-2", expect={"candidate"})
    assert build_one(bad, out, run=_fake_run_factory(tmp_path, calls), with_llm=False)["expected"] is False


def test_build_one_is_resumable(tmp_path):
    out = tmp_path / "demo"
    calls = []
    run = _fake_run_factory(tmp_path, calls)
    build_one(SPEC, out, run=run, with_llm=False)
    res = build_one(SPEC, out, run=run, with_llm=False)
    assert len(calls) == 1
    assert res["skipped"] is True and res["expected"] is True
    build_one(SPEC, out, run=run, with_llm=False, force=True)
    assert len(calls) == 2


def test_llm_failure_still_writes_package(tmp_path):
    out = tmp_path / "demo"

    def run(query):
        transit = {"target": query, "mission": "Kepler", "detected": True}
        return transit, {}, {"planet_prob": 50.0}, {"status_code": "candidate"}, None, None

    def boom(*a):
        raise RuntimeError("kota")

    build_one(SPEC, out, run=run, with_llm=True, llm_fn=boom)
    pkg = json.loads((out / "x-1" / "package.json").read_text(encoding="utf-8"))
    assert pkg["llm"] is None
    assert pkg["files"] == {"pdf": None, "tex": None}


def test_llm_success_is_recorded(tmp_path):
    out = tmp_path / "demo"

    def run(query):
        return {"target": query, "mission": "Kepler", "detected": True}, {}, {"planet_prob": 50.0}, None, None, None

    build_one(SPEC, out, run=run, with_llm=True, llm_fn=lambda *a: "rapor")
    pkg = json.loads((out / "x-1" / "package.json").read_text(encoding="utf-8"))
    assert pkg["llm"] == {"text": "rapor", "lang": "tr", "model": None}


def test_index_lists_all_built(tmp_path):
    out = tmp_path / "demo"
    calls = []
    run = _fake_run_factory(tmp_path, calls)
    a = DEMO_TARGETS[1]["slug"]
    b = DEMO_TARGETS[0]["slug"]
    for slug in (a, b):
        build_one({"slug": slug, "query": slug, "role": "r", "expect": {"no_signal"}}, out, run=run, with_llm=False)
    idx = write_index(out)
    saved = json.loads((out / "index.json").read_text(encoding="utf-8"))
    assert saved == idx and len(saved) == 2
    assert [e["slug"] for e in saved] == [b, a]  # DEMO_TARGETS sırası
    assert set(saved[0]) == {"slug", "target", "mission", "role", "status_code", "generated_at"}
    assert saved[0]["role"] == DEMO_TARGETS[0]["role"]
