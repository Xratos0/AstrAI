"""benchmark.runner: devam edebilen kör çalıştırıcı (tüm alt çağrılar sahte, ağsız)."""
import json

import numpy as np
import pandas as pd
import pytest

from benchmark import runner

KEYS = ["kepid", "kepoi_name", "split", "truth_class", "detected", "status", "period_days", "depth_ppm",
        "rp_rs", "rp_earth", "duration_hours", "impact_b", "impact_b_err", "inclination_deg", "snr",
        "ml_prob_physical", "ml_prob_legacy", "odd_even_verdict", "secondary_verdict", "centroid_status",
        "additional_periods", "star_is_fallback", "runtime_s", "error"]


def _csv(tmp_path, split="dev", n=3):
    df = pd.DataFrame({
        "kepid": [100 + i for i in range(n)], "kepoi_name": [f"K0000{i}.01" for i in range(n)],
        "koi_disposition": ["CONFIRMED"] * n, "split": [split] * n,
    })
    p = tmp_path / "targets.csv"
    df.to_csv(p, index=False)
    return p


@pytest.fixture
def calls(monkeypatch):
    rec = {"cache_dirs": [], "stellar": [], "decide": [], "kepids": []}

    def get_segments(kepid, cache_dir):
        rec["kepids"].append(kepid)
        rec["cache_dirs"].append(cache_dir)
        return ["seg"], "Kepler"

    def get_stellar(name, blind=False):
        rec["stellar"].append((name, blind))
        return {"is_fallback": False, "radius_srad": 1.0}

    def analyze(segments, mission, target, stellar, fast=False, output_dir=None, tpf=None):
        return {"detected": True, "period_days": np.float64(2.5), "transit_depth_percent": np.float64(0.1),
                "rp_rs_ratio": 0.03, "transit_duration_hours": 2.0, "impact_param_b": 0.3,
                "impact_param_b_err": [0.1, 0.2], "inclination_deg": 88.0, "snr": 20.0,
                "odd_even_verdict": "OK", "secondary_verdict": "OK", "centroid_status": "OK",
                "additional_signals": [{"period_days": 7.1}]}

    def ml(transit, stellar, output_dir=None, model="physical"):
        return {"planet_prob": 80.0 if model == "physical" else 70.0, "estimated_radius_earth": 3.3}

    def decide(transit, ml_res, known_planets=None):
        rec["decide"].append(known_planets)
        return {"status": "ADAY", "reasons": [], "matched_planet": None}

    monkeypatch.setattr(runner, "get_segments", get_segments)
    monkeypatch.setattr(runner, "get_stellar_parameters", get_stellar)
    monkeypatch.setattr(runner, "analyze_segments", analyze)
    monkeypatch.setattr(runner, "evaluate_exoplanet_signal", ml)
    monkeypatch.setattr(runner.vetting, "decide", decide)
    return rec


def _lines(p):
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines()]


def test_row_schema_and_json_safe(tmp_path, calls):
    out = tmp_path / "o.jsonl"
    runner.run_benchmark(_csv(tmp_path, n=1), "dev", out)
    (row,) = _lines(out)
    assert list(row) == KEYS
    assert row["depth_ppm"] == pytest.approx(1000.0)
    assert row["additional_periods"] == [7.1]
    assert row["ml_prob_physical"] == 80.0 and row["ml_prob_legacy"] == 70.0
    assert row["rp_earth"] == 3.3 and row["error"] is None and row["status"] == "ADAY"


def test_resume_skips_done_targets(tmp_path, calls):
    out = tmp_path / "o.jsonl"
    csv = _csv(tmp_path)
    out.write_text(json.dumps({"kepid": 100}) + "\n" + '{"kepid": 101, "tor', encoding="utf-8")
    runner.run_benchmark(csv, "dev", out)
    assert calls["kepids"] == [101, 102]  # 100 atlandi; yirtik satir tamamlanmis sayilmaz


def test_error_target_recorded_and_run_continues(tmp_path, calls, monkeypatch):
    orig = runner.get_segments

    def flaky(kepid, cache_dir):
        if kepid == 101:
            raise RuntimeError("indirme coktu")
        return orig(kepid, cache_dir)

    monkeypatch.setattr(runner, "get_segments", flaky)
    out = tmp_path / "o.jsonl"
    runner.run_benchmark(_csv(tmp_path), "dev", out)
    rows = _lines(out)
    assert len(rows) == 3
    assert rows[1]["error"] and rows[1]["detected"] is False and rows[1]["period_days"] is None
    assert rows[0]["error"] is None and rows[2]["error"] is None


