import numpy as np
import pandas as pd
import pytest

from benchmark.select_targets import select_targets


def _fake_koi(n=2000, seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    kepid = 1000
    while len(rows) < n:
        kepid += 1
        for k in range(int(rng.choice([1, 1, 1, 2, 3]))):
            if len(rows) >= n:
                break
            disp = rng.choice(["CONFIRMED", "FALSE POSITIVE", "CANDIDATE"], p=[0.3, 0.45, 0.25])
            band = rng.choice([0.5, 5, 25, 100, 400])
            period = float(band * rng.uniform(0.6, 1.4)) if band != 0.5 else float(rng.uniform(0.3, 0.99))
            fp = disp == "FALSE POSITIVE"
            rows.append(dict(
                kepid=kepid, kepoi_name=f"K{kepid:08d}.{k + 1:02d}",
                koi_disposition=disp, koi_period=period,
                koi_time0bk=float(rng.uniform(100, 300)),
                koi_depth=float(rng.uniform(50, 5000)),
                koi_duration=float(rng.uniform(1, 8)),
                koi_prad=float(rng.uniform(0.5, 20)),
                koi_ror=float(rng.uniform(0.01, 0.2)),
                koi_impact=float(rng.uniform(0, 1)),
                koi_model_snr=float(rng.uniform(5, 200)),
                koi_fpflag_ss=int(fp and rng.random() < 0.4),
                koi_fpflag_co=int(fp and rng.random() < 0.4),
                koi_fpflag_nt=int(fp and rng.random() < 0.4),
                koi_fpflag_ec=int(fp and rng.random() < 0.2),
            ))
    return pd.DataFrame(rows)


@pytest.fixture(scope="module")
def koi():
    return _fake_koi()


def test_selection_sizes_and_uniqueness(koi):
    t = select_targets(koi)
    assert len(t) == 200
    assert t["kepid"].is_unique
    assert (t["koi_disposition"] == "CONFIRMED").sum() == 120
    assert (t["koi_disposition"] == "FALSE POSITIVE").sum() == 80


def test_selection_is_deterministic(koi):
    a = select_targets(koi, seed=7)["kepoi_name"].tolist()
    b = select_targets(koi, seed=7)["kepoi_name"].tolist()
    assert a == b


def test_split_is_by_star_and_balanced(koi):
    t = select_targets(koi)
    assert t.groupby("kepid")["split"].nunique().max() == 1
    assert set(t["split"]) == {"dev", "test"}
    assert abs((t["split"] == "dev").sum() - 100) <= 2
    for disp, g in t.groupby("koi_disposition"):
        assert abs((g["split"] == "dev").mean() - 0.5) <= 0.05


def test_fp_types_represented(koi):
    t = select_targets(koi)
    fp = t[t["koi_disposition"] == "FALSE POSITIVE"]
    for col in ("koi_fpflag_ss", "koi_fpflag_co", "koi_fpflag_nt"):
        assert (fp[col] == 1).sum() >= 20


def test_confirmed_period_bands_balanced(koi):
    t = select_targets(koi)
    c = t[t["koi_disposition"] == "CONFIRMED"]
    bands = pd.cut(c["koi_period"], [0, 1, 10, 50, 200, np.inf], right=False)
    assert bands.value_counts().min() >= 20


def test_target_is_highest_snr_koi_of_star(koi):
    t = select_targets(koi)
    elig = koi[koi["koi_disposition"].isin(["CONFIRMED", "FALSE POSITIVE"])]
    best = elig.loc[elig.groupby("kepid")["koi_model_snr"].idxmax()].set_index("kepid")
    for _, r in t.iterrows():
        assert r["kepoi_name"] == best.loc[r["kepid"], "kepoi_name"]


def test_other_kois_recorded(koi):
    t = select_targets(koi)
    multi = t[t["other_koi_periods"].fillna("") != ""]
    assert len(multi) > 0
    for _, r in multi.head(20).iterrows():
        sib = koi[(koi["kepid"] == r["kepid"]) & (koi["kepoi_name"] != r["kepoi_name"])]
        got = sorted(float(x) for x in r["other_koi_periods"].split(";"))
        assert got == pytest.approx(sorted(sib["koi_period"]), rel=1e-4)
    single = t[~t["kepid"].isin(koi[koi.duplicated("kepid", keep=False)]["kepid"])]
    assert (single["other_koi_periods"].fillna("") == "").all()


def test_exclude_kepids_removes_whole_star(koi):
    base = select_targets(koi)
    multi = [k for k in base["kepid"] if (koi["kepid"] == k).sum() > 1]
    assert multi, "fixture should contain a selected multi-KOI star"
    kid = int(multi[0])
    t = select_targets(koi, exclude_kepids=frozenset({kid}))
    assert kid not in set(t["kepid"])
    assert len(t) == 200
    # sibling KOI of the excluded star must not leak in either
    assert not set(koi[koi["kepid"] == kid]["kepoi_name"]) & set(t["kepoi_name"])


def test_single_split_labels_all_rows(koi):
    t = select_targets(koi, single_split="test2")
    assert set(t["split"]) == {"test2"}
    assert len(t) == 200


def test_insufficient_fp_flag_raises():
    k = _fake_koi().copy()
    elig = k[k["koi_disposition"].isin(["CONFIRMED", "FALSE POSITIVE"])]
    best = elig.sort_values(["kepid", "koi_model_snr"], ascending=[True, False]).drop_duplicates("kepid")
    fp_best = best[best["koi_disposition"] == "FALSE POSITIVE"]
    keep = set(fp_best.index[:19])  # exactly 19 selectable FP stars carry the co flag
    k["koi_fpflag_co"] = 0
    k.loc[list(keep), "koi_fpflag_co"] = 1
    with pytest.raises(ValueError, match="co"):
        select_targets(k)


def test_default_call_unchanged():
    from pathlib import Path
    ref = pd.read_csv(Path(__file__).parent / "fixtures" / "select_default_seed42.csv")
    t = select_targets(_fake_koi(), seed=42)
    assert t[["kepoi_name", "split"]].reset_index(drop=True).equals(ref)
