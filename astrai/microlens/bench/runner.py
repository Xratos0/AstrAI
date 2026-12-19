"""Ağır geçiş: her olay için fit_pspl + dayanıklı fit + extract, dört kesitte. Model yok.

Kesitler: full (tüm eğri), m5 / 0 / p5 (t0_gerçek + {-5, 0, +5} gün; yalnızca değerlendirme için
kesit zamanı seçer, fite girmez). Eğitim bölümü yalnız `full`. < 20 noktalı kesit None.
Gerçek t0'ı olmayan olaylarda (yanlış pozitifler) yalnız `full` hesaplanır.
Statü ve olasılık burada hesaplanmaz; bkz. evaluate.py. Her olay tek satır JSONL; satır
`feat_version` taşır (features.FEATURE_VERSION). `fit` alanı standart fittir (statü kuralları onu
okur); dayanıklı fit yalnız özniteliklere girer. `robust` alanı dayanıklı fitin durumunu yazar
(meta veri, öznitelik değil; geri düşme oranı ölçülebilsin diye): computed (olay dışı kesitte
atlanır), converged, usable, tE, at_bound, chi2 ve robust_used (sürüm 2 alanları ondan mı).
"""
from __future__ import annotations

import argparse
import math
import multiprocessing as mp
import time
from collections import deque
from pathlib import Path

import numpy as np
import pandas as pd

from astrai.core.bench import append_jsonl, prune_jsonl
from astrai.microlens.cadence import truncate
from astrai.microlens.console import utf8_console
from astrai.microlens.features import FEATURE_VERSION, _usable, extract, is_event, robust_used
from astrai.microlens.fit import PSPLFit, fit_pspl_pair
from astrai.microlens.schema import MLLabel, MLLightCurve

MIN_CUT_POINTS = 20
CUT_OFFSETS = {"m5": -5.0, "0": 0.0, "p5": 5.0}
CUT_NAMES = ("full", *CUT_OFFSETS)
FIT_FIELDS = ("t0", "u0", "tE", "fs", "fb", "chi2", "chi2_flat", "dof", "converged", "at_bound")


def _fit_dict(fit: PSPLFit) -> dict:
    d = {k: getattr(fit, k) for k in FIT_FIELDS}
    for k in ("converged", "at_bound"):
        d[k] = bool(d[k])
    d["dof"] = int(d["dof"])
    return {k: (float(v) if isinstance(v, (float, np.floating)) else v) for k, v in d.items()}


def _cut(lc: MLLightCurve) -> dict | None:
    if len(lc.t) < MIN_CUT_POINTS:
        return None
    fit, robust = fit_pspl_pair(lc, when=is_event)   # olay dışı kesitte dayanıklı fit atlanır
    feats = extract(lc, fit, robust=robust)
    return {"fit": _fit_dict(fit), "feats": {k: float(v) for k, v in feats.items()},
            "robust": _robust_dict(fit, robust)}


def _num(x) -> float | None:
    """Sonlu değilse None (satır geçerli JSON kalsın)."""
    return float(x) if x is not None and math.isfinite(float(x)) else None


def _robust_dict(fit: PSPLFit, robust: PSPLFit | None) -> dict:
    if robust is None:
        return {"computed": False, "converged": False, "usable": False, "tE": None,
                "at_bound": None, "chi2": None, "robust_used": False}
    return {"computed": True, "converged": bool(robust.converged), "usable": bool(_usable(robust)),
            "tE": _num(robust.tE), "at_bound": bool(robust.at_bound), "chi2": _num(robust.chi2),
            "robust_used": bool(robust_used(fit, robust))}


def run_event(lc: MLLightCurve, label: MLLabel, split: str, group: str | None = None) -> dict:
    """Bir olayın ağır satırı. Hata yakalanır, `error`a yazılır (prune_jsonl yeniden dener)."""
    t_start = time.perf_counter()
    cuts: dict = {}
    error = None
    try:
        cuts["full"] = _cut(lc)
        t0 = label.t0
        if split != "train" and t0 is not None and math.isfinite(t0):
            for name, dt in CUT_OFFSETS.items():
                cuts[name] = _cut(truncate(lc, t0 + dt))
        elif split != "train":
            cuts.update({name: None for name in CUT_OFFSETS})
    except Exception as e:  # noqa: BLE001 - tek olay tüm koşuyu düşürmesin
        cuts, error = {}, f"{type(e).__name__}: {e}"
    return {"event_id": label.event_id, "split": split, "truth_cls": label.cls.value, "group": group,
            "cuts": cuts, "runtime_s": time.perf_counter() - t_start, "error": error,
            "feat_version": FEATURE_VERSION}


