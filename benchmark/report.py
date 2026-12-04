"""Benchmark portföy raporu: rapor.md + 4 grafik.

Kullanım: python -m benchmark.report --results <jsonl> --out benchmark/rapor
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from benchmark.metrics import _load_results, period_match, score, stop_rule_met  # noqa: E402

DASH = "—"
DPI = 130
MATCH_COLORS = {"match": "#2a9d8f", "double": "#e9c46a", "half": "#f4a261",
                "wrong": "#e63946", "none": "#8d99ae"}


def _merge(results: pd.DataFrame, targets: pd.DataFrame) -> pd.DataFrame:
    drop = [c for c in targets.columns if c in results.columns and c != "kepid"]
    df = results.drop(columns=drop).merge(targets, on="kepid", how="left")
    err = df["error"].notna() if "error" in df else pd.Series(False, index=df.index)
    df["_err"] = err
    df["detected"] = df["detected"].fillna(False).astype(bool) & ~err
    return df


def _pct(x):
    return DASH if x is None else f"%{100 * x:.1f}"


def _num(x, fmt="{:.3f}"):
    return DASH if x is None else fmt.format(x)


def _save(fig, path: Path):
    fig.tight_layout()
    fig.savefig(path, dpi=DPI)
    plt.close(fig)


def _note(ax, text):
    ax.text(0.5, 0.5, text, ha="center", va="center", transform=ax.transAxes, wrap=True)
    ax.set_xticks([])
    ax.set_yticks([])


def _confirmed_detected(df):
    d = df[(df["truth_class"] == "CONFIRMED") & df["detected"]].copy()
    d["pm_cls"] = [period_match(r.period_days, r.koi_period) for r in d.itertuples()]
    return d


def _plot_period(df, path):
    d = _confirmed_detected(df)
    fig, ax = plt.subplots(figsize=(6, 5))
    if d.empty:
        _note(ax, "Tespit edilen CONFIRMED hedef yok")
    else:
        for cls, color in MATCH_COLORS.items():
            s = d[d["pm_cls"] == cls]
            if len(s):
                ax.scatter(s["koi_period"], s["period_days"], s=22, color=color,
                           label=f"{cls} ({len(s)})", alpha=0.85)
        lo = float(min(d["koi_period"].min(), d["period_days"].min())) * 0.8
        hi = float(max(d["koi_period"].max(), d["period_days"].max())) * 1.25
        xs = np.array([lo, hi])
        ax.plot(xs, xs, color="k", lw=0.8, ls="--")
        ax.plot(xs, 2 * xs, color="gray", lw=0.6, ls=":")
        ax.plot(xs, xs / 2, color="gray", lw=0.6, ls=":")
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlim(lo, hi)
        ax.set_ylim(lo, hi)
        ax.set_xlabel("Katalog periyodu (gün)")
        ax.set_ylabel("Bulunan periyot (gün)")
        ax.legend(fontsize=8)
    ax.set_title("Periyot doğruluğu (CONFIRMED)")
    _save(fig, path)


def _plot_radius(df, path):
    d = _confirmed_detected(df)
    d = d[d["pm_cls"] == "match"]
    vals = []
    for r in d.itertuples():
        m, c = r.rp_earth, r.koi_prad
        if pd.notna(m) and pd.notna(c) and c != 0:
            vals.append((float(m) - float(c)) / float(c))
    fig, ax = plt.subplots(figsize=(6, 4))
    if not vals:
        _note(ax, "Periyodu eşleşen hedef için yarıçap hatası hesaplanamadı")
    else:
        ax.hist(vals, bins=min(30, max(5, len(vals) // 2)), color="#457b9d")
        ax.axvline(0, color="k", lw=0.8)
        ax.axvline(float(np.median(vals)), color="#e63946", lw=1.2, ls="--",
                   label=f"medyan {np.median(vals):+.2f}")
        ax.set_xlabel("Göreli yarıçap hatası (ölçülen - katalog) / katalog")
        ax.set_ylabel("Hedef sayısı")
        ax.legend(fontsize=8)
    ax.set_title("Yarıçap hatası (periyodu eşleşen CONFIRMED)")
    _save(fig, path)


def _plot_confusion(df, path):
    status = df["status"].where(~df["_err"], "HATA").fillna("DURUM YOK")
    tab = pd.crosstab(df["truth_class"], status)
    fig, ax = plt.subplots(figsize=(max(6, 1.4 * max(tab.shape[1], 1) + 2), 3.5 + 0.4 * tab.shape[0]))
    if tab.empty:
        _note(ax, "Veri yok")
    else:
        ax.imshow(tab.values, cmap="Blues")
        ax.set_xticks(range(tab.shape[1]))
        ax.set_xticklabels(tab.columns, rotation=30, ha="right", fontsize=8)
        ax.set_yticks(range(tab.shape[0]))
        ax.set_yticklabels(tab.index, fontsize=8)
        top = tab.values.max() or 1
        for i in range(tab.shape[0]):
            for j in range(tab.shape[1]):
                v = int(tab.values[i, j])
                ax.text(j, i, str(v), ha="center", va="center",
                        color="white" if v > top / 2 else "black")
        ax.set_xlabel("Sistem durumu")
        ax.set_ylabel("Katalog sınıfı")
    ax.set_title("Karışıklık matrisi")
    _save(fig, path)


def _plot_roc(df, path):
    from sklearn.metrics import roc_auc_score, roc_curve
    fig, ax = plt.subplots(figsize=(5.5, 5))
    drawn = 0
    d0 = df[df["detected"]]
    for col, label, color in (("ml_prob_physical", "fiziksel", "#2a9d8f"),
                              ("ml_prob_legacy", "eski", "#e76f51")):
        if col not in d0:
            continue
        d = d0[d0[col].notna()]
        y = (d["truth_class"] == "CONFIRMED").astype(int)
        if len(d) == 0 or y.nunique() < 2:
            continue
        s = d[col].astype(float)
        fpr, tpr, _ = roc_curve(y, s)
        ax.plot(fpr, tpr, color=color, label=f"{label} (AUC {roc_auc_score(y, s):.3f})")
        drawn += 1
    if drawn:
        ax.plot([0, 1], [0, 1], color="gray", ls=":", lw=0.8)
        ax.set_xlabel("Yanlış pozitif oranı")
        ax.set_ylabel("Doğru pozitif oranı")
        ax.legend(fontsize=8, loc="lower right")
    else:
        _note(ax, "ROC hesaplanamadı:\nher iki sınıftan da tespit edilmiş örnek yok")
    ax.set_title("ML sınıflandırıcı ROC")
    _save(fig, path)


def _error_lines(df) -> list[str]:
    lines = []
    for r in _confirmed_detected(df).itertuples():
        name = r.kepoi_name
        if r.pm_cls in ("wrong", "double", "half"):
            lines.append(f"- `{name}`: periyot {r.pm_cls} (bulunan {r.period_days:.5g} g, "
                         f"katalog {r.koi_period:.5g} g)")
        if r.status == "SAHTE POZİTİF":
            lines.append(f"- `{name}`: CONFIRMED hedef, durum SAHTE POZİTİF")
    for r in df[df["_err"]].itertuples():
        lines.append(f"- `{r.kepoi_name}`: hata satırı ({r.error})")
    return lines


def _fmt_rel(m, key):
    s = m["rel_err"][key]
    if s["n"] == 0 or s["median"] is None:
        return DASH
    return f"{s['median']:+.3f} [{s['p16']:+.3f}, {s['p84']:+.3f}] (n={s['n']})"


def _render(m: dict, df: pd.DataFrame, title: str) -> str:
    rows = [
        ("Hedef sayısı", str(m["n"])),
        ("Hata veren hedef", str(m["n_error"])),
        ("Tespit oranı (CONFIRMED)", _pct(m["detection_rate_confirmed"])),
        ("Periyot eşleşme oranı", _pct(m["period_match_rate"])),
        ("Alias (2x / 0.5x) oranı", _pct(m["alias_rate"])),
        ("Göreli yarıçap hatası, medyan [p16, p84]", _fmt_rel(m, "rp_earth")),
        ("Göreli derinlik hatası, medyan [p16, p84]", _fmt_rel(m, "depth")),
        ("Göreli süre hatası, medyan [p16, p84]", _fmt_rel(m, "duration")),
        ("Sahte pozitif yakalama oranı", _pct(m["fp_caught_rate"])),
        ("Gezegene yanlış SAHTE POZİTİF oranı", _pct(m["planet_false_fp_rate"])),
        ("Gezegene SAHTE POZİTİF ŞÜPHESİ oranı", _pct(m["planet_suspect_rate"])),
        ("Sahte pozitiflerde SİNYAL YOK oranı", _pct(m["fp_no_signal_rate"])),
        ("ML AUC (fiziksel)", _num(m["ml_auc_physical"])),
        ("ML AUC (eski)", _num(m["ml_auc_legacy"])),
        ("Medyan çalışma süresi (sn)", _num(m["median_runtime_s"], "{:.1f}")),
    ]
    table = "| Metrik | Değer |\n|---|---|\n" + "\n".join(f"| {a} | {b} |" for a, b in rows)
    by_type = m.get("fp_caught_by_type") or {}
    type_line = ", ".join(f"{k}: {_pct(v)}" for k, v in by_type.items())
    errs = _error_lines(df)
    err_block = "\n".join(errs) if errs else "Listelenecek hata yok."
    rule = "karşılandı" if stop_rule_met(m) else "karşılanmadı"
    return f"""# {title}

