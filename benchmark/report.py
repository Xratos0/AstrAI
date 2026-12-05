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

from benchmark.metrics import _load_results, bootstrap_ci, period_match, score, stop_rule_met  # noqa: E402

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


def _missing(x):
    return x is None or (isinstance(x, float) and np.isnan(x))


def _pct(x):
    return DASH if _missing(x) else f"%{100 * x:.1f}"


def _num(x, fmt="{:.3f}"):
    return DASH if _missing(x) else fmt.format(x)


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
        vals = pd.concat([d["koi_period"], d["period_days"]]).astype(float)
        vals = vals[vals.notna() & (vals > 0)]
        lo = float(vals.min()) * 0.8 if len(vals) else 0.5
        hi = float(vals.max()) * 1.25 if len(vals) else 2.0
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
    ax.set_title(f"ML sınıflandırıcı ROC\n(yalnız tespit edilen hedefler, n={len(d0)})", fontsize=10)
    _save(fig, path)


def _bullets(title, items):
    return "### " + title + chr(10) * 2 + chr(10).join(items) if items else ""


def _other_koi_period(found, raw):
    """Bulunan periyot yıldızın başka bir KOI periyoduyla eşleşiyorsa o periyodu döner."""
    if not isinstance(raw, str) or not raw.strip():
        return None
    for s in raw.split(";"):
        s = s.strip()
        if s and period_match(found, float(s)) == "match":
            return float(s)
    return None


def _error_lines(df) -> list[str]:
    """Hatalar bölümü: alt başlıklı, adlarıyla listeler; boş alt başlık atlanır."""
    conf = df["truth_class"] == "CONFIRMED"
    fp = df["truth_class"] == "FALSE POSITIVE"
    noerr = ~df["_err"]
    wrong, planet_fp, none_pm = [], [], []
    for r in _confirmed_detected(df).itertuples():
        if r.pm_cls in ("wrong", "double", "half"):
            line = (f"- `{r.kepoi_name}`: periyot {r.pm_cls} (bulunan {r.period_days:.5g} g, "
                    f"katalog {r.koi_period:.5g} g)")
            other = _other_koi_period(r.period_days, getattr(r, "other_koi_periods", None))
            if other is not None:
                line += f"; aynı yıldızın başka KOI'sine kilitlendi (P={other:.5g} g)"
            wrong.append(line)
        elif r.pm_cls == "none":
            none_pm.append(f"- `{r.kepoi_name}`: tespit var ama periyot bulunamadı")
    for r in df[conf & noerr & (df["status"] == "SAHTE POZİTİF")].itertuples():
        planet_fp.append(f"- `{r.kepoi_name}`: CONFIRMED hedef, durum SAHTE POZİTİF")
    suspect = [f"- `{r.kepoi_name}`: CONFIRMED hedef, durum SAHTE POZİTİF ŞÜPHESİ"
               for r in df[conf & noerr & (df["status"] == "SAHTE POZİTİF ŞÜPHESİ")].itertuples()]
    undet = [f"- `{r.kepoi_name}`: tespit edilmedi (durum {r.status})"
             for r in df[conf & noerr & ~df["detected"]].itertuples()]
    missed = [f"- `{r.kepoi_name}`: sahte pozitif kaçırıldı (durum {r.status})"
              for r in df[fp & noerr & df["status"].isin(["ADAY", "KUVVETLİ ADAY"])].itertuples()]
    errs = [f"- `{r.kepoi_name}`: hata satırı ({r.error})" for r in df[df["_err"]].itertuples()]
    blocks = [
        _bullets("Yanlış periyot (CONFIRMED)", wrong),
        _bullets("Gezegene SAHTE POZİTİF denmiş", planet_fp),
        _bullets("Gezegene SAHTE POZİTİF ŞÜPHESİ denmiş", suspect),
        _bullets("Tespit edilmeyen CONFIRMED", undet),
        _bullets("Tespit var, periyot yok (CONFIRMED)", none_pm),
        _bullets("Kaçırılan sahte pozitifler (aday sayılmış)", missed),
        _bullets("Hata veren hedefler", errs),
    ]
    return [b for b in blocks if b]


def _fmt_rel(m, key):
    s = m["rel_err"][key]
    if s["n"] == 0 or s["median"] is None:
        return DASH
    return f"{s['median']:+.3f} [{s['p16']:+.3f}, {s['p84']:+.3f}] (n={s['n']})"


