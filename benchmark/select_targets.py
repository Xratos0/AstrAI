"""Ölçüt seti için tabakalı hedef seçimi (NASA Exoplanet Archive `cumulative`)."""
import argparse
import io
import urllib.parse
from pathlib import Path

import numpy as np
import pandas as pd
import requests

TAP_URL = "https://exoplanetarchive.ipac.caltech.edu/TAP/sync"
COLUMNS = [
    "kepid", "kepoi_name", "koi_disposition", "koi_period", "koi_time0bk",
    "koi_depth", "koi_duration", "koi_prad", "koi_ror", "koi_impact",
    "koi_model_snr", "koi_fpflag_ss", "koi_fpflag_co", "koi_fpflag_nt",
    "koi_fpflag_ec",
]
PERIOD_EDGES = [0, 1, 10, 50, 200, np.inf]  # <1, 1–10, 10–50, 50–200, >200 gün
FP_FLAGS = ("koi_fpflag_ss", "koi_fpflag_co", "koi_fpflag_nt")
MIN_PER_FP_FLAG = 20
OUT_PATH = Path(__file__).resolve().parent / "targets.csv"


def fetch_koi_table() -> pd.DataFrame:
    query = f"select {','.join(COLUMNS)} from cumulative"
    url = f"{TAP_URL}?query={urllib.parse.quote(query)}&format=csv"
    resp = requests.get(url, timeout=120)
    resp.raise_for_status()
    return pd.read_csv(io.StringIO(resp.text))


def _pick_confirmed(pool: pd.DataFrame, n: int, rng) -> pd.DataFrame:
    """Periyot bantlarına eşit kota; yetersiz bant kotası diğerlerinden dolar."""
    band = pd.cut(pool["koi_period"], PERIOD_EDGES, right=False, labels=False)
    per_band = [pool[band == b].sample(frac=1, random_state=int(rng.integers(2**31)))
                for b in range(len(PERIOD_EDGES) - 1)]
    nb = len(per_band)
    quota = [n // nb + (1 if i < n % nb else 0) for i in range(nb)]
    taken = [g.iloc[:q] for g, q in zip(per_band, quota)]
    short = n - sum(len(t) for t in taken)
    while short > 0:  # eksik kotayı en çok artığı olan banttan doldur
        left = [len(g) - len(t) for g, t in zip(per_band, taken)]
        if max(left) == 0:
            break
        i = int(np.argmax(left))
        taken[i] = per_band[i].iloc[:len(taken[i]) + 1]
        short -= 1
    return pd.concat(taken)


def _pick_fp(pool: pd.DataFrame, n: int, rng) -> pd.DataFrame:
    """Her ss/co/nt bayrağı için en az MIN_PER_FP_FLAG hedef, kalanı rastgele."""
    pool = pool.sample(frac=1, random_state=int(rng.integers(2**31)))
    chosen = []
    chosen_ids = set()
    for flag in FP_FLAGS:
        have = sum(1 for k in chosen if pool.loc[k, flag] == 1)
        for k in pool.index[pool[flag] == 1]:
            if have >= MIN_PER_FP_FLAG:
                break
            if k not in chosen_ids:
                chosen.append(k)
                chosen_ids.add(k)
                have += 1
        if have < MIN_PER_FP_FLAG:
            raise ValueError(f"Yetersiz FP havuzu: {flag} için {have}/{MIN_PER_FP_FLAG}")
    for k in pool.index:
        if len(chosen) >= n:
            break
        if k not in chosen_ids:
            chosen.append(k)
            chosen_ids.add(k)
    return pool.loc[chosen[:n]]


def _assign_split(targets: pd.DataFrame, rng) -> pd.Series:
    split = pd.Series("test", index=targets.index)
    for _, g in targets.groupby("koi_disposition"):
        idx = rng.permutation(g.index.to_numpy())
        split.loc[idx[: len(idx) // 2]] = "dev"
    return split


def select_targets(koi: pd.DataFrame, n_confirmed: int = 120, n_fp: int = 80,
                   seed: int = 42, exclude_kepids: frozenset = frozenset(),
                   single_split: str | None = None) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    koi = koi.reset_index(drop=True)
    need = ["koi_period", "koi_time0bk", "koi_depth", "koi_duration", "koi_model_snr"]
    elig = koi[koi["koi_disposition"].isin(["CONFIRMED", "FALSE POSITIVE"])].dropna(subset=need)
    if exclude_kepids:  # yıldız düzeyinde dışlama (KOI düzeyinde değil)
        elig = elig[~elig["kepid"].isin(exclude_kepids)]
    # yıldız başına tek hedef: en yüksek koi_model_snr; sınıf = o KOI'nin disposition'ı
    best = (elig.sort_values(["kepid", "koi_model_snr", "kepoi_name"], ascending=[True, False, True])
            .drop_duplicates("kepid"))
    conf = best[best["koi_disposition"] == "CONFIRMED"]
    fp = best[best["koi_disposition"] == "FALSE POSITIVE"]
    if len(conf) < n_confirmed or len(fp) < n_fp:
        raise ValueError(f"Yetersiz havuz: {len(conf)} CONFIRMED, {len(fp)} FALSE POSITIVE")
    t = pd.concat([_pick_confirmed(conf, n_confirmed, rng), _pick_fp(fp, n_fp, rng)])
    t = t.sort_values("kepoi_name").reset_index(drop=True)
    t["split"] = single_split if single_split else _assign_split(t, rng)

    def others(row):
        sib = koi[(koi["kepid"] == row["kepid"]) & (koi["kepoi_name"] != row["kepoi_name"])]
        return ";".join(f"{p:.8g}" for p in sib["koi_period"].dropna())

    t["other_koi_periods"] = t.apply(others, axis=1)
    return t


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--exclude", type=Path, default=None,
                    help="kepid'lerini dışlayacak hedef CSV'si")
    ap.add_argument("--single-split", default=None,
                    help="tüm satırlara bu bölüm adını ver (ör. test2)")
    ap.add_argument("--out", type=Path, default=OUT_PATH)
    args = ap.parse_args(argv)
    exclude = frozenset()
    if args.exclude is not None:
        exclude = frozenset(int(k) for k in pd.read_csv(args.exclude)["kepid"])
    koi = fetch_koi_table()
    t = select_targets(koi, seed=args.seed, exclude_kepids=exclude,
                       single_split=args.single_split)
    t.to_csv(args.out, index=False, encoding="utf-8")
    print(f"{len(t)} targets written: {args.out}")


if __name__ == "__main__":
    main()
