"""Ölçüt özetini bir kez hesaplayıp `demo/benchmark.json` olarak yazar (bootstrap yavaştır).

Kullanım: python -m scripts.build_benchmark [--n-boot 2000]
"""
import argparse
import json
from pathlib import Path

import pandas as pd

from api.benchmark_summary import build_summary

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "demo" / "benchmark.json"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="demo/benchmark.json üretir")
    ap.add_argument("--n-boot", type=int, default=2000)
    a = ap.parse_args(argv)
    summary = build_summary(ROOT / "benchmark" / "rapor" / "data",
                            pd.read_csv(ROOT / "benchmark" / "targets.csv"), n_boot=a.n_boot)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(summary, ensure_ascii=False, indent=1, allow_nan=False), encoding="utf-8")
    print(f"yazıldı: {OUT} ({OUT.stat().st_size / 1024:.1f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
