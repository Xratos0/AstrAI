"""benchmark.model_compare: ağsız, küçük sentetik KOI tablosuyla."""
import numpy as np
import pandas as pd

from benchmark import model_compare as mc


def _koi(n=400, seed=0):
    rng = np.random.default_rng(seed)
    y = rng.integers(0, 2, n)
    df = pd.DataFrame({f: rng.lognormal(0, 1, n) for f in mc.FEATS})
    df["koi_prad"] = np.where(y == 1, rng.lognormal(0.5, 0.4, n), rng.lognormal(2.5, 0.6, n))  # ayırt edici
    df["koi_disposition"] = np.where(y == 1, "CONFIRMED", "FALSE POSITIVE")
    df["kepid"] = np.arange(n) // 2  # yıldız başına 2 KOI
    return df


def test_compare_ranks_all_models_and_excludes_benchmark_stars():
    koi = _koi()
    bench = set(range(0, 40))
    res = mc.compare(koi, bench, n_splits=3)
    assert set(res.model) == set(mc.models(1.0))
    assert (res.n_bench == 80).all() and (res.n_pool == 320).all()
    assert res.cv_auc.iloc[0] >= res.cv_auc.iloc[-1]
    assert (res.cv_auc > 0.8).all()  # yarıçap ayırt edici, her model öğrenmeli
