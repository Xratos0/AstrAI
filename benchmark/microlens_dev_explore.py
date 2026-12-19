"""Mikromercek dev keşfi: durma gerekçesindeki sınıflandırıcı tavanını yeniden üretir.

Yalnız `train` bölümünde eğitir, yalnız `dev` bölümünde ölçer. JSONL'nin tüm satırları
ayrıştırılır, ama test satırları hemen atılır: etiketleri ve öznitelikleri kullanılmaz. Her varyant için gezegensel–tek mercek ayrımında AUC ve
%3 / %5 yanlış pozitifte (FPR ≤ x) en yüksek doğru pozitif oranı, hem ham booster skoru hem
kalibre olasılık için yazılır. Ayrıca kural tavanlarını (run = 1, zirve kapsaması < 0,3) sayar
ve Tur 1 gerekçesini yeniden üretir: kayıtlı modelle dev payları (p ≥ 0,5, run ≥ 2 / ≥ 3) ve
gerçek `decide_microlens` hattından (evaluate.build_frame + metrics.score) üç eşik çiftinin
anomaly_recall / single_false_anomaly değerleri ve %95 grup bootstrap aralıkları. Eşik çiftleri
yalnız bu betik içinde, geçici olarak vetting modülünde değiştirilip geri alınır.

    python -X utf8 -m benchmark.microlens_dev_explore --rows benchmark/microlens_results/microlens_all.jsonl
    python -X utf8 -m benchmark.microlens_dev_explore --rows <v2 satırları> --tur3-table   # Tur 3 eşik tablosu
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import roc_auc_score, roc_curve
from sklearn.model_selection import StratifiedKFold, train_test_split

from astrai.microlens import classify, vetting
from astrai.microlens.bench.evaluate import build_frame, load_rows, train_model
from astrai.microlens.bench.metrics import score
from astrai.microlens.features import FEATURE_NAMES_V1 as FEATURE_NAMES  # v1 JSONL (Tur 0/1)

CLASSES = ["planetary_anomaly", "single_lens", "variable_or_artifact"]
BASE = dict(objective="multi:softprob", n_estimators=400, max_depth=5, learning_rate=0.05,
            subsample=0.8, colsample_bytree=0.8, random_state=0, n_jobs=4, verbosity=0)
DERIVED = ["at_bound", "tE_lo", "tE_hi", "run_frac", "win_rel"]


def _frame(rows: list[dict], split: str):
    rr = [r for r in rows if r.get("split") == split and r.get("error") is None
          and (r.get("cuts") or {}).get("full")]
    X = pd.DataFrame([r["cuts"]["full"]["feats"] for r in rr])[FEATURE_NAMES]
    F = pd.DataFrame([r["cuts"]["full"]["fit"] for r in rr])
    y = np.array([CLASSES.index(r["truth_cls"]) for r in rr])
    return X, F, y


def _derive(X: pd.DataFrame, F: pd.DataFrame) -> pd.DataFrame:
    """Saklı fit/özniteliklerden türetilen alanlar (event_id, grup, bölüm, gerçek t0 kullanılmaz)."""
    D = X.copy()
    D["at_bound"] = F["at_bound"].astype(float)
    D["tE_lo"] = (F["tE"] <= 0.0501).astype(float)
    D["tE_hi"] = (F["tE"] >= 499.0).astype(float)
    D["run_frac"] = X["max_resid_run"] / (X["n_event_points"] + 1.0)
    D["win_rel"] = X["max_window_chi2"] / np.maximum(X["chi2_dof"], 1e-3)
    return D


def _iso_normalize(raw: np.ndarray, calib_raw: np.ndarray, calib_y: np.ndarray) -> np.ndarray:
    cal = np.column_stack([
        IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds="clip")
        .fit(calib_raw[:, j], (calib_y == j).astype(float)).predict(raw[:, j])
        for j in range(raw.shape[1])])
    s = cal.sum(axis=1, keepdims=True)
    return np.where(s > 0, cal / np.where(s > 0, s, 1.0), raw)


def holdout_variant(Xtr, ytr, Xdv, params) -> tuple[np.ndarray, np.ndarray]:
    """classify.train ile aynı şema: %20 tabakalı kalibrasyon ayrımı + sınıf başına izotonik."""
    tr, ca = train_test_split(np.arange(len(ytr)), test_size=0.2, stratify=ytr, random_state=0)
    b = xgb.XGBClassifier(**params).fit(Xtr.iloc[tr], ytr[tr])
    raw = b.predict_proba(Xdv)
    return raw, _iso_normalize(raw, b.predict_proba(Xtr.iloc[ca]), ytr[ca])


def oof_variant(Xtr, ytr, Xdv, params) -> tuple[np.ndarray, np.ndarray]:
    """5 katlı çapraz kat: izotonik OOF tahminlerde, booster train'in tamamında."""
    oof = np.zeros((len(ytr), len(CLASSES)))
    for a, b_ in StratifiedKFold(5, shuffle=True, random_state=0).split(Xtr, ytr):
        oof[b_] = xgb.XGBClassifier(**params).fit(Xtr.iloc[a], ytr[a]).predict_proba(Xtr.iloc[b_])
    raw = xgb.XGBClassifier(**params).fit(Xtr, ytr).predict_proba(Xdv)
    return raw, _iso_normalize(raw, oof, ytr)


