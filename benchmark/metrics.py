"""Benchmark metrikleri ve durma kuralı.

Kullanım: python -m benchmark.metrics --results <jsonl> [--targets benchmark/targets.csv]
"""
from __future__ import annotations

import argparse
import json
import sys

import numpy as np
import pandas as pd

CAUGHT = ("SAHTE POZİTİF", "SAHTE POZİTİF ŞÜPHESİ")
REL_ERR_COLS = {  # ad: (sonuç sütunu, katalog sütunu)
    "depth": ("depth_ppm", "koi_depth"),
    "rp_rs": ("rp_rs", "koi_ror"),
    "rp_earth": ("rp_earth", "koi_prad"),
    "duration": ("duration_hours", "koi_duration"),
}


def period_match(p, p_true: float, tol: float = 1e-3) -> str:
    if p is None or pd.isna(p):
        return "none"
    p = float(p)

    def close(a, b):
        return abs(a - b) <= tol * abs(b)

    if close(p, p_true):
        return "match"
    if close(p, 2 * p_true):
        return "double"
    if close(p, p_true / 2):
        return "half"
    return "wrong"


def _rate(num, den):
    return None if den == 0 else float(num) / float(den)


def _num(x):
    """None/NaN -> None, aksi halde float."""
    if x is None:
        return None
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return None if np.isnan(v) else v


def _auc(df: pd.DataFrame, col: str):
    from sklearn.metrics import roc_auc_score
    d = df[df["detected"] & df[col].notna()]
    y = (d["truth_class"] == "CONFIRMED").astype(int)
    if len(d) == 0 or y.nunique() < 2:
        return None
    return float(roc_auc_score(y, d[col].astype(float)))


def _stats(values) -> dict:
    v = np.asarray([x for x in values if x is not None], dtype=float)
    if v.size == 0:
        return {"median": None, "p16": None, "p84": None, "n": 0}
    return {"median": float(np.median(v)), "p16": float(np.percentile(v, 16)),
            "p84": float(np.percentile(v, 84)), "n": int(v.size)}


def score(results: pd.DataFrame, targets: pd.DataFrame) -> dict:
    cols = list(targets.columns)
    drop = [c for c in cols if c in results.columns and c != "kepid"]
    df = results.drop(columns=drop).merge(targets, on="kepid", how="left")
    n = len(df)
    err = df["error"].notna() if "error" in df else pd.Series(False, index=df.index)
    df["detected"] = df["detected"].fillna(False).astype(bool) & ~err
    conf = df[df["truth_class"] == "CONFIRMED"]
    fp = df[df["truth_class"] == "FALSE POSITIVE"]
    det_conf = conf[conf["detected"]]

    pm = [period_match(r.period_days, r.koi_period) for r in det_conf.itertuples()]
    n_match = pm.count("match")
    n_alias = pm.count("double") + pm.count("half")
    matched = det_conf[[x == "match" for x in pm]]

    rel_err = {}
    for name, (rc, tc) in REL_ERR_COLS.items():
        vals = []
        for r in matched.itertuples():
            meas, cat = _num(getattr(r, rc)), _num(getattr(r, tc))
            vals.append(None if meas is None or cat is None or cat == 0 else (meas - cat) / cat)
        rel_err[name] = _stats(vals)
    b_errs = []
    for r in matched.itertuples():
        b, bc = _num(r.impact_b), _num(r.koi_impact)
        if b is not None and bc is not None:
            b_errs.append(abs(b - bc))
    b_med = float(np.median(b_errs)) if b_errs else None

    caught = fp["status"].isin(CAUGHT)
    by_type = {}
    for t in ("ss", "co", "nt", "ec"):
        sub = fp[fp[f"koi_fpflag_{t}"] == 1]
        by_type[t] = _rate(sub["status"].isin(CAUGHT).sum(), len(sub))

    extra_total = extra_hit = 0
    for r in df.itertuples():
        raw = r.other_koi_periods
        if not isinstance(raw, str) or not raw.strip():
            continue
        found = list(r.additional_periods) if isinstance(r.additional_periods, (list, tuple, np.ndarray)) else []
        for s in raw.split(";"):
            s = s.strip()
            if not s:
                continue
            extra_total += 1
            if any(period_match(p, float(s)) == "match" for p in found):
                extra_hit += 1

    confusion: dict = {}
    for r in df.itertuples():
        st = "HATA" if pd.notna(r.error) else r.status
        row = confusion.setdefault(r.truth_class, {})
        row[st] = row.get(st, 0) + 1

    rt = df["runtime_s"].dropna() if "runtime_s" in df else []
    return {
        "n": n,
        "n_error": int(err.sum()),
        "detection_rate_confirmed": _rate(len(det_conf), len(conf)),
        "detection_rate_fp": _rate(fp["detected"].sum(), len(fp)),
        "period_match_rate": _rate(n_match, len(det_conf)),
        "alias_rate": _rate(n_alias, len(det_conf)),
        "rel_err": rel_err,
        "b_abs_err_median": b_med,
        "fp_caught_rate": _rate(caught.sum(), len(fp)),
        "fp_caught_by_type": by_type,
        "fp_no_signal_rate": _rate((fp["status"] == "SİNYAL YOK").sum(), len(fp)),
        "planet_false_fp_rate": _rate((conf["status"] == "SAHTE POZİTİF").sum(), len(conf)),
        "planet_suspect_rate": _rate((conf["status"] == "SAHTE POZİTİF ŞÜPHESİ").sum(), len(conf)),
        "fallback_star_rate": _rate(df["star_is_fallback"].fillna(False).astype(bool).sum(), n),
        "ml_auc_physical": _auc(df, "ml_prob_physical"),
        "ml_auc_legacy": _auc(df, "ml_prob_legacy"),
        "extra_koi_recovery_rate": _rate(extra_hit, extra_total),
        "confusion": confusion,
        "median_runtime_s": float(np.median(rt)) if len(rt) else None,
    }


