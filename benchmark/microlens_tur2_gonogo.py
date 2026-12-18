"""Tur 2 yerel ön deneme (go/no-go): sürüm 1 ve sürüm 2 öznitelikleri, yerel sınırlı altkümede.

Durma kuralının ölçümü DEĞİLDİR: yerel önbellek (sınıf başına 1500 olay) ve yerel hedef tablosu
(benchmark/microlens_targets.csv, aynı grup karması bölmesi) üzerinde, yalnız tam kesitle.

Sıra: (1) hedef tablosundan test bölümü her şeyden ÖNCE atılır; test olayları hiçbir hesaba
katılmaz (önbellek akışı tüm olayları çözer, ama kimliği örneklenmemiş her olay ilk satırda
atlanır; etiketi ya da özniteliği kullanılmaz). (2) Sınıf başına tohumlu ≈400 train + ≈300 dev olay seçilir (dev'de
o kadar yoksa hepsi). (3) Her olay için standart fit + dayanıklı fit + sürüm 2 öznitelikleri
(sürüm 1 alanları sürüm 2'nin birebir alt kümesidir; ayrıca ayrı hesaplanıp karşılaştırılır).
(4) Sınıflandırıcı sürüm 1 ve sürüm 2 train öznitelikleriyle ayrı ayrı eğitilir; dev'de
gezegensel–tek mercek AUC, %3 / %5 yanlış pozitifte TPR (ham ve kalibre) ve mevcut eşiklerle
decide_microlens üzerinden anomaly_recall / single_false_anomaly / variable_catch yazılır.
Eşik ayarı yapılmaz.

    python -X utf8 -m benchmark.microlens_tur2_gonogo --workers 4
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):  # numpy'den önce
    os.environ[_v] = "1"

import argparse  # noqa: E402
import json  # noqa: E402
import multiprocessing as mp  # noqa: E402
import time  # noqa: E402
from collections import deque  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from astrai.microlens import classify  # noqa: E402
from astrai.microlens.bench.runner import _fit_dict  # noqa: E402
from astrai.microlens.features import FEATURE_NAMES, FEATURE_NAMES_V1, extract  # noqa: E402
from astrai.microlens.fit import PSPLFit, _fit_pspl_full, _robust  # noqa: E402
from astrai.microlens.schema import MLClass  # noqa: E402
from astrai.microlens.vetting import ANOMALY_MIN_BINNED_RUN, ANOMALY_MIN_RUN, MLStatus, decide_microlens  # noqa: E402
from benchmark.microlens_dev_explore import CLASSES, roc_row  # noqa: E402

N_CACHE = 1500  # yerel önbellek: sınıf başına 1500 (ML) + 1500 (yanlış pozitif)


def sample_ids(targets: pd.DataFrame, n_train: int, n_dev: int, seed: int) -> dict[str, str]:
    """event_id → bölüm. Test satırları burada zaten yoktur (çağıran önce atar)."""
    assert not (targets["split"] == "test").any()
    rng = np.random.default_rng(seed)
    out: dict[str, str] = {}
    for (split, _cls), sub in targets.sort_values("event_id").groupby(["split", "cls"]):
        n = n_train if split == "train" else n_dev
        ids = sub["event_id"].to_numpy()
        take = ids if len(ids) <= n else rng.choice(ids, size=n, replace=False)
        out.update({str(e): split for e in take})
    return out


def work(args) -> dict:
    """Tek olay: standart fit (fit_pspl ile aynı yol) + dayanıklı fit + öznitelikler, süreler.
    runner.run_event'in tam kesitiyle aynı hesap (fit_pspl_pair = _fit_pspl_full + _robust)."""
    lc, event_id, split, truth = args
    t0 = time.perf_counter()
    std, starts, data = _fit_pspl_full(lc, None)
    t1 = time.perf_counter()
    f1 = extract(lc, std, version=1)
    t2 = time.perf_counter()
    rob = _robust(data, std, starts) if data.ok else std
    t3 = time.perf_counter()
    f2 = extract(lc, std, robust=rob)
    t4 = time.perf_counter()
    return {"event_id": event_id, "split": split, "truth_cls": truth, "fit": _fit_dict(std),
            "feats": f2, "v1_subset_equal": f1 == {k: f2[k] for k in FEATURE_NAMES_V1},
            "t_fit": t1 - t0, "t_ext_v1": t2 - t1, "t_robust": t3 - t2, "t_ext_v2": t4 - t3}


