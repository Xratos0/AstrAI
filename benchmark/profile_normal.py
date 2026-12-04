"""Normal mod hız ölçümü: indirme ve analiz süreleri ayrı; analiz için cProfile ilk 15 satır.

Kullanım: python -m benchmark.profile_normal Kepler-8 [--label "Hız: başlangıç"]
Sonuç benchmark/dev_log.md dosyasına eklenir.
"""
import argparse
import cProfile
import io
import pstats
import tempfile
import time
from datetime import datetime
from pathlib import Path

import transit_analyzer as ta
from catalog_engine import get_stellar_parameters

DEV_LOG = Path(__file__).resolve().parent / "dev_log.md"


def measure(target):
    clean = ta.normalize_target_name(target)
    t0 = time.perf_counter()
    stellar = get_stellar_parameters(clean)
    segments, mission = ta.fetch_light_curves(clean)
    t_download = time.perf_counter() - t0

    with tempfile.TemporaryDirectory() as out:
        prof = cProfile.Profile()
        t1 = time.perf_counter()
        prof.enable()
        res = ta.analyze_segments(segments, mission, clean, stellar, fast=False, output_dir=out, tpf=None)
        prof.disable()
        t_analysis = time.perf_counter() - t1
    buf = io.StringIO()
    pstats.Stats(prof, stream=buf).sort_stats("cumulative").print_stats(15)
    return t_download, t_analysis, buf.getvalue(), res


def append_log(label, target, t_download, t_analysis, stats_text, res):
    if not DEV_LOG.exists():
        DEV_LOG.write_text("# Geliştirme günlüğü\n", encoding="utf-8")
    period = res.get("period_days")
    block = (f"\n## {label} ({target}, {datetime.now():%Y-%m-%d %H:%M})\n\n"
             f"- İndirme/arama süresi: {t_download:.1f} s\n"
             f"- Analiz süresi (normal mod, TPF yok): {t_analysis:.1f} s\n"
             f"- Sonuç: detected={res.get('detected')}, period_days={period}\n\n"
             f"cProfile (analiz, kümülatif ilk 15):\n\n```\n{stats_text.strip()}\n```\n")
    with DEV_LOG.open("a", encoding="utf-8") as f:
        f.write(block)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("--label", default="Hız: ölçüm")
    args = ap.parse_args()
    t_dl, t_an, stats_text, res = measure(args.target)
    print(f"indirme/arama: {t_dl:.1f} s | analiz: {t_an:.1f} s")
    print(stats_text)
    append_log(args.label, args.target, t_dl, t_an, stats_text, res)


if __name__ == "__main__":
    main()