def _pct_ci(m, ci, key):
    """Oran + %95 bootstrap güven aralığı (verildiyse)."""
    base = _pct(m[key])
    iv = (ci or {}).get(key)
    if base == DASH or not iv:
        return base
    return f"{base} [{_pct(iv[0])}, {_pct(iv[1])}]"


COMPARE_ROWS = (
    ("Tespit oranı (CONFIRMED)", "detection_rate_confirmed"),
    ("Periyot eşleşme oranı", "period_match_rate"),
    ("Sahte pozitif yakalama oranı", "fp_caught_rate"),
    ("Gezegene yanlış SAHTE POZİTİF oranı", "planet_false_fp_rate"),
    ("Gezegene SAHTE POZİTİF ŞÜPHESİ oranı", "planet_suspect_rate"),
)


def _compare_block(m: dict, compare, targets: pd.DataFrame, main_label: str) -> str:
    """Diğer sonuç dosyaları (aynı hedef tablosuyla puanlanmış) + ana sonuç son sütun."""
    if not compare:
        return ""
    cols = [(label, score(res, targets)) for label, res in compare] + [(main_label, m)]
    head = "| Metrik | " + " | ".join(label for label, _ in cols) + " |"
    sep = "|---|" + "---|" * len(cols)
    body = [f"| {name} | " + " | ".join(_pct(mm[key]) for _, mm in cols) + " |" for name, key in COMPARE_ROWS]
    return "\n## Karşılaştırma\n\n" + "\n".join([head, sep, *body]) + "\n"


def _render(m: dict, df: pd.DataFrame, title: str, ci: dict | None = None, provenance: str | None = None,
            compare_block: str = "") -> str:
    det_note = f"yalnız tespit edilen hedefler, n={int(df['detected'].sum())}"
    rows = [
        ("Hedef sayısı", str(m["n"])),
        ("Hata veren hedef", str(m["n_error"])),
        ("Tespit oranı (CONFIRMED)", _pct_ci(m, ci, "detection_rate_confirmed")),
        ("Periyot eşleşme oranı", _pct_ci(m, ci, "period_match_rate")),
        ("Alias (2x / 0.5x) oranı", _pct(m["alias_rate"])),
        ("Göreli yarıçap hatası, medyan [p16, p84]", _fmt_rel(m, "rp_earth")),
        ("Göreli derinlik hatası, medyan [p16, p84]", _fmt_rel(m, "depth")),
        ("Göreli süre hatası, medyan [p16, p84]", _fmt_rel(m, "duration")),
        ("Sahte pozitif yakalama oranı", _pct_ci(m, ci, "fp_caught_rate")),
        ("Gezegene yanlış SAHTE POZİTİF oranı", _pct_ci(m, ci, "planet_false_fp_rate")),
        ("Gezegene SAHTE POZİTİF ŞÜPHESİ oranı", _pct_ci(m, ci, "planet_suspect_rate")),
        ("Sahte pozitiflerde SİNYAL YOK oranı", _pct_ci(m, ci, "fp_no_signal_rate")),
        (f"ML AUC (fiziksel; {det_note})", _num(m["ml_auc_physical"])),
        (f"ML AUC (eski; {det_note})", _num(m["ml_auc_legacy"])),
        ("Medyan çalışma süresi (sn)", _num(m["median_runtime_s"], "{:.1f}")),
    ]
    table = "| Metrik | Değer |\n|---|---|\n" + "\n".join(f"| {a} | {b} |" for a, b in rows)
    by_type = m.get("fp_caught_by_type") or {}
    type_line = ", ".join(f"{k}: {_pct(v)}" for k, v in by_type.items())
    errs = _error_lines(df)
    err_block = (chr(10) * 2).join(errs) if errs else "Listelenecek hata yok."
    inputs = (m.get("period_match_rate"), m.get("fp_caught_rate"), m.get("planet_false_fp_rate"))
    if any(_missing(v) for v in inputs):
        rule = "belirsiz (ölçüm eksik)"
    else:
        rule = "karşılandı" if stop_rule_met(m) else "karşılanmadı"
    n_fb = int(df["star_is_fallback"].fillna(False).astype(bool).sum()) if "star_is_fallback" in df else 0
    fb_line = ("Yıldız parametreleri Güneş değerlerine düşen (TIC bulunamadı) hedef sayısı: "
               f"{n_fb} / {m['n']}.")
    ci_note = ("\nKöşeli parantezler %95 güven aralığıdır (hedefler yerine koyularak 2000 kez yeniden "
               "örneklenmiş bootstrap).\n" if ci else "")
    prov = f"\n{provenance}\n" if provenance else ""
    return f"""# {title}
{prov}
## Ne ölçüldü

Kör değerlendirme: sistem, her hedefi katalogla eşleştirmeden yalnızca ışık eğrisinden
analiz eder; yıldız parametreleri TIC'ten gelir ve benchmark yıldızları ML eğitiminden
dışlanmıştır. Sonuçlar KOI kataloğundaki sınıflarla (CONFIRMED / FALSE POSITIVE)
karşılaştırılır. Sistem hiçbir gezegeni kesinleştirmez; çıktısı aday/şüphe düzeyindedir.
{fb_line}

## Başlıca metrikler

{table}
{ci_note}
Sahte pozitif yakalama (tür bazında): {type_line or DASH}

Durma kuralı (periyot eşleşmesi >= %90, FP yakalama >= %70, gezegene yanlış FP <= %10): {rule}.
{compare_block}
## Grafikler

![Periyot doğruluğu](period_accuracy.png)

![Yarıçap hatası](radius_error.png)

![Karışıklık matrisi](confusion.png)

![ROC ({det_note})](roc.png)

## Hatalar

{err_block}

## Sınırlamalar

- Referans, KOI kataloğudur; katalog etiketleri de kusurlu olabilir.
- Hedef kümesi küçüktür; oranların güven aralıkları geniştir.
- Yarıçap hatası yalnızca periyodu doğru bulunan hedefler üzerinden hesaplanır.
- Hata veren hedefler tespit edilmemiş sayılır ve yukarıda ayrıca listelenir.
- Hedef, yıldız başına CANDIDATE KOI'ler elendikten sonra seçildi; bu yüzden hedef her zaman yıldızın en güçlü
  sinyali değildir (yanlış periyot kimi zaman aynı yıldızın başka KOI'sidir; yukarıda belirtilir).
- ML AUC ve ROC yalnız tespit edilen hedefler üzerindendir (tespit edilemeyenlerin ML puanı yoktur).
- Bu bir araştırma aracının ölçümüdür; sonuçlar gezegen kesinleştirmesi değildir.
"""