def compute(ids: dict[str, str], out: Path, cache_dir: Path, workers: int) -> None:
    from astrai.microlens.data import rgespit

    done = set()
    if out.exists():
        with open(out, encoding="utf-8") as f:
            for line in f:
                try:
                    done.add(json.loads(line)["event_id"])
                except (ValueError, KeyError):
                    continue
    todo = set(ids) - done
    print(f"hesaplanacak olay: {len(todo)} (önceden hazır: {len(done & set(ids))})", flush=True)
    if not todo:
        return

    def events():
        for it in (rgespit.iter_subset(N_CACHE, 0, cache_dir=cache_dir),
                   rgespit.iter_false_positives(N_CACHE, 0, cache_dir=cache_dir)):
            for lc, label in it:
                if label.event_id not in todo:   # örneklenmemiş (test dahil) olay: hemen atla
                    continue
                yield lc, label.event_id, ids[label.event_id], label.cls.value

    pending: deque = deque()
    n_written = 0
    with mp.Pool(workers) as pool, open(out, "a", encoding="utf-8") as f:
        def flush(keep: int) -> None:
            nonlocal n_written
            while len(pending) > keep:
                row = pending.popleft().get()
                f.write(json.dumps(row) + "\n")
                f.flush()
                n_written += 1
                if n_written % 100 == 0:
                    print(f"  {n_written}/{len(todo)}", flush=True)

        for args in events():
            pending.append(pool.apply_async(work, (args,)))
            flush(2 * workers)
        flush(0)


