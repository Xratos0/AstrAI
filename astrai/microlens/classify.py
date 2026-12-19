"""XGBoost çok sınıflı sınıflandırıcı + sınıf başına izotonik kalibrasyon.

Eğitimde bulunmayan sınıflar (ör. gerçek RGES-PIT'te BINARY_STAR yok) modelde yer almaz;
`predict_proba` her zaman dört MLClass kolonu döndürür, görülmeyenler 0,0.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.isotonic import IsotonicRegression
from sklearn.model_selection import train_test_split

from astrai.microlens.features import FEATURE_NAMES
from astrai.microlens.schema import MLClass

MODELS_DIR = Path(__file__).resolve().parents[2] / "models"
DEFAULT_MODEL_PATH = MODELS_DIR / "microlens_xgb.joblib"
META_NAME = "microlens_meta.json"


@dataclass
class MLModel:
    booster: xgb.XGBClassifier
    calibrators: dict[MLClass, IsotonicRegression]
    classes: list[MLClass]
    feature_names: list[str]
    n_train: int = 0
    n_per_class: dict[str, int] | None = None


def train(X: pd.DataFrame, y: list[MLClass], seed: int = 0, calib_frac: float = 0.2,
          feature_names: list[str] | None = None) -> MLModel:
    """`feature_names` verilmezse güncel sürümün FEATURE_NAMES listesi (sürüm 1 satırları için
    features.FEATURE_NAMES_V1 verilir; bkz. bench/evaluate.py)."""
    names = list(feature_names) if feature_names is not None else list(FEATURE_NAMES)
    if len(X) != len(y):
        raise ValueError("X ve y uzunlukları farklı")
    y = [MLClass(c) for c in y]
    classes = [c for c in MLClass if c in set(y)]
    if len(classes) < 2:
        raise ValueError("Eğitim için en az iki sınıf gerekli")
    X = X[names].reset_index(drop=True)
    yi = np.array([classes.index(c) for c in y])

    counts = np.bincount(yi)
    stratify = yi if counts.min() >= 2 else None
    tr, ca = train_test_split(np.arange(len(yi)), test_size=calib_frac, stratify=stratify,
                              random_state=seed)

    booster = xgb.XGBClassifier(
        objective="multi:softprob", n_estimators=400, max_depth=5, learning_rate=0.05,
        subsample=0.8, colsample_bytree=0.8, random_state=seed, n_jobs=1, verbosity=0,
    )
    # Eğitim bölümünde eksik sınıf kalırsa etiketler 0..k-1 olmaz (xgboost reddeder); ValueError.
    present = np.unique(yi[tr])
    if len(present) != len(classes):
        raise ValueError("Eğitim bölümünde bazı sınıflar yok; daha fazla örnek gerekli")
    booster.fit(X.iloc[tr], yi[tr])

    p = booster.predict_proba(X.iloc[ca])
    calibrators = {}
    for j, c in enumerate(classes):
        iso = IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds="clip")
        iso.fit(p[:, j], (yi[ca] == j).astype(float))
        calibrators[c] = iso
    return MLModel(booster, calibrators, classes, names,
                   n_train=len(yi), n_per_class={c.value: int(counts[j]) for j, c in enumerate(classes)})


def _raw(model: MLModel, X: pd.DataFrame) -> np.ndarray:
    return model.booster.predict_proba(X[model.feature_names])


def predict_proba(model: MLModel, X: pd.DataFrame) -> pd.DataFrame:
    raw = _raw(model, X)
    cal = np.column_stack([model.calibrators[c].predict(raw[:, j]) for j, c in enumerate(model.classes)])
    s = cal.sum(axis=1, keepdims=True)
    # Tüm izotonik çıktılar 0 ise ham olasılığa dön (bölme sıfır olmasın).
    cal = np.where(s > 0, cal / np.where(s > 0, s, 1.0), raw)
    out = np.zeros((len(X), len(MLClass)))
    for j, c in enumerate(model.classes):
        out[:, list(MLClass).index(c)] = cal[:, j]
    return pd.DataFrame(out, columns=[c.value for c in MLClass], index=X.index)


def expected_calibration_error(p: np.ndarray, y: np.ndarray, n_bins: int = 10) -> float:
    """En yüksek olasılık (güven) ECE'si. p: (n, k) olasılık; y: (n,) sınıf indeksi.
    p 1B ise ikili olasılık, y 0/1."""
    p = np.asarray(p, dtype=float)
    y = np.asarray(y)
    if p.ndim == 1:
        conf, correct = np.maximum(p, 1 - p), ((p >= 0.5).astype(int) == y)
    else:
        conf, correct = p.max(axis=1), (p.argmax(axis=1) == y)
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    b = np.clip(np.digitize(conf, edges[1:-1], right=True), 0, n_bins - 1)
    ece = 0.0
    for k in range(n_bins):
        m = b == k
        if m.any():
            ece += m.mean() * abs(correct[m].mean() - conf[m].mean())
    return float(ece)


def save(model: MLModel, path: Path = DEFAULT_MODEL_PATH, data_revision: str = "unknown",
         metrics: dict | None = None) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, path)
    meta = {
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "data_revision": data_revision,
        "n_per_class": model.n_per_class or {},
        "classes": [c.value for c in model.classes],
        "feature_names": model.feature_names,
        "metrics": metrics or {},
    }
    (path.parent / META_NAME).write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")


def load(path: Path = DEFAULT_MODEL_PATH) -> MLModel:
    return joblib.load(Path(path))
