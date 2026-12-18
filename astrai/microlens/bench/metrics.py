"""Kör benchmark metrikleri. Hata ve boş satırlar sayılıp raporlanır, sessizce atılmaz."""
from __future__ import annotations

import numpy as np
import pandas as pd

from astrai.core.bench import StopRule, bootstrap_rates
from astrai.microlens.classify import expected_calibration_error
from astrai.microlens.schema import MLClass
from astrai.microlens.vetting import MLStatus

STOP_RULE = StopRule({"anomaly_recall": (">=", 0.80), "single_false_anomaly": ("<=", 0.05),
                      "variable_catch": (">=", 0.90)}, max_rounds=5)

_ANOMALY_TRUTH = {MLClass.PLANETARY_ANOMALY.value, MLClass.BINARY_STAR.value}
_RATES = ("anomaly_recall", "planetary_recall", "single_false_anomaly", "variable_catch",
          "early_anomaly_rate")


def _is(series: pd.Series, status: MLStatus) -> np.ndarray:
    return (series == status.tr).to_numpy(dtype=bool)


def score(rows: pd.DataFrame, n_boot: int = 2000, seed: int = 0) -> dict:
    """Oranlar (geçerli satırlar üzerinde) + %95 bootstrap aralıkları (`ci`), karışıklık matrisi,
    ECE, medyan çalışma süresi, n / n_errors / n_empty.

    Geçerli: `error` boş ve `status_full` dolu. Payda 0 ise oran ve aralık None."""
    err = rows["error"].notna().to_numpy(dtype=bool)
    empty = (~err) & rows["status_full"].isna().to_numpy(dtype=bool)
    v = rows[~err & ~empty].reset_index(drop=True)
    truth = v["truth_cls"]
    anom_truth = truth.isin(_ANOMALY_TRUTH).to_numpy(dtype=bool)
    full_anom, zero_anom = _is(v["status_full"], MLStatus.ANOMALY), _is(v["status_0"], MLStatus.ANOMALY)
    single = (truth == MLClass.SINGLE_LENS.value).to_numpy(dtype=bool)
    planet = (truth == MLClass.PLANETARY_ANOMALY.value).to_numpy(dtype=bool)
    var = (truth == MLClass.VARIABLE_OR_ARTIFACT.value).to_numpy(dtype=bool)
    flags = {
        "anomaly_recall": (full_anom & anom_truth, anom_truth),
        "planetary_recall": (full_anom & planet, planet),
        "single_false_anomaly": (full_anom & single, single),
        "variable_catch": (_is(v["status_full"], MLStatus.VARIABLE) & var, var),
        "early_anomaly_rate": (zero_anom & anom_truth, anom_truth),
    }
    out: dict = {"n": int(len(rows)), "n_errors": int(err.sum()), "n_empty": int(empty.sum())}
    for k, (num, den) in flags.items():
        out[k] = float(num.sum() / den.sum()) if den.sum() else None
    out["ci"] = bootstrap_rates(flags, n_boot=n_boot, seed=seed) if len(v) else {k: None for k in flags}
    out["confusion"] = {t: {s: int(c) for s, c in g["status_full"].value_counts().items()}
                        for t, g in v.groupby("truth_cls")}
    if len(v):
        order = [c.value for c in MLClass]
        p = np.array([[pr.get(c, 0.0) for c in order] for pr in v["probs_full"]], dtype=float)
        y = np.array([order.index(t) for t in truth])
        out["ece"] = expected_calibration_error(p, y)
    else:
        out["ece"] = None
    rt = rows["runtime_s"].dropna()
    out["median_runtime_s"] = float(rt.median()) if len(rt) else None
    return out
