"""Deterministik, grup-düzeyinde train/dev/test bölmesi.

Bölüm, grup anahtarının sha1'inden gelir; bu yüzden hangi alt küme yüklenirse yüklensin aynı
grup aynı bölüme düşer. Grup bir öznitelik değildir, yalnızca bölme için kullanılır.
Grup anahtarları: ML olayları "ml-<rgespit_event_id // 50>", yanlış pozitifler "fp-<ad>".

ML grup anahtarı 50 kimlikli bir bloktur; bir row group ya da gökyüzü bölgesi değildir. Üst kaynak
gözlem dosyası `(id − 3000) mod 16` kalanına göre 16 iç içe geçişten oluşur; bir row group aynı
kalandan, aralarında 16 fark olan ~21 kimlik taşır (docs/microlens-data-schema.md). Bu yüzden bir
50'lik blok 16 geçişe dağılır ve aynı row group'tan olaylar farklı bölümlere düşebilir. Grup başına
ortalama olay: 1500/sınıf önbelleğinde 2,66; 5000/sınıf hedef tablosunda 3,50 (10.000 ML olayı,
2860 grup). Train + dev'deki 2269 ML grubunun hiçbiri karışık sınıflı değil. Grup bootstrap
aralığı bu nedenle olay düzeyindeki aralığa yakındır. Row group vekiline göre ek duyarlılık
aralığı: bench/rowgroups.py + evaluate --rowgroup-map. Bölme dev ayarından sonra değiştirilmedi
(yeniden bölmek dev ayarını geçersiz kılardı).
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

import pandas as pd

from astrai.microlens.console import utf8_console
from astrai.microlens.data import rgespit
from astrai.microlens.schema import MLClass, MLLabel

SEED = 20261212
FRACS = (0.6, 0.2, 0.2)
SPLITS = ("train", "dev", "test")
ML_GROUP_SPAN = 50  # 50 ardışık rgespit_event_id bir grupta (row group / gökyüzü bölgesi değil; modül notu)


def group_position(group: str, seed: int = SEED) -> float:
    """sha1(f"{seed}:{group}") → [0, 1)."""
    h = hashlib.sha1(f"{seed}:{group}".encode()).hexdigest()
    return int(h, 16) / 16 ** len(h)


def split_of(group: str, seed: int = SEED, fracs: tuple = FRACS) -> str:
    if len(fracs) != 3 or abs(sum(fracs) - 1.0) > 1e-9:
        raise ValueError("fracs üç oran olmalı ve toplamı 1 olmalı")
    u, edge = group_position(group, seed), 0.0
    for name, f in zip(SPLITS, fracs):
        edge += f
        if u < edge:
            return name
    return SPLITS[-1]


def build_targets(labels: list[MLLabel], groups: dict[str, str], seed: int = SEED,
                  fracs: tuple[float, float, float] = FRACS) -> pd.DataFrame:
    """Kolonlar: event_id, cls, t0, tE, group, split. Her olayın grubu `groups`ta olmalı (KeyError)."""
    rows = []
    for lb in labels:
        g = groups[lb.event_id]
        rows.append({"event_id": lb.event_id, "cls": lb.cls.value, "t0": lb.t0, "tE": lb.tE,
                     "group": g, "split": split_of(g, seed, fracs)})
    return pd.DataFrame(rows, columns=["event_id", "cls", "t0", "tE", "group", "split"])


def groups_from_truth(ml_truth: dict[str, dict], fp_truth: dict[str, dict]) -> dict[str, str]:
    """Opak event_id → grup anahtarı (gerçek tablolarından)."""
    out = {eid: f"ml-{int(t['rgespit_event_id']) // ML_GROUP_SPAN}" for eid, t in ml_truth.items()}
    out.update({eid: f"fp-{t['name']}" for eid, t in fp_truth.items()})
    return out


def cache_paths(n_per_class: int, n_fp: int, seed: int, cache_dir: Path) -> tuple[Path, Path]:
    """(ML önbelleği, FP önbelleği). Yoksa rgespit kurar (ağ gerekir)."""
    return (rgespit._ensure_subset(n_per_class, seed, cache_dir, rgespit.REPO_ML, rgespit.REVISION),
            rgespit._ensure_false_positives(n_fp, seed, cache_dir, rgespit.REPO_FP, rgespit.REVISION_FP))


def targets_from_cache(n_per_class: int, n_fp: int, seed: int = 0,
                       cache_dir: Path = Path("data/microlens/cache"),
                       split_seed: int = SEED, fracs: tuple = FRACS) -> pd.DataFrame:
    """Önbellekteki altkümenin hedef tablosu (eğrileri okumaz, yalnızca altveri)."""
    ml, fp = cache_paths(n_per_class, n_fp, seed, cache_dir)
    labels = []
    for path in (ml, fp):
        for d in rgespit.cache_info(path)["labels"]:
            labels.append(MLLabel(**{**d, "cls": MLClass(d["cls"])}))
    groups = groups_from_truth(rgespit.load_truth(ml), rgespit.load_truth(fp))
    return build_targets(labels, groups, split_seed, fracs)


def main(argv=None) -> None:
    utf8_console()
    ap = argparse.ArgumentParser(description="Hedef tablosunu (train/dev/test) yazar.")
    ap.add_argument("--n-per-class", type=int, default=1500)
    ap.add_argument("--n-fp", type=int, default=1500)
    ap.add_argument("--seed", type=int, default=0, help="altküme tohumu")
    ap.add_argument("--cache-dir", type=Path, default=Path("data/microlens/cache"))
    ap.add_argument("--out", type=Path, default=Path("benchmark/microlens_targets.csv"))
    a = ap.parse_args(argv)
    df = targets_from_cache(a.n_per_class, a.n_fp, a.seed, a.cache_dir)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(a.out, index=False)
    print(df.groupby(["cls", "split"]).size().unstack(fill_value=0).to_string())


if __name__ == "__main__":
    main()
