import numpy as np
import pandas as pd

import train_classifier as tc


def _fake_koi(n=400, seed=0):
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({
        "kepid": np.repeat(np.arange(1, n // 2 + 1), 2),
        "koi_disposition": rng.choice(["CONFIRMED", "FALSE POSITIVE"], n),
    })
    for c in tc.FEATURES_LEGACY:
        df[c] = rng.normal(10, 3, n)
    df.loc[df["koi_disposition"] == "CONFIRMED", "koi_prad"] += 4
    return df


def test_excluded_stars_never_in_training():
    koi = _fake_koi()
    excl = {1, 2, 3, 50, 51}
    model, medians, metrics = tc.train_model(koi, tc.FEATURES_PHYSICAL, excl)
    assert excl.isdisjoint(set(metrics["train_kepids"]))
    assert metrics["n_train"] > 0 and metrics["n_test"] > 0


def test_physical_features_exclude_snr():
    assert "koi_model_snr" not in tc.FEATURES_PHYSICAL
    assert tc.FEATURES_LEGACY == tc.FEATURES_PHYSICAL + ["koi_model_snr"]
    model, medians, _ = tc.train_model(_fake_koi(), tc.FEATURES_PHYSICAL, set())
    assert "koi_model_snr" not in medians