def roc_row(score: np.ndarray, ydv: np.ndarray) -> dict:
    m = ydv <= 1
    yb, s = (ydv[m] == 0).astype(int), score[m]
    fpr, tpr, _ = roc_curve(yb, s)
    at = lambda x: float(tpr[fpr <= x].max())  # noqa: E731
    return {"auc": roc_auc_score(yb, s), "tpr3": at(0.03), "tpr5": at(0.05),
            "n_unique": int(np.unique(np.round(s, 6)).size)}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="Dev keşfi (yalnız train → dev).")
    ap.add_argument("--rows", type=Path, nargs="+", required=True)
    ap.add_argument("--tur3-table", action="store_true",
                    help="v2 satırları için yalnız eşik tablosunu yaz (Tur 3).")
    a = ap.parse_args(argv)
    rows = [r for r in load_rows(a.rows) if r.get("split") in ("train", "dev")]
    if a.tur3_table:
        tur3_table(rows)
        v2_ceiling(rows)
        return
    Xtr, Ftr, ytr = _frame(rows, "train")
    Xdv, Fdv, ydv = _frame(rows, "dev")
    Dtr, Ddv = _derive(Xtr, Ftr), _derive(Xdv, Fdv)

    variants: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    committed = classify.train(Xtr, [classify.MLClass(CLASSES[i]) for i in ytr], seed=0,
                               feature_names=FEATURE_NAMES)
    order = [[c.value for c in committed.classes].index(k) for k in CLASSES]  # model sınıf sırası farklı
    variants["kayıtlı model (classify.train)"] = (
        classify._raw(committed, Xdv)[:, order], classify.predict_proba(committed, Xdv)[CLASSES].to_numpy())
    variants["400×5 (taban)"] = holdout_variant(Xtr, ytr, Xdv, BASE)
    variants["800×4"] = holdout_variant(Xtr, ytr, Xdv, {**BASE, "n_estimators": 800, "max_depth": 4})
    variants["300×6"] = holdout_variant(Xtr, ytr, Xdv, {**BASE, "n_estimators": 300, "max_depth": 6})
    variants["+5 türetilmiş alan"] = holdout_variant(Dtr, ytr, Ddv, BASE)
    variants["400×5, 5 kat OOF izotonik"] = oof_variant(Xtr, ytr, Xdv, BASE)

    print(f"dev: gezegensel {int((ydv == 0).sum())}, tek mercek {int((ydv == 1).sum())}, "
          f"değişen {int((ydv == 2).sum())} (tam kesitli, hatasız)")
    print("| varyant | AUC ham | TPR@3% ham | TPR@5% ham | AUC kalibre | TPR@3% kalibre | "
          "TPR@5% kalibre | farklı kalibre değer |")
    print("|---|---|---|---|---|---|---|---|")
    for name, (raw, cal) in variants.items():
        r, c = roc_row(raw[:, 0], ydv), roc_row(cal[:, 0], ydv)
        print(f"| {name} | {r['auc']:.3f} | {r['tpr3']:.3f} | {r['tpr5']:.3f} | {c['auc']:.3f} | "
              f"{c['tpr3']:.3f} | {c['tpr5']:.3f} | {c['n_unique']} |")

    pl = ydv == 0
    run, cov = Xdv["max_resid_run"].to_numpy(), Xdv["peak_coverage"].to_numpy()
    event = (Fdv["converged"] & ((Fdv["chi2_flat"] - Fdv["chi2"]) >= 50) & (Fdv["fs"] > 0)).to_numpy()
    print(f"gezegensel run = 1: {int((pl & (run == 1)).sum())}; run ≥ 2: {int((pl & (run >= 2)).sum())}")
    print(f"gezegensel zirve kapsaması < 0,3: {int((pl & (cov < 0.3)).sum())} "
          f"(olay kapısını geçen: {int((pl & (cov < 0.3) & event).sum())})")
    tE = Fdv["tE"].to_numpy()
    tE_bound = (tE <= 0.0501) | (tE >= 499.0)
    for j, name in enumerate(CLASSES):
        k = ydv == j
        print(f"{name}: at_bound {Fdv['at_bound'].to_numpy()[k].mean():.3f}, "
              f"tE sınırda {tE_bound[k].mean():.3f}, tE = 0,05 {(tE[k] <= 0.0501).mean():.3f}")

    tur1(rows)