def _load(out: Path, ids: dict[str, str]) -> list[dict]:
    rows = {}
    with open(out, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if r["event_id"] in ids:
                rows[r["event_id"]] = r
    return list(rows.values())


def _probs_dicts(model, X: pd.DataFrame) -> list[dict]:
    P = classify.predict_proba(model, X)
    return [{MLClass(c): float(p[c]) for c in P.columns} for _, p in P.iterrows()]


def _rates(dev: list[dict], probs: list[dict], drop: tuple[str, ...]) -> dict:
    st = []
    for r, p in zip(dev, probs):
        feats = {k: v for k, v in r["feats"].items() if k not in drop}
        st.append(decide_microlens(PSPLFit(**r["fit"]), feats, p)["status"])
    st = np.array([s is MLStatus.ANOMALY for s in st]), np.array([s is MLStatus.VARIABLE for s in st])
    truth = np.array([r["truth_cls"] for r in dev])
    pl, si, va = truth == "planetary_anomaly", truth == "single_lens", truth == "variable_or_artifact"
    return {"anomaly_recall": float(st[0][pl].mean()), "single_false_anomaly": float(st[0][si].mean()),
            "variable_catch": float(st[1][va].mean())}


def evaluate(rows: list[dict], seed: int) -> dict:
    tr = [r for r in rows if r["split"] == "train"]
    dev = [r for r in rows if r["split"] == "dev"]
    ytr = [MLClass(r["truth_cls"]) for r in tr]
    ydv = np.array([CLASSES.index(r["truth_cls"]) for r in dev])
    Xtr = pd.DataFrame([r["feats"] for r in tr])
    Xdv = pd.DataFrame([r["feats"] for r in dev])
    res = {}
    for ver, names in (("v1", FEATURE_NAMES_V1), ("v2", FEATURE_NAMES)):
        m = classify.train(Xtr, ytr, seed=seed, feature_names=names)
        order = [[c.value for c in m.classes].index(k) for k in CLASSES]
        raw = classify._raw(m, Xdv)[:, order]
        probs = _probs_dicts(m, Xdv)
        cal = np.array([[p[MLClass(k)] for k in CLASSES] for p in probs])
        res[ver] = {"raw": roc_row(raw[:, 0], ydv), "cal": roc_row(cal[:, 0], ydv),
                    # v1 satırlarında binned alanı yok: dal kapalı. v2 iki kez: yalnız nokta dizisi,
                    # sonra binned dal açık.
                    "gate_run": _rates(dev, probs, drop=tuple(k for k in FEATURE_NAMES if k not in names)
                                       + ("binned_run_1h",)),
                    "gate_binned": _rates(dev, probs, drop=()) if ver == "v2" else None}
    return res


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="Tur 2 yerel go/no-go (test bölümü okunmaz).")
    ap.add_argument("--targets", type=Path, default=Path("benchmark/microlens_targets.csv"))
    ap.add_argument("--cache-dir", type=Path, default=Path("data/microlens/cache"))
    ap.add_argument("--out", type=Path, default=Path("benchmark/microlens_results/tur2_gonogo_feats.jsonl"))
    ap.add_argument("--n-train", type=int, default=400)
    ap.add_argument("--n-dev", type=int, default=300)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args(argv)

    t_wall = time.perf_counter()
    targets = pd.read_csv(a.targets)
    targets = targets[targets["split"] != "test"].reset_index(drop=True)   # (1) test önce atılır
    ids = sample_ids(targets, a.n_train, a.n_dev, a.seed)                  # (2)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    compute(ids, a.out, a.cache_dir, a.workers)                            # (3)
    t_feat = time.perf_counter() - t_wall
    rows = _load(a.out, ids)
    assert all(r["split"] in ("train", "dev") for r in rows)
    res = evaluate(rows, a.seed)                                           # (4)

    cnt = pd.DataFrame([(r["split"], r["truth_cls"]) for r in rows], columns=["split", "cls"])
    print("\nolay sayısı (bölüm × sınıf):")
    print(cnt.groupby(["cls", "split"]).size().unstack().to_string())
    print(f"sürüm 1 alanları sürüm 2'nin alt kümesiyle aynı: "
          f"{sum(r['v1_subset_equal'] for r in rows)}/{len(rows)}")
    rt = pd.DataFrame([{k: r[k] for k in ("t_fit", "t_ext_v1", "t_robust", "t_ext_v2")} for r in rows])
    v1, v2 = rt.t_fit + rt.t_ext_v1, rt.t_fit + rt.t_robust + rt.t_ext_v2
    print(f"olay başına süre (tam kesit, tek iş parçacığı, medyan / ortalama): sürüm 1 "
          f"{v1.median():.2f} / {v1.mean():.2f} s; sürüm 2 {v2.median():.2f} / {v2.mean():.2f} s; "
          f"fark {(v2 - v1).median():.2f} / {(v2 - v1).mean():.2f} s "
          f"(dayanıklı fit {rt.t_robust.median():.2f} / {rt.t_robust.mean():.2f} s)")

    print("\n| sürüm | AUC ham | TPR@3% ham | TPR@5% ham | AUC kalibre | TPR@3% kalibre | TPR@5% kalibre |")
    print("|---|---|---|---|---|---|---|")
    for ver in ("v1", "v2"):
        r_, c_ = res[ver]["raw"], res[ver]["cal"]
        print(f"| {ver} | {r_['auc']:.3f} | {r_['tpr3']:.3f} | {r_['tpr5']:.3f} | {c_['auc']:.3f} | "
              f"{c_['tpr3']:.3f} | {c_['tpr5']:.3f} |")
    print(f"\n| sürüm, kural 4 kapısı | anomaly_recall | single_false_anomaly | variable_catch |")
    print("|---|---|---|---|")
    for ver, key, label in (("v1", "gate_run", f"v1, run ≥ {ANOMALY_MIN_RUN}"),
                            ("v2", "gate_run", f"v2, run ≥ {ANOMALY_MIN_RUN}"),
                            ("v2", "gate_binned",
                             f"v2, run ≥ {ANOMALY_MIN_RUN} ya da binned ≥ {ANOMALY_MIN_BINNED_RUN}")):
        g = res[ver][key]
        print(f"| {label} | {g['anomaly_recall']:.3f} | {g['single_false_anomaly']:.3f} | "
              f"{g['variable_catch']:.3f} |")

    dev = [r for r in rows if r["split"] == "dev"]
    for cls in ("planetary_anomaly", "single_lens"):
        f = pd.DataFrame([r["feats"] for r in dev if r["truth_cls"] == cls])
        run_ok = f.max_resid_run >= ANOMALY_MIN_RUN
        bin_ok = f.binned_run_1h >= ANOMALY_MIN_BINNED_RUN
        print(f"dev {cls}: run ≥ {ANOMALY_MIN_RUN} {run_ok.mean():.3f}; binned ≥ {ANOMALY_MIN_BINNED_RUN} "
              f"{bin_ok.mean():.3f}; ikisinden biri {(run_ok | bin_ok).mean():.3f} (olasılık kapısı öncesi)")
    print(f"\nöznitelik hesabı {t_feat:.0f} s, toplam duvar süresi {time.perf_counter() - t_wall:.0f} s "
          f"({a.workers} işçi)")


if __name__ == "__main__":
    main()
