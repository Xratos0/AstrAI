import sys
import json
from datetime import date
from pathlib import Path
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.model_selection import GroupShuffleSplit
from sklearn.metrics import classification_report, roc_auc_score, confusion_matrix, ConfusionMatrixDisplay
import xgboost as xgb
import joblib

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

BASE_DIR = Path(__file__).resolve().parent

KOI_URL = (
    "https://exoplanetarchive.ipac.caltech.edu/TAP/sync?"
    "query=select+kepid,koi_disposition,koi_period,koi_duration,koi_depth,koi_prad,"
    "koi_teq,koi_insol,koi_model_snr,koi_steff,koi_slogg,koi_srad+from+cumulative&format=csv"
)

# Fiziksel öznitelikler: SNR yok (SNR doğrudan Kepler hattının çıktısıdır, bağımsız ölçüt değildir)
FEATURES_PHYSICAL = [
    'koi_period', 'koi_duration', 'koi_depth', 'koi_prad', 'koi_teq',
    'koi_insol', 'koi_steff', 'koi_slogg', 'koi_srad',
]
FEATURES_LEGACY = FEATURES_PHYSICAL + ['koi_model_snr']


def load_koi() -> pd.DataFrame:
    return pd.read_csv(KOI_URL)


def train_model(koi: pd.DataFrame, features: list, exclude_kepids: set, seed: int = 42):
    """Yıldız-gruplu bölmeyle XGBoost eğitir; exclude_kepids eğitim ve testten çıkarılır.
    Döner: (model, eğitim medyanları, {"auc_test", "n_train", "n_test", "train_kepids", ...})."""
    df = koi[koi['koi_disposition'].isin(['CONFIRMED', 'FALSE POSITIVE'])].copy()
    df = df[~df['kepid'].isin({int(k) for k in exclude_kepids})]
    df = df.reset_index(drop=True)
    df['target'] = (df['koi_disposition'] == 'CONFIRMED').astype(int)

    X = df[features].copy()
    y = df['target']
    groups = df['kepid']

    gss = GroupShuffleSplit(n_splits=1, test_size=0.20, random_state=seed)
    train_idx, test_idx = next(gss.split(X, y, groups=groups))
    X_train, X_test = X.iloc[train_idx].copy(), X.iloc[test_idx].copy()
    y_train, y_test = y.iloc[train_idx], y.iloc[test_idx]

    train_medians = X_train.median()
    X_train = X_train.fillna(train_medians)
    X_test = X_test.fillna(train_medians)

    neg_count = int((y_train == 0).sum())
    pos_count = int((y_train == 1).sum())
    scale_pos = float(neg_count / max(1, pos_count))

    model = xgb.XGBClassifier(
        n_estimators=350,
        max_depth=5,
        learning_rate=0.04,
        subsample=0.8,
        colsample_bytree=0.8,
        scale_pos_weight=scale_pos,
        random_state=seed,
        eval_metric='logloss'
    )
    model.fit(X_train, y_train)

    y_prob = model.predict_proba(X_test)[:, 1]
    auc = float(roc_auc_score(y_test, y_prob)) if y_test.nunique() > 1 else float('nan')
    metrics = {
        "auc_test": auc,
        "n_train": int(len(X_train)),
        "n_test": int(len(X_test)),
        "train_kepids": sorted({int(k) for k in groups.iloc[train_idx]}),
        "y_test": y_test.to_numpy(),
        "y_pred": model.predict(X_test),
    }
    return model, train_medians.to_dict(), metrics


def _save(model, features, medians, suffix=""):
    joblib.dump(model, BASE_DIR / f"exoplanet_classifier{suffix}.pkl")
    joblib.dump(list(features), BASE_DIR / f"feature_names{suffix}.pkl")
    joblib.dump(medians, BASE_DIR / f"feature_medians{suffix}.pkl")


def excluded_kepids(paths) -> set:
    """Hedef CSV dosyalarındaki kepid birleşimi. Eksik dosya FileNotFoundError fırlatır (sessiz atlanmaz)."""
    out = set()
    for p in paths:
        p = Path(p)
        if not p.is_file():
            raise FileNotFoundError(f"Dışlama dosyası yok: {p}")
        out |= {int(k) for k in pd.read_csv(p)["kepid"]}
    return out


def main():
    print("=" * 60)
    print("AstrAI: Ötegezegen Sınıflandırma Modelini Eğitiyor (GroupSplit)")
    print("=" * 60)

    sources = [BASE_DIR / "benchmark" / "targets.csv", BASE_DIR / "benchmark" / "targets_test2.csv"]
    exclude = excluded_kepids(sources)
    print(f"[1/4] Ölçüt yıldızları dışlanıyor: {len(exclude)} kepid")

    print("[2/4] NASA Exoplanet Archive'dan KOI verisi çekiliyor...")
    koi = load_koi()

    summary = {}
    for name, feats, suffix in (("physical", FEATURES_PHYSICAL, ""), ("legacy", FEATURES_LEGACY, "_legacy")):
        print(f"[3/4] '{name}' modeli eğitiliyor ({len(feats)} öznitelik)...")
        model, medians, m = train_model(koi, feats, exclude)
        print(f"   {name}: AUC={m['auc_test']:.4f}  n_train={m['n_train']}  n_test={m['n_test']}")
        print(classification_report(m["y_test"], m["y_pred"], target_names=['FALSE POSITIVE', 'CONFIRMED']))
        _save(model, feats, medians, suffix)
        summary[name] = {"auc_test": m["auc_test"], "n_train": m["n_train"],
                         "n_test": m["n_test"], "features": list(feats)}
        if name == "physical":
            cm = confusion_matrix(m["y_test"], m["y_pred"])
            ConfusionMatrixDisplay(confusion_matrix=cm, display_labels=['Sahte Pozitif', 'Onaylı Gezegen']).plot(cmap="Blues")
            plt.title(f"AstrAI ML (fiziksel) - Doğruluk Matrisi (AUC: %{m['auc_test'] * 100:.1f})")
            plt.tight_layout()
            plt.savefig(BASE_DIR / "model_performance_cm.png", dpi=150)
            plt.close()

    summary["excluded_kepids"] = len(exclude)
    summary["excluded_sources"] = [p.relative_to(BASE_DIR).as_posix() for p in sources]
    summary["date"] = date.today().isoformat()
    out = BASE_DIR / "benchmark" / "ml_training.json"
    out.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[4/4] BAŞARILI: modeller ve {out} yazıldı.")


if __name__ == "__main__":
    main()
