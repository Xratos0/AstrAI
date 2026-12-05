"""Önceden hesaplanmış ölçüt özeti: rapor.md ile aynı sayılar, tur sırası, hedef tablosu."""
import json
from pathlib import Path

import pandas as pd
import pytest

from api.benchmark_summary import build_summary

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "benchmark" / "rapor" / "data"
STATUS_CODES = {"no_signal", "false_positive", "fp_suspect", "candidate", "strong_candidate",
                "known_planet", "error"}


@pytest.fixture(scope="module")
def summary():
    # 2000 örnekli bootstrap yavaş olabilir; modül başına bir kez hesaplanır
    return build_summary(DATA, pd.read_csv(ROOT / "benchmark" / "targets.csv"), n_boot=2000)


def test_headline_matches_report(summary):
    h = summary["headline"]
    assert h["run"] == "test_v2"
    assert h["metrics"]["period_match_rate"] == pytest.approx(0.929, abs=5e-4)
    assert h["metrics"]["fp_caught_rate"] == pytest.approx(0.725, abs=5e-4)
    assert h["ci"]["period_match_rate"] == pytest.approx([0.857, 0.983], abs=5e-3)
    assert h["note_codes"] == ["test_reused"]
    assert summary["first_look"]["run"] == "test"


def test_rounds_order_and_labels(summary):
    rounds = summary["rounds"]
    assert [r["run"] for r in rounds] == ["dev_r0", "dev_r2", "dev_r3", "dev_r4", "dev_r5", "test", "test_v2"]
    for r in rounds:
        expected = ["dev_only_in_sample"] if r["run"] in ("dev_r4", "dev_r5") else []
        assert r["label_codes"] == expected
        assert r["split"] == ("dev" if r["run"].startswith("dev_") else "test")


def test_targets_table(summary):
    rows = summary["targets"]
    assert len(rows) == 200
    assert {r["status_code"] for r in rows} <= STATUS_CODES
    assert {r["truth_class"] for r in rows} <= {"confirmed", "false_positive"}
    assert set(summary["headline"]["confusion"]) <= {"confirmed", "false_positive"}
    json.dumps(summary, allow_nan=False)
