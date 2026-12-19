from pathlib import Path

import pytest

from astrai.habitability.jwst import load_jwst, normalize_name

SEED = Path(__file__).resolve().parents[2] / "data" / "jwst_atmosphere_results.yaml"
NAMES = ["GJ 3929 b", "LTT 1445 A b", "TRAPPIST-1b", "TRAPPIST-1 c", "K2-18 b"]


def _write(tmp_path, text):
    p = tmp_path / "j.yaml"
    p.write_text(text, encoding="utf-8")
    return p


def test_normalize():
    assert normalize_name("TRAPPIST-1 b") == "trappist1b"
    assert normalize_name("TRAPPIST-1b") == normalize_name("trappist_1 B")


def test_unmatched_raises(tmp_path):
    p = _write(tmp_path, "- {planet: Yok b, program: x, result: inconclusive, constraint: y, refs: [], checked: '2026-12-12'}\n")
    with pytest.raises(ValueError, match="Katalogda yok: Yok b"):
        load_jwst(p, NAMES)


def test_bad_result_raises(tmp_path):
    p = _write(tmp_path, "- {planet: K2-18 b, program: x, result: bogus, constraint: y, refs: [], checked: '2026-12-12'}\n")
    with pytest.raises(ValueError):
        load_jwst(p, NAMES)


def test_seed_file_loads():
    out = load_jwst(SEED, NAMES)
    assert set(out) == set(NAMES)
    assert out["TRAPPIST-1b"]["result"] == "no_thick_atmosphere"
    assert out["K2-18 b"]["result"] == "atmosphere_detected"
    assert out["TRAPPIST-1 c"]["verified"] is False
    assert out["GJ 3929 b"]["verified"] is True