def test_interrupted_target_writes_no_partial_line(tmp_path, calls, monkeypatch):
    orig = runner.get_segments

    def intr(kepid, cache_dir):
        if kepid == 101:
            raise KeyboardInterrupt
        return orig(kepid, cache_dir)

    monkeypatch.setattr(runner, "get_segments", intr)
    out = tmp_path / "o.jsonl"
    with pytest.raises(KeyboardInterrupt):
        runner.run_benchmark(_csv(tmp_path), "dev", out)
    text = out.read_text(encoding="utf-8")
    assert text.endswith("\n")
    rows = [json.loads(l) for l in text.splitlines()]
    assert [r["kepid"] for r in rows] == [100]


def test_blind_mode_used(tmp_path, calls):
    runner.run_benchmark(_csv(tmp_path, n=1), "dev", tmp_path / "o.jsonl")
    assert calls["stellar"] == [("KIC 100", True)]
    assert calls["decide"] == [None]


def test_test_split_uses_no_cache(tmp_path, calls):
    runner.run_benchmark(_csv(tmp_path, split="test", n=2), "test", tmp_path / "o.jsonl")
    assert calls["cache_dirs"] == [None, None]


def test_dev_split_uses_cache_dir(tmp_path, calls):
    runner.run_benchmark(_csv(tmp_path, n=1), "dev", tmp_path / "o.jsonl")
    assert calls["cache_dirs"][0] == runner.DEV_CACHE_DIR


def test_no_signal_row(tmp_path, calls, monkeypatch):
    monkeypatch.setattr(runner, "analyze_segments", lambda *a, **k: {
        "detected": False, "detection_status": "yok", "snr": 2.0, "best_candidate_period_days": None})
    monkeypatch.setattr(runner.vetting, "decide",
                        lambda t, m, known_planets=None: {"status": "SİNYAL YOK", "reasons": [], "matched_planet": None})
    out = tmp_path / "o.jsonl"
    runner.run_benchmark(_csv(tmp_path, n=1), "dev", out)
    (row,) = _lines(out)
    assert row["detected"] is False and row["status"] == "SİNYAL YOK"
    assert row["ml_prob_physical"] is None and row["rp_earth"] is None and row["additional_periods"] == []


def test_error_row_is_retried_single_row(tmp_path, calls):
    out = tmp_path / "o.jsonl"
    out.write_text(json.dumps({"kepid": 100, "error": "RuntimeError: x"}) + "\n"
                   + json.dumps({"kepid": 101, "error": None}) + "\n", encoding="utf-8")
    runner.run_benchmark(_csv(tmp_path, n=2), "dev", out)
    assert calls["kepids"] == [100]
    rows = _lines(out)
    assert sorted(r["kepid"] for r in rows) == [100, 101]
    assert [r for r in rows if r["kepid"] == 100][0]["error"] is None


def test_torn_line_removed(tmp_path, calls):
    out = tmp_path / "o.jsonl"
    out.write_text(json.dumps({"kepid": 100, "error": None}) + "\n" + '{"kepid": 101, "tor', encoding="utf-8")
    runner.run_benchmark(_csv(tmp_path, n=2), "dev", out)
    rows = _lines(out)  # her satir gecerli JSON
    assert [r["kepid"] for r in rows] == [100, 101]


def test_interrupt_then_resume_no_duplicates(tmp_path, calls, monkeypatch):
    orig = runner.get_segments
    state = {"boom": True}

    def intr(kepid, cache_dir):
        if kepid == 101 and state["boom"]:
            raise KeyboardInterrupt
        return orig(kepid, cache_dir)

    monkeypatch.setattr(runner, "get_segments", intr)
    out = tmp_path / "o.jsonl"
    csv = _csv(tmp_path)
    with pytest.raises(KeyboardInterrupt):
        runner.run_benchmark(csv, "dev", out)
    state["boom"] = False
    runner.run_benchmark(csv, "dev", out)
    assert [r["kepid"] for r in _lines(out)] == [100, 101, 102]


def test_additional_periods_filters_none(tmp_path, calls, monkeypatch):
    base = runner.analyze_segments(None, None, None, None)
    base["additional_signals"] = [{"period_days": None}, {"period_days": float("nan")},
                                  {"period_days": np.float64(7.1)}, {}]
    monkeypatch.setattr(runner, "analyze_segments", lambda *a, **k: base)
    out = tmp_path / "o.jsonl"
    runner.run_benchmark(_csv(tmp_path, n=1), "dev", out)
    assert _lines(out)[0]["additional_periods"] == [7.1]