def _work(args) -> dict:
    return run_event(*args)


def _error_row(eid: str, split: str, err: Exception, truth_cls: str | None = None,
               group: str | None = None) -> dict:
    return {"event_id": eid, "split": split, "truth_cls": truth_cls, "group": group, "cuts": {},
            "runtime_s": None, "error": f"{type(err).__name__}: {err}", "feat_version": FEATURE_VERSION}


def run_events(events, meta: dict[str, tuple[str, str]], out: Path, workers: int = 1,
               limit: int | None = None) -> int:
    """`events`: (MLLightCurve, MLLabel) akışı; `meta`: event_id → (split, grup) yalnızca koşulacaklar.

    Çıktıda tamamlanmış olaylar atlanır (hatalı satırlar silinip yeniden denenir). Bellekte en çok
    ~2×workers eğri bulunur. Bu koşuda yazılan satır sayısını döndürür."""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    todo = set(meta) - prune_jsonl(out, key="event_id")
    pending: deque = deque()
    written = 0
    pool = mp.Pool(workers) if workers > 1 else None

    def flush(n_keep: int) -> None:
        nonlocal written
        while len(pending) > n_keep:
            eid, res, truth_cls = pending.popleft()
            try:
                row = res.get() if pool else res
            except Exception as e:  # noqa: BLE001 - işçi çöktü
                row = _error_row(
                    eid, meta[eid][0], e, truth_cls=truth_cls, group=meta[eid][1])
            append_jsonl(out, row)
            written += 1

    try:
        for lc, label in events:
            if not todo or (limit is not None and written + len(pending) >= limit):
                break
            if label.event_id not in todo:
                continue
            todo.discard(label.event_id)
            split, group = meta[label.event_id]
            if pool:
                pending.append((label.event_id, pool.apply_async(_work, ((lc, label, split, group),)),
                                label.cls.value))
            else:
                pending.append((label.event_id, run_event(lc, label, split, group), label.cls.value))
            flush(2 * workers if pool else 0)
        flush(0)
    finally:
        if pool:
            pool.close()
            pool.join()
    return written


def iter_events(n_per_class: int, n_fp: int, seed: int, cache_dir: Path):
    """Önbellekteki ML ve FP olaylarını tek tek verir (cache_dir uçtan uca geçer)."""
    from astrai.microlens.data import rgespit
    yield from rgespit.iter_subset(n_per_class, seed, cache_dir=cache_dir)
    yield from rgespit.iter_false_positives(n_fp, seed, cache_dir=cache_dir)


def main(argv=None) -> None:
    utf8_console()
    ap = argparse.ArgumentParser(description="Kör benchmark ağır geçişi (kaldığı yerden devam eder).")
    ap.add_argument("--targets", type=Path, default=Path("benchmark/microlens_targets.csv"))
    ap.add_argument("--split", choices=["all", "train", "dev", "test", "ext2018"], required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--cache-dir", type=Path, default=Path("data/microlens/cache"))
    ap.add_argument("--n-per-class", type=int, default=1500)
    ap.add_argument("--n-fp", type=int, default=1500)
    ap.add_argument("--seed", type=int, default=0, help="altküme tohumu")
    ap.add_argument("--limit", type=int, default=None, help="bu koşuda en çok K olay")
    a = ap.parse_args(argv)

    if a.split == "ext2018":
        from astrai.microlens.data import challenge2018
        lcs, labels = challenge2018.load()
        meta = {lb.event_id: ("ext2018", "ext2018") for lb in labels}
        events = iter(zip(lcs, labels))
    else:
        t = pd.read_csv(a.targets)
        if a.split != "all":
            t = t[t.split == a.split]
        meta = {r.event_id: (r.split, r.group) for r in t.itertuples()}
        events = iter_events(a.n_per_class, a.n_fp, a.seed, a.cache_dir)
    t_wall = time.perf_counter()
    n = run_events(events, meta, a.out, workers=a.workers, limit=a.limit)
    print(f"{n} olay yazildi, {time.perf_counter() - t_wall:.1f} s -> {a.out}")


if __name__ == "__main__":
    main()