## Ne ölçüldü

Kör değerlendirme: sistem, her hedefi katalogla eşleştirmeden yalnızca ışık eğrisinden
analiz eder; yıldız parametreleri TIC'ten gelir ve benchmark yıldızları ML eğitiminden
dışlanmıştır. Sonuçlar KOI kataloğundaki sınıflarla (CONFIRMED / FALSE POSITIVE)
karşılaştırılır. Sistem hiçbir gezegeni kesinleştirmez; çıktısı aday/şüphe düzeyindedir.

## Başlıca metrikler

{table}

Sahte pozitif yakalama (tür bazında): {type_line or DASH}

Durma kuralı (periyot eşleşmesi >= %90, FP yakalama >= %70, gezegene yanlış FP <= %10): {rule}.

## Grafikler

![Periyot doğruluğu](period_accuracy.png)

![Yarıçap hatası](radius_error.png)

![Karışıklık matrisi](confusion.png)

![ROC](roc.png)

## Hatalar

{err_block}

## Sınırlamalar

- Referans, KOI kataloğudur; katalog etiketleri de kusurlu olabilir.
- Hedef kümesi küçüktür; oranların güven aralıkları geniştir.
- Yarıçap hatası yalnızca periyodu doğru bulunan hedefler üzerinden hesaplanır.
- Hata veren hedefler tespit edilmemiş sayılır ve yukarıda ayrıca listelenir.
- Bu bir araştırma aracının ölçümüdür; sonuçlar gezegen kesinleştirmesi değildir.
"""


def write_report(metrics: dict, results: pd.DataFrame, targets: pd.DataFrame,
                 out_dir: Path, title: str) -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    df = _merge(results, targets)
    _plot_period(df, out_dir / "period_accuracy.png")
    _plot_radius(df, out_dir / "radius_error.png")
    _plot_confusion(df, out_dir / "confusion.png")
    _plot_roc(df, out_dir / "roc.png")
    path = out_dir / "rapor.md"
    path.write_text(_render(metrics, df, title), encoding="utf-8")
    return path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="AstrAI benchmark portföy raporu")
    ap.add_argument("--results", required=True)
    ap.add_argument("--out", default="benchmark/rapor")
    ap.add_argument("--targets", default="benchmark/targets.csv")
    ap.add_argument("--title", default="AstrAI Benchmark Raporu")
    a = ap.parse_args(argv)
    res, tg = _load_results(a.results), pd.read_csv(a.targets)
    p = write_report(score(res, tg), res, tg, Path(a.out), a.title)
    print(f"yazildi: {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
