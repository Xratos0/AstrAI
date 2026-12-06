"""Ölçüt sonuçlarından dile-bağımsız, önceden hesaplanmış özet (demo/benchmark.json).

Bootstrap yavaş olduğu için yalnızca derleme zamanında çalıştırılır; arayüz hazır JSON'u okur.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from benchmark.metrics import CI_KEYS, _load_results, bootstrap_ci, period_match, score
from vetting import STATUS_CODES

ROUND_RUNS = ["dev_r0", "dev_r2", "dev_r3", "dev_r4", "dev_r5", "test", "test_v2"]
IN_SAMPLE_RUNS = {"dev_r4", "dev_r5"}
ROUND_METRICS = ("detection_rate_confirmed", "period_match_rate", "fp_caught_rate", "planet_false_fp_rate")
HEADLINE_EXTRA = ("alias_rate", "ml_auc_physical", "median_runtime_s", "n_error", "detection_rate_fp")
TRUTH_CODES = {"CONFIRMED": "confirmed", "FALSE POSITIVE": "false_positive"}
TABLE_RUNS = ("dev_r5", "test_v2")


def _clean(x):
    """numpy türlerini Python'a çevirir, NaN/inf -> None (allow_nan=False ile yazılabilsin)."""
    if isinstance(x, dict):
        return {str(k): _clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, np.ndarray)):
        return [_clean(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (float, np.floating)):
        v = float(x)
        return v if np.isfinite(v) else None
    if isinstance(x, np.bool_):
        return bool(x)
    return x


def _status_code(status, error):
    if error is not None and not pd.isna(error):
        return "error"
    return STATUS_CODES.get(status, status)


def _confusion(conf: dict) -> dict:
    """score() karışım matrisini dile-bağımsız anahtarlarla yeniden kurar."""
    out = {}
    for truth, row in conf.items():
        dst = out.setdefault(TRUTH_CODES.get(truth, truth), {})
        for st, n in row.items():
            code = "error" if st == "HATA" else STATUS_CODES.get(st, st)
            dst[code] = dst.get(code, 0) + n
    return out


def _ci(results, targets, n_boot):
    ci = bootstrap_ci(results, targets, n_boot=n_boot, seed=0)
    return {k: (list(ci[k]) if ci.get(k) is not None else None) for k in CI_KEYS}


def _table(run, results, targets):
    tg = targets.set_index("kepid")
    rows = []
    for r in results.to_dict("records"):
        t = tg.loc[r["kepid"]] if r["kepid"] in tg.index else None
        koi_period = None if t is None else t["koi_period"]
        det = bool(r.get("detected")) and pd.isna(r.get("error"))
        rows.append({
            "kepid": int(r["kepid"]),
            "koi": r.get("kepoi_name"),
            "split": "dev" if run.startswith("dev_") else "test",
            "truth_class": TRUTH_CODES.get(r.get("truth_class")),
            "status_code": _status_code(r.get("status"), r.get("error")),
            "period_days": r.get("period_days"),
            "koi_period": koi_period,
            "period_match": (period_match(r.get("period_days"), float(koi_period))
                             if det and koi_period is not None and not pd.isna(koi_period) else None),
            "rp_earth": r.get("rp_earth"),
            "koi_prad": None if t is None else t["koi_prad"],
            "snr": r.get("snr"),
            "centroid_method": r.get("centroid_method"),
        })
    return rows


def build_summary(data_dir: Path, targets: pd.DataFrame, n_boot: int = 2000) -> dict:
    data_dir = Path(data_dir)
    results = {run: _load_results(str(data_dir / f"{run}.jsonl")) for run in ROUND_RUNS}
    scores = {run: score(results[run], targets) for run in ROUND_RUNS}

    h = scores["test_v2"]
    headline = {
        "run": "test_v2",
        "n": h["n"],
        "metrics": {k: h[k] for k in (*CI_KEYS, *HEADLINE_EXTRA)},
        "ci": _ci(results["test_v2"], targets, n_boot),
        "fp_caught_by_type": h["fp_caught_by_type"],
        "rel_err": h["rel_err"],
        "confusion": _confusion(h["confusion"]),
        "note_codes": ["test_reused"],
    }
    f = scores["test"]
    first_look = {
        "run": "test",
        "metrics": {k: f[k] for k in CI_KEYS},
        "ci": _ci(results["test"], targets, n_boot),
    }
    rounds = [{
        "run": run,
        "split": "dev" if run.startswith("dev_") else "test",
        "label_codes": ["dev_only_in_sample"] if run in IN_SAMPLE_RUNS else [],
        "metrics": {k: scores[run][k] for k in ROUND_METRICS},
    } for run in ROUND_RUNS]
    table = [row for run in TABLE_RUNS for row in _table(run, results[run], targets)]

    # Yerel içe aktarma: scripts paketi yalnızca derleme zamanında gerekir
    from api.pipeline_run import code_commit, now_iso
    return _clean({
        "headline": headline,
        "first_look": first_look,
        "rounds": rounds,
        "targets": table,
        "provenance": {"generated_at": now_iso(), "code_commit": code_commit()},
    })