TUR1_PAIRS = [(0.5, 3), (0.5, 2), (0.6, 2)]  # (ANOMALY_PROB, ANOMALY_MIN_RUN): Tur 0, ara, Tur 1


def tur1(rows: list[dict]) -> None:
    """Tur 1 gerekçesindeki paylar ve eşik çiftleri (yalnız dev; v1 satırlarında binned dal kapalı)."""
    model = train_model(rows, seed=0)   # evaluate ile aynı eğitim
    dev = [r for r in rows if r.get("split") == "dev"]
    full = [r for r in dev if r.get("error") is None and (r.get("cuts") or {}).get("full")]
    X = pd.DataFrame([r["cuts"]["full"]["feats"] for r in full])[FEATURE_NAMES]
    p_pl = classify.predict_proba(model, X)["planetary_anomaly"].to_numpy()
    truth = np.array([r["truth_cls"] for r in full])
    run = X["max_resid_run"].to_numpy()
    for cls in ("planetary_anomaly", "single_lens"):
        k = truth == cls
        print(f"Tur 1 payları — {cls}: p(gezegensel) ≥ 0,5 {(p_pl[k] >= 0.5).mean():.3f}, "
              f"run ≥ 2 {(run[k] >= 2).mean():.3f}, run ≥ 3 {(run[k] >= 3).mean():.3f}")
    saved = (vetting.ANOMALY_PROB, vetting.ANOMALY_MIN_RUN)
    try:
        for prob, min_run in TUR1_PAIRS:
            vetting.ANOMALY_PROB, vetting.ANOMALY_MIN_RUN = prob, min_run
            s = score(build_frame(dev, model))
            ar, sf = s["ci"]["anomaly_recall"], s["ci"]["single_false_anomaly"]
            print(f"Tur 1 eşik çifti p ≥ {prob:g}, run ≥ {min_run}: anomaly_recall "
                  f"{s['anomaly_recall']:.3f} [{ar[0]:.3f}, {ar[1]:.3f}], single_false_anomaly "
                  f"{s['single_false_anomaly']:.3f} [{sf[0]:.3f}, {sf[1]:.3f}]")
    finally:
        vetting.ANOMALY_PROB, vetting.ANOMALY_MIN_RUN = saved


