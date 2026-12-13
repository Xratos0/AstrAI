import json

import numpy as np

from astrai.core.bench import StopRule, append_jsonl, bootstrap_rates, prune_jsonl


def test_prune_drops_torn_and_error_rows(tmp_path):
    p = tmp_path / "r.jsonl"
    p.write_text(
        json.dumps({"kepid": 1, "error": None, "s": "ş"}, ensure_ascii=False) + "\n"
        + '{"kepid": 2, "err\n'
        + json.dumps({"kepid": 3, "error": "boom"}) + "\n"
        + json.dumps({"kepid": 1, "error": None, "s": "second"}) + "\n",
        encoding="utf-8")
    assert prune_jsonl(p, "kepid") == {1}
    lines = p.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1 and json.loads(lines[0])["s"] == "ş"
    assert prune_jsonl(tmp_path / "missing.jsonl", "kepid") == set()


def test_append_jsonl_roundtrip(tmp_path):
    p = tmp_path / "a.jsonl"
    append_jsonl(p, {"kepid": 5, "t": "ğ"})
    append_jsonl(p, {"kepid": 6})
    assert "ğ" in p.read_text(encoding="utf-8")
    assert prune_jsonl(p, "kepid") == {5, 6}


def test_bootstrap_rates_degenerate():
    t = np.ones(10, dtype=bool)
    out = bootstrap_rates({"r": (t, t)}, n_boot=50, seed=0)
    assert out["r"] == (1.0, 1.0)


def test_bootstrap_rates_zero_denominator_is_none():
    z = np.zeros(5, dtype=bool)
    assert bootstrap_rates({"r": (z, z)}, n_boot=10)["r"] is None


def test_stop_rule():
    r = StopRule({"period_match_rate": (">=", 0.9)}, max_rounds=3)
    assert r.met({"period_match_rate": 0.91}) is True
    assert r.met({"period_match_rate": 0.89}) is False
    assert r.met({"period_match_rate": None}) is False
    assert r.met({}) is False
    assert StopRule({"x": ("<=", 0.1)}, 1).met({"x": 0.1}) is True
