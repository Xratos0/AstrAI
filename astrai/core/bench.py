"""Yeniden kullanılabilir benchmark araçları: JSONL deposu, bootstrap oranları, durma kuralı."""
from __future__ import annotations

import json
import operator
import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np

_OPS = {">=": operator.ge, "<=": operator.le}


def append_jsonl(path: Path, row: dict) -> None:
    """Tek satır ekler (ensure_ascii=False); flush + fsync."""
    line = json.dumps(row, ensure_ascii=False) + "\n"
    with open(path, "a", encoding="utf-8") as f:
        f.write(line)
        f.flush()
        os.fsync(f.fileno())


def prune_jsonl(path: Path, key: str, coerce=None) -> set:
    """Dosyayı atomik olarak yeniden yazar: yalnızca geçerli JSON ve error=None satırlar kalır.

    Yırtık, `key`'siz ve hatalı satırlar düşer; aynı anahtar tekrarlanırsa ilki kalır.
    `coerce` verilirse anahtar değerine uygulanır (ValueError/TypeError -> satır atılır).
    Tamamlanmış anahtar değerlerini döndürür."""
    path = Path(path)
    if not path.exists():
        return set()
    kept, done = [], set()
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                row = json.loads(line)
                kid = row[key]
                if coerce is not None:
                    kid = coerce(kid)
                hash(kid)
            except (ValueError, KeyError, TypeError):
                continue
            if not isinstance(row, dict) or row.get("error") is not None or kid in done:
                continue
            done.add(kid)
            kept.append(json.dumps(row, ensure_ascii=False) + "\n")
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.writelines(kept)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    return done


def bootstrap_rates(flags: dict, n_boot: int = 2000, seed: int = 0, level: float = 0.95) -> dict:
    """Her anahtar için (pay, payda) bool dizilerinden yüzdelik güven aralığı.

    Hedefler birlikte yeniden örneklenir (her yinelemede tek ortak indeks vektörü);
    payda 0 olan örnekler o anahtar için atlanır. Hiç tanımlı örnek yoksa None.
    Tüm diziler (pay ve payda, tüm anahtarlarda) aynı uzunlukta olmalı; değilse ValueError."""
    flags = {k: (np.asarray(a, dtype=bool), np.asarray(b, dtype=bool)) for k, (a, b) in flags.items()}
    lengths = {k: (len(num), len(den)) for k, (num, den) in flags.items()}
    if len({n for pair in lengths.values() for n in pair}) > 1:
        raise ValueError(f"bootstrap_rates: dizi uzunlukları farklı: {lengths}")
    n = len(next(iter(flags.values()))[0]) if flags else 0
    rng = np.random.default_rng(seed)
    samples = {k: [] for k in flags}
    for _ in range(n_boot if n else 0):
        idx = rng.integers(0, n, n)
        for k, (num, den) in flags.items():
            d = den[idx].sum()
            if d != 0:
                samples[k].append(float(num[idx].sum()) / float(d))
    a = (1.0 - level) / 2.0 * 100.0
    return {k: (tuple(float(x) for x in np.percentile(v, [a, 100.0 - a])) if v else None)
            for k, v in samples.items()}


@dataclass
class StopRule:
    thresholds: dict  # metrik -> (">=" | "<=", eşik)
    max_rounds: int

    def __post_init__(self):
        for name, (op, _limit) in self.thresholds.items():
            if op not in _OPS:
                raise ValueError(f"StopRule: {name!r} için geçersiz operatör {op!r} (beklenen: {sorted(_OPS)})")

    def met(self, metrics: dict) -> bool:
        """Tüm eşikler sağlanıyorsa True; eksik/None metrik sağlanmamış sayılır."""
        for name, (op, limit) in self.thresholds.items():
            v = metrics.get(name)
            if v is None or not _OPS[op](v, limit):
                return False
        return True

    def should_stop(self, metrics: dict, rounds_done: int) -> bool:
        """Durulmalı mı: eşikler sağlandıysa ya da tur sınırına ulaşıldıysa.

        Turları çağıran sayar: `rounds_done` o ana dek tamamlanan iyileştirme turu sayısıdır."""
        return self.met(metrics) or rounds_done >= self.max_rounds