CI_KEYS = ("detection_rate_confirmed", "period_match_rate", "fp_caught_rate", "planet_false_fp_rate",
           "planet_suspect_rate", "fp_no_signal_rate")


def _row_flags(results: pd.DataFrame, targets: pd.DataFrame) -> dict:
    """score()'daki oranların satır başına göstergeleri (tanımlar score ile birebir aynı)."""
    drop = [c for c in targets.columns if c in results.columns and c != "kepid"]
    df = results.drop(columns=drop).merge(targets, on="kepid", how="left")
    err = df["error"].notna() if "error" in df else pd.Series(False, index=df.index)
    det = (df["detected"].fillna(False).astype(bool) & ~err).to_numpy()
    conf = (df["truth_class"] == "CONFIRMED").to_numpy()
    fp = (df["truth_class"] == "FALSE POSITIVE").to_numpy()
    match = np.array([det[i] and conf[i] and period_match(p, pt) == "match"
                      for i, (p, pt) in enumerate(zip(df["period_days"], df["koi_period"]))])
    st = df["status"]
    return {"conf": conf, "fp": fp, "det": det, "match": match,
            "caught": st.isin(CAUGHT).to_numpy(), "nosig": (st == "SİNYAL YOK").to_numpy(),
            "pfp": (st == "SAHTE POZİTİF").to_numpy(), "psus": (st == "SAHTE POZİTİF ŞÜPHESİ").to_numpy()}


def _flag_rates(f: dict, idx) -> dict:
    g = {k: v[idx] for k, v in f.items()}
    det_conf = g["conf"] & g["det"]
    return {
        "detection_rate_confirmed": _rate(det_conf.sum(), g["conf"].sum()),
        "period_match_rate": _rate(g["match"].sum(), det_conf.sum()),
        "fp_caught_rate": _rate((g["fp"] & g["caught"]).sum(), g["fp"].sum()),
        "planet_false_fp_rate": _rate((g["conf"] & g["pfp"]).sum(), g["conf"].sum()),
        "planet_suspect_rate": _rate((g["conf"] & g["psus"]).sum(), g["conf"].sum()),
        "fp_no_signal_rate": _rate((g["fp"] & g["nosig"]).sum(), g["fp"].sum()),
    }


def bootstrap_ci(results: pd.DataFrame, targets: pd.DataFrame, n_boot: int = 2000, seed: int = 0,
                 level: float = 0.95) -> dict:
    """Hedefleri yerine koyarak yeniden örnekleyip oranların yüzdelik güven aralığını verir.

    Dönüş: {anahtar: (alt, üst)}; örneklemlerin hiçbirinde tanımlı olmayan oranlar için None."""
    f = _row_flags(results.reset_index(drop=True), targets)
    n = len(f["conf"])
    rng = np.random.default_rng(seed)
    samples = {k: [] for k in CI_KEYS}
    for _ in range(n_boot if n else 0):
        for k, v in _flag_rates(f, rng.integers(0, n, n)).items():
            if v is not None:
                samples[k].append(v)
    a = (1.0 - level) / 2.0 * 100.0
    return {k: (tuple(float(x) for x in np.percentile(v, [a, 100.0 - a])) if v else None)
            for k, v in samples.items()}


def stop_rule_met(m: dict) -> bool:
    pm, fc, pf = m.get("period_match_rate"), m.get("fp_caught_rate"), m.get("planet_false_fp_rate")
    if pm is None or fc is None or pf is None:
        return False
    return bool(pm >= 0.90 and fc >= 0.70 and pf <= 0.10)


def _load_results(path: str) -> pd.DataFrame:
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
    return pd.DataFrame(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="AstrAI benchmark metrikleri")
    ap.add_argument("--results", required=True)
    ap.add_argument("--targets", default="benchmark/targets.csv")
    a = ap.parse_args(argv)
    m = score(_load_results(a.results), pd.read_csv(a.targets))
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(m, ensure_ascii=False, indent=2))
    print(f"stop_rule_met: {str(stop_rule_met(m)).lower()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
