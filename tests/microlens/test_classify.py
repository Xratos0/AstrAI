import json
import time

import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split

from astrai.microlens import classify
from astrai.microlens.classify import (
    expected_calibration_error,
    load,
    predict_proba,
    save,
    train,
)
from astrai.microlens.features import FEATURE_NAMES, extract
from astrai.microlens.fit import fit_pspl
from astrai.microlens.schema import MLClass
from tests.microlens.synth_ml import make_binary_star, make_planetary, make_pspl, make_variable

N_PER_CLASS = 100
CADENCE_MIN = 60.0  # yalnız fikstür için kaba kadans (hız)
CLASS_ORDER = list(MLClass)


def _build_fixture(seed: int = 123):
    rng = np.random.default_rng(seed)
    rows, labels = [], []
    for cls in CLASS_ORDER:
        for i in range(N_PER_CLASS):
            common = dict(cadence_min=CADENCE_MIN, seed=int(rng.integers(1 << 30)),
                          event_id=f"{cls.value}-{i}")
            t0 = rng.uniform(20, 50)
            u0 = rng.uniform(0.02, 0.8)
            tE = rng.uniform(2, 40)
            if cls is MLClass.SINGLE_LENS:
                lc = make_pspl(t0=t0, u0=u0, tE=tE, **common)
            elif cls is MLClass.PLANETARY_ANOMALY:
                lc = make_planetary(t0=t0, u0=u0, tE=tE, q=10 ** rng.uniform(-4, -2),
                                    s=rng.uniform(0.7, 1.4), alpha=rng.uniform(0, 360), **common)
            elif cls is MLClass.BINARY_STAR:
                lc = make_binary_star(t0=t0, u0=u0, tE=tE, q=rng.uniform(0.1, 1.0),
                                      s=rng.uniform(0.5, 2.0), alpha=rng.uniform(0, 360), **common)
            else:
                lc = make_variable(period=rng.uniform(0.5, 20), amp_mag=rng.uniform(0.05, 0.5), **common)
            rows.append(extract(lc, fit_pspl(lc)))
            labels.append(cls)
    return pd.DataFrame(rows, columns=FEATURE_NAMES), labels


@pytest.fixture(scope="module")
def data():
    t = time.perf_counter()
    X, y = _build_fixture()
    print(f"\nfikstür süresi: {time.perf_counter() - t:.1f} s")
    return X, y


@pytest.fixture(scope="module")
def split(data):
    X, y = data
    idx = np.arange(len(y))
    tr, te = train_test_split(idx, test_size=0.25, stratify=[c.value for c in y], random_state=0)
    return (X.iloc[tr].reset_index(drop=True), [y[i] for i in tr],
            X.iloc[te].reset_index(drop=True), [y[i] for i in te])


@pytest.fixture(scope="module")
def model(split):
    Xtr, ytr, _, _ = split
    return train(Xtr, ytr, seed=0)


def _onehot(y):
    return np.array([[c is k for k in CLASS_ORDER] for c in y], dtype=int)


def test_macro_auc(model, split):
    _, _, Xte, yte = split
    p = predict_proba(model, Xte)
    idx = np.array([CLASS_ORDER.index(c) for c in yte])
    macro = roc_auc_score(idx, p.to_numpy(), multi_class="ovr", average="macro")
    per = {c.value: roc_auc_score(_onehot(yte)[:, i], p.iloc[:, i]) for i, c in enumerate(CLASS_ORDER)}
    print(f"\nmacro AUC={macro:.4f} per-class={per}")
    assert macro > 0.9


def test_probs_sum_to_one(model, split):
    _, _, Xte, _ = split
    p = predict_proba(model, Xte)
    assert list(p.columns) == [c.value for c in MLClass]
    assert np.allclose(p.sum(axis=1), 1.0)
    assert (p.to_numpy() >= 0).all()


def test_calibration_not_worse(model, split):
    _, _, Xte, yte = split
    idx = np.array([CLASS_ORDER.index(c) for c in yte])
    cal = predict_proba(model, Xte).to_numpy()
    raw = model.booster.predict_proba(Xte[model.feature_names])
    raw_full = np.zeros_like(cal)
    for j, c in enumerate(model.classes):
        raw_full[:, CLASS_ORDER.index(c)] = raw[:, j]
    e_raw = expected_calibration_error(raw_full, idx)
    e_cal = expected_calibration_error(cal, idx)
    print(f"\nECE ham={e_raw:.4f} kalibre={e_cal:.4f}")
    assert e_cal <= e_raw + 0.02


def test_save_load_roundtrip(model, split, tmp_path):
    _, _, Xte, _ = split
    path = tmp_path / "m.joblib"
    save(model, path, data_revision="synthetic", metrics={"x": 1.0})
    m2 = load(path)
    pd.testing.assert_frame_equal(predict_proba(model, Xte), predict_proba(m2, Xte))
    meta = json.loads((tmp_path / "microlens_meta.json").read_text(encoding="utf-8"))
    assert meta["data_revision"] == "synthetic"
    assert meta["feature_names"] == FEATURE_NAMES
    assert sum(meta["n_per_class"].values()) == model.n_train
    assert meta["metrics"] == {"x": 1.0}
    assert "trained_at" in meta


def test_three_class_training(split):
    Xtr, ytr, Xte, _ = split
    keep = [i for i, c in enumerate(ytr) if c is not MLClass.BINARY_STAR]
    m = train(Xtr.iloc[keep].reset_index(drop=True), [ytr[i] for i in keep], seed=0)
    assert m.classes == [MLClass.SINGLE_LENS, MLClass.PLANETARY_ANOMALY, MLClass.VARIABLE_OR_ARTIFACT]
    p = predict_proba(m, Xte)
    assert list(p.columns) == [c.value for c in MLClass]
    assert (p[MLClass.BINARY_STAR.value] == 0.0).all()
    assert np.allclose(p.sum(axis=1), 1.0)


def test_ece_perfect_and_bad():
    y = np.array([0, 1, 0, 1])
    perfect = np.array([[1.0, 0], [0, 1.0], [1.0, 0], [0, 1.0]])
    assert expected_calibration_error(perfect, y) == pytest.approx(0.0)
    wrong = 1.0 - perfect
    assert expected_calibration_error(wrong, y) == pytest.approx(1.0)


def test_default_paths():
    assert classify.DEFAULT_MODEL_PATH.name == "microlens_xgb.joblib"
    assert classify.DEFAULT_MODEL_PATH.parent.name == "models"
