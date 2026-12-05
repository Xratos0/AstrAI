"""ML model karşılaştırması: aynı 9 fiziksel öznitelik, yıldız-gruplu 5 katlı çapraz doğrulama.

Ek kontrol: ölçüt setindeki yıldızlar eğitimden dışlanır ve katalog öznitelikleriyle ayrı bir test olarak kullanılır.
Kullanım: python -m benchmark.model_compare [--out benchmark/results/model_compare.csv]
"""
import argparse
import time

import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

import train_classifier as tc

FEATS = tc.FEATURES_PHYSICAL
LOG_FEATS = ["koi_period", "koi_duration", "koi_depth", "koi_prad", "koi_teq", "koi_insol", "koi_srad"]


def log_tf(X):
    X = np.array(X, dtype=float)
    idx = [FEATS.index(f) for f in LOG_FEATS]
    X[:, idx] = np.log10(np.clip(X[:, idx], 1e-6, None))
    return X


def models(spw):
    return {
        "XGBoost (mevcut)": lambda: xgb.XGBClassifier(n_estimators=350, max_depth=5, learning_rate=0.04, subsample=0.8,
                                                      colsample_bytree=0.8, scale_pos_weight=spw, random_state=42,
                                                      eval_metric="logloss"),
        "HistGradientBoosting (LightGBM tipi)": lambda: HistGradientBoostingClassifier(max_iter=400, learning_rate=0.05,
                                                                                         class_weight="balanced",
                                                                                         random_state=42),
        "Random Forest": lambda: make_pipeline(SimpleImputer(strategy="median"),
                                               RandomForestClassifier(n_estimators=500, min_samples_leaf=2,
                                                                      class_weight="balanced", n_jobs=-1,
                                                                      random_state=42)),
        "Lojistik regresyon (log öznitelik)": lambda: make_pipeline(SimpleImputer(strategy="median"),
                                                                     FunctionTransformer(log_tf), StandardScaler(),
                                                                     LogisticRegression(max_iter=2000,
                                                                                        class_weight="balanced")),
        "Sinir ağı (MLP, log öznitelik)": lambda: make_pipeline(SimpleImputer(strategy="median"),
                                                                 FunctionTransformer(log_tf), StandardScaler(),
                                                                 MLPClassifier(hidden_layer_sizes=(64, 32),
                                                                               early_stopping=True, max_iter=500,
                                                                               random_state=42)),
    }


def compare(koi: pd.DataFrame, bench_kepids: set, n_splits: int = 5, seed: int = 42) -> pd.DataFrame:
    """Her model için yıldız-gruplu çapraz doğrulama AUC/AP ve ölçüt yıldızlarında (eğitimde yok) AUC."""
    koi = koi[koi["koi_disposition"].isin(["CONFIRMED", "FALSE POSITIVE"])].copy()
    pool = koi[~koi.kepid.isin(bench_kepids)].reset_index(drop=True)
    held = koi[koi.kepid.isin(bench_kepids)].reset_index(drop=True)
    X, y, g = pool[FEATS], (pool.koi_disposition == "CONFIRMED").astype(int).to_numpy(), pool.kepid.to_numpy()
    Xh, yh = held[FEATS], (held.koi_disposition == "CONFIRMED").astype(int).to_numpy()
    spw = float((y == 0).sum() / max(1, (y == 1).sum()))
    cv = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    rows = []
    for name, make in models(spw).items():
        aucs, aps, t0 = [], [], time.time()
        for tr, te in cv.split(X, y, g):
            m = make()
            m.fit(X.iloc[tr], y[tr])
            p = m.predict_proba(X.iloc[te])[:, 1]
            aucs.append(roc_auc_score(y[te], p))
            aps.append(average_precision_score(y[te], p))
        bench_auc = None
        if len(yh) and len(set(yh)) == 2:
            m = make()
            m.fit(X, y)
            bench_auc = float(roc_auc_score(yh, m.predict_proba(Xh)[:, 1]))
        rows.append(dict(model=name, cv_auc=float(np.mean(aucs)), cv_auc_sd=float(np.std(aucs)),
                         cv_ap=float(np.mean(aps)), bench_auc=bench_auc, n_pool=len(y), n_bench=len(yh),
                         seconds=round(time.time() - t0, 1)))
    return pd.DataFrame(rows).sort_values("cv_auc", ascending=False).reset_index(drop=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="AstrAI ML model karşılaştırması")
    ap.add_argument("--out", default="benchmark/results/model_compare.csv")
    ap.add_argument("--targets", default="benchmark/targets.csv")
    a = ap.parse_args(argv)
    df = compare(tc.load_koi(), set(pd.read_csv(a.targets).kepid))
    print(df.to_string(index=False, float_format=lambda v: f"{v:.4f}"))
    df.to_csv(a.out, index=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