TUR3_PROBS = [0.6, 0.64, 0.66, 0.68, 0.7]
TUR3_BINNED = [2, 3]


def tur3_table(rows: list[dict]) -> None:
    """Tur 3: v2 satırlarında ANOMALY_PROB × ANOMALY_MIN_BINNED_RUN tablosu (MIN_RUN 2; yalnız dev)."""
    model = train_model(rows, seed=0)
    dev = [r for r in rows if r.get("split") == "dev"]
    saved = (vetting.ANOMALY_PROB, vetting.ANOMALY_MIN_RUN, vetting.ANOMALY_MIN_BINNED_RUN)
    print("| ANOMALY_PROB | MIN_BINNED_RUN | anomaly_recall [%95 GA] | single_false_anomaly [%95 GA] |")
    print("|---|---|---|---|")
    try:
        vetting.ANOMALY_MIN_RUN = 2
        for prob in TUR3_PROBS:
            for binned in TUR3_BINNED:
                vetting.ANOMALY_PROB, vetting.ANOMALY_MIN_BINNED_RUN = prob, binned
                s = score(build_frame(dev, model))
                ar, sf = s["ci"]["anomaly_recall"], s["ci"]["single_false_anomaly"]
                print(f"| {prob:g} | {binned} | {s['anomaly_recall']:.3f} [{ar[0]:.3f}, {ar[1]:.3f}] | "
                      f"{s['single_false_anomaly']:.3f} [{sf[0]:.3f}, {sf[1]:.3f}] |")
    finally:
        vetting.ANOMALY_PROB, vetting.ANOMALY_MIN_RUN, vetting.ANOMALY_MIN_BINNED_RUN = saved


def v2_ceiling(rows: list[dict]) -> None:
    """Tam dev, v2 satırları: gezegensel–tek mercek AUC / TPR@FPR, ve kapı payları (yalnız train → dev)."""
    from astrai.microlens.bench.evaluate import feature_version
    from astrai.microlens.features import FEATURE_NAMES_BY_VERSION
    names = FEATURE_NAMES_BY_VERSION[feature_version(rows)]
    model = train_model(rows, seed=0)
    dev = [r for r in rows if r.get("split") == "dev" and r.get("error") is None
           and (r.get("cuts") or {}).get("full")]
    X = pd.DataFrame([r["cuts"]["full"]["feats"] for r in dev])[names]
    y = np.array([CLASSES.index(r["truth_cls"]) for r in dev])
    order = [[c.value for c in model.classes].index(k) for k in CLASSES]
    raw = classify._raw(model, X)[:, order]
    cal = classify.predict_proba(model, X)[CLASSES].to_numpy()
    r_, c_ = roc_row(raw[:, 0], y), roc_row(cal[:, 0], y)
    print(f"v2 tam dev: gezegensel {int((y == 0).sum())}, tek mercek {int((y == 1).sum())}")
    print("| AUC ham | TPR@3% ham | TPR@5% ham | AUC kalibre | TPR@3% kalibre | TPR@5% kalibre |")
    print("|---|---|---|---|---|---|")
    print(f"| {r_['auc']:.3f} | {r_['tpr3']:.3f} | {r_['tpr5']:.3f} | {c_['auc']:.3f} | "
          f"{c_['tpr3']:.3f} | {c_['tpr5']:.3f} |")
    run, bn = X["max_resid_run"].to_numpy(), X["binned_run_1h"].to_numpy()
    gate = (run >= 2) | (bn >= 3)
    for j, name in enumerate(CLASSES):
        k = y == j
        print(f"kapı payı ({name}): run ≥ 2 {(run[k] >= 2).mean():.3f}, binned ≥ 3 "
              f"{(bn[k] >= 3).mean():.3f}, ikisinden biri {gate[k].mean():.3f}")


if __name__ == "__main__":
    main()
