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


def test_duplicate_normalized_name_raises(tmp_path):
    p = _write(tmp_path,
               "- {planet: TRAPPIST-1 c, program: x, result: inconclusive, constraint: y, refs: [], checked: '2026-12-19'}\n"
               "- {planet: TRAPPIST-1c, program: x, result: inconclusive, constraint: y, refs: [], checked: '2026-12-19'}\n")
    with pytest.raises(ValueError, match="birden fazla"):
        load_jwst(p, NAMES)


def test_ambiguous_catalog_name_raises(tmp_path):
    p = _write(tmp_path, "- {planet: K2-18 b, program: x, result: inconclusive, constraint: y, refs: [], checked: '2026-12-19'}\n")
    with pytest.raises(ValueError, match="belirsiz"):
        load_jwst(p, ["K2-18 b", "K2 18b"])


def test_record_without_planet_raises_valueerror(tmp_path):
    p = _write(tmp_path, "- {program: x, result: inconclusive, constraint: y, refs: [], checked: '2026-12-19'}\n")
    with pytest.raises(ValueError, match="planet"):
        load_jwst(p, NAMES)


def test_seed_file_constraints_have_no_hedging_and_real_check_dates():
    import yaml
    recs = yaml.safe_load(SEED.read_text(encoding="utf-8"))
    for r in recs:
        assert "ihtimal" not in r["constraint"].lower() and "olasılıkla" not in r["constraint"].lower()
        assert r["checked"] == "2026-12-19"
