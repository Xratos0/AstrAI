"""Karakterizasyon testleri: refactor sırasında davranış anlık görüntülerine birebir uyulmalı.

Anlık görüntüler `python scripts/make_golden.py` ile üretilir (yalnızca bilinçli davranış değişikliğinde yeniden)."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

import transit_analyzer  # noqa: E402
import vetting  # noqa: E402
from benchmark import metrics  # noqa: E402

GOLDEN = ROOT / "tests" / "golden"


def _rows():
    with open(GOLDEN / "vetting_golden.jsonl", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


ROWS = _rows()


def _roundtrip(obj):
    return json.loads(json.dumps(obj, ensure_ascii=False))


def test_golden_row_count():
    assert len(ROWS) == 939


def test_decide_matches_golden():
    for row in ROWS:
        got = _roundtrip(vetting.decide(row["transit"], row["ml"], row["known"]))
        assert got == row["decide"], row["src"]


def test_vetting_checks_match_golden():
    for row in ROWS:
        got = _roundtrip(vetting.vetting_checks(row["transit"], row["ml"], row["known"]))
        assert got == row["checks"], row["src"]


def _assert_close(got, want, path=""):
    if isinstance(want, dict):
        assert isinstance(got, dict) and set(got) == set(want), path
        for k in want:
            _assert_close(got[k], want[k], f"{path}/{k}")
    elif isinstance(want, list):
        assert len(got) == len(want), path
        for i, (g, w) in enumerate(zip(got, want)):
            _assert_close(g, w, f"{path}[{i}]")
    elif isinstance(want, float):
        assert got == pytest.approx(want, rel=1e-12), path
    else:
        assert got == want, path


def test_metrics_match_golden():
    golden = json.loads((GOLDEN / "metrics_test_v2.json").read_text(encoding="utf-8"))
    results = metrics._load_results(str(ROOT / "benchmark" / "rapor" / "data" / "test_v2.jsonl"))
    targets = pd.read_csv(ROOT / "benchmark" / "targets.csv")
    _assert_close(_roundtrip(metrics.score(results, targets)), golden["score"], "score")
    _assert_close(_roundtrip(metrics.bootstrap_ci(results, targets)), golden["bootstrap_ci"], "bootstrap_ci")


def test_transit_analyzer_names_preserved():
    golden = json.loads((GOLDEN / "transit_analyzer_names.json").read_text(encoding="utf-8"))
    assert set(golden) <= set(dir(transit_analyzer))