def write_report(metrics: dict, results: pd.DataFrame, targets: pd.DataFrame,
                 out_dir: Path, title: str, ci: dict | None = None, provenance: str | None = None,
                 compare: list | None = None, main_label: str = "Bu rapor") -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    df = _merge(results, targets)
    _plot_period(df, out_dir / "period_accuracy.png")
    _plot_radius(df, out_dir / "radius_error.png")
    _plot_confusion(df, out_dir / "confusion.png")
    _plot_roc(df, out_dir / "roc.png")
    path = out_dir / "rapor.md"
    path.write_text(_render(metrics, df, title, ci, provenance, _compare_block(metrics, compare, targets, main_label)),
                    encoding="utf-8")
    return path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="AstrAI benchmark portföy raporu")
    ap.add_argument("--results", required=True)
    ap.add_argument("--out", default="benchmark/rapor")
    ap.add_argument("--targets", default="benchmark/targets.csv")
    ap.add_argument("--title", default="AstrAI Benchmark Raporu")
    ap.add_argument("--provenance", default=None, help="başlığın altına yazılan kaynak/koşu notu")
    ap.add_argument("--compare", action="append", default=[], metavar="ETİKET=YOL",
                    help="karşılaştırma tablosu için başka bir JSONL (tekrarlanabilir)")
    a = ap.parse_args(argv)
    res, tg = _load_results(a.results), pd.read_csv(a.targets)
    compare = []
    for spec in a.compare:
        label, sep, path = spec.partition("=")
        if not sep or not label or not path:
            ap.error(f"--compare ETİKET=YOL biçiminde olmalı: {spec!r}")
        compare.append((label, _load_results(path)))
    p = write_report(score(res, tg), res, tg, Path(a.out), a.title, ci=bootstrap_ci(res, tg),
                     provenance=a.provenance, compare=compare)
    print(f"yazildi: {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
