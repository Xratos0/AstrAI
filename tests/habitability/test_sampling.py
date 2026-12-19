import numpy as np
import pandas as pd

from astrai.habitability.sampling import sample_planet, sample_split_normal


def rng(seed=0):
    return np.random.default_rng(seed)


def test_symmetric_moments():
    s, flag = sample_split_normal(1.0, 0.1, -0.1, 200_000, rng())
    assert not flag
    assert abs(s.mean() - 1.0) < 0.002
    assert abs(s.std() - 0.1) < 0.002


def test_asymmetric_median():
    s, _ = sample_split_normal(1.0, 0.3, -0.1, 200_000, rng())
    p16, p50, p84 = np.percentile(s, [15.865, 50, 84.135])
    assert abs(p50 - 1.0) < 0.01
    assert abs((p84 - p50) - 0.3) < 0.01
    assert abs((p50 - p16) - 0.1) < 0.01


def test_missing_value_none():
    assert sample_split_normal(None, 0.1, -0.1, 10, rng()) == (None, False)
    assert sample_split_normal(float("nan"), 0.1, -0.1, 10, rng()) == (None, False)


def test_zero_errors_flag():
    s, flag = sample_split_normal(2.0, 0.0, 0.0, 50, rng())
    assert flag and s.shape == (50,) and np.all(s == 2.0)
    s, flag = sample_split_normal(2.0, None, None, 50, rng())
    assert flag and np.all(s == 2.0)


def test_one_sided_becomes_symmetric_with_flag():
    s, flag = sample_split_normal(1.0, 0.2, None, 100_000, rng())
    assert flag
    assert abs(s.std() - 0.2) < 0.005
    s, flag = sample_split_normal(1.0, 0.2, 0.0, 100_000, rng())
    assert flag and abs(s.std() - 0.2) < 0.005


def test_sign_of_errors_ignored():
    s, flag = sample_split_normal(1.0, -0.1, 0.1, 100_000, rng())
    assert not flag and abs(s.std() - 0.1) < 0.003


def test_positive_truncation():
    s, _ = sample_split_normal(0.05, 0.1, -0.1, 100_000, rng())
    assert np.all(s > 0)


def test_positive_false_allows_negative():
    s, _ = sample_split_normal(0.0, 1.0, -1.0, 10_000, rng(), positive=False)
    assert (s < 0).any()


def test_deterministic_seed():
    a, _ = sample_split_normal(1.0, 0.3, -0.1, 1000, rng(5))
    b, _ = sample_split_normal(1.0, 0.3, -0.1, 1000, rng(5))
    assert np.array_equal(a, b)


def _row(**kw):
    base = {
        "pl_rade": 1.5, "pl_radeerr1": 0.1, "pl_radeerr2": -0.1,
        "pl_bmasse": 4.0, "pl_bmasseerr1": 1.0, "pl_bmasseerr2": -1.0,
        "pl_orbsmax": 0.05, "pl_orbsmaxerr1": 0.001, "pl_orbsmaxerr2": -0.001,
        "pl_insol": 1.2, "pl_insolerr1": 0.2, "pl_insolerr2": -0.2,
        "st_teff": 5000.0, "st_tefferr1": 50.0, "st_tefferr2": -50.0,
        "st_rad": 0.8, "st_raderr1": 0.02, "st_raderr2": -0.02,
        "st_mass": 0.8, "st_masserr1": 0.02, "st_masserr2": -0.02,
        "st_lum": -0.5, "st_lumerr1": 0.05, "st_lumerr2": -0.05,
    }
    base.update(kw)
    return pd.Series(base)


def test_sample_planet_keys_and_lum_log_space():
    out = sample_planet(_row(), n=20_000, seed=1)
    for k in ("rade", "mass", "a", "insol", "teff", "rstar", "mstar", "lum"):
        assert out[k].shape == (20_000,)
    assert isinstance(out["no_uncertainty"], set) and not out["no_uncertainty"]
    assert abs(np.median(out["lum"]) - 10 ** -0.5) < 0.01
    assert np.all(out["lum"] > 0)


def test_sample_planet_missing_stays_none_and_flags():
    out = sample_planet(_row(pl_rade=np.nan, pl_radeerr1=np.nan, pl_radeerr2=np.nan,
                             st_tefferr1=np.nan, st_tefferr2=np.nan,
                             st_lum=np.nan, st_lumerr1=np.nan, st_lumerr2=np.nan), seed=0)
    assert out["rade"] is None and out["lum"] is None
    assert out["teff"] is not None and out["no_uncertainty"] == {"st_teff"}


def test_sample_planet_deterministic():
    a = sample_planet(_row(), n=500, seed=3)
    b = sample_planet(_row(), n=500, seed=3)
    assert all(np.array_equal(a[k], b[k]) for k in ("rade", "mass", "a", "lum"))


def test_positive_floor_is_normal_tiny():
    # Çok dar pozitif örnekleme: taban denormal olmamalı (np.finfo.tiny)
    s, _ = sample_split_normal(-5.0, 1e-3, -1e-3, 100, rng())
    assert np.all(s >= np.finfo(float).tiny)


def test_inf_and_na_treated_as_missing():
    assert sample_split_normal(float("inf"), 0.1, 0.1, 5, rng()) == (None, False)
    assert sample_split_normal(pd.NA, 0.1, 0.1, 5, rng()) == (None, False)
    s, flag = sample_split_normal(1.0, float("inf"), pd.NA, 5, rng())
    assert flag and np.all(s == 1.0)
