"""Tek olay komut satırı: iç şema dosyasından bir olayı okur, fit + öznitelik + model + statü.

Kullanım:
    python -m astrai.microlens.cli --parquet DOSYA.parquet --event OLAY_ID [--model YOL] [--json]

`--model` verilmezse depo kökündeki models/microlens_xgb.joblib okunur (çalışma dizininden
bağımsız). Bu model `python -m astrai.microlens.bench.evaluate --rows ... --split dev
--model-out models/microlens_xgb.joblib` ile üretilir.

İç şema dosyası (Parquet): gözlem başına bir satır, kolonlar
    event_id (str)   olay kimliği
    t        (float) zaman, gün (HJD - 2450000)
    mag      (float) parlaklık, kadir
    mag_err  (float) kadir hatası
    band     (str)   bant adı
RGES-PIT önbellek dosyaları (data/microlens/cache/*.parquet) aynı kolonları taşır; footer'daki
`astrai.*` meta verisi yok sayıldığı için doğrudan kabul edilir. Sürüm 1 / 2 modeli fark etmez:
öznitelik listesi modelin kendi kayıtlı listesinden alınır.

Hesap bench/runner.py `_cut` ile aynıdır (tam eğri için): fit_pspl_pair + extract. Çıktı bir
ön eleme sonucudur; gezegen ya da olay onayı değildir. Çıkış kodları: 0 tamam, 1 dosya yok ya da
okunamadı, 3 olay yok, 4 model yok ya da okunamadı, 5 veri yetersiz. (2: argparse hatası.)
"""
from __future__ import annotations

import argparse
import contextlib
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from astrai.microlens import classify
from astrai.microlens.console import utf8_console
from astrai.microlens.features import extract, is_event
from astrai.microlens.fit import fit_pspl_pair
from astrai.microlens.schema import MLClass, MLLightCurve
from astrai.microlens.vetting import decide_microlens

# Depo köküne göre çözülür (çalışma dizininden bağımsız): <depo>/models/microlens_xgb.joblib.
DEFAULT_MODEL = classify.DEFAULT_MODEL_PATH
COLUMNS = ["event_id", "t", "mag", "mag_err", "band"]
MIN_POINTS = 20  # bench/runner.MIN_CUT_POINTS ile aynı

EXIT_FILE, EXIT_EVENT, EXIT_MODEL, EXIT_DATA = 1, 3, 4, 5


class CLIError(Exception):
    def __init__(self, msg: str, code: int):
        super().__init__(msg)
        self.code = code


def load_curve(path: Path, event_id: str) -> MLLightCurve:
    path = Path(path)
    if not path.is_file():
        raise CLIError(f"Dosya bulunamadı: {path}", EXIT_FILE)
    try:
        df = pd.read_parquet(path, columns=COLUMNS, filters=[("event_id", "==", event_id)])
    except Exception as e:  # noqa: BLE001 - kolon eksik, bozuk dosya vb.
        raise CLIError(f"Parquet okunamadı ({type(e).__name__}): {e}. Beklenen kolonlar: "
                       f"{', '.join(COLUMNS)}.", EXIT_FILE) from e
    if df.empty:
        raise CLIError(f"Olay bulunamadı: {event_id!r} ({path.name} içinde bu kimlikle satır yok).",
                       EXIT_EVENT)
    return MLLightCurve(event_id, df["t"].to_numpy(float), df["mag"].to_numpy(float),
                        df["mag_err"].to_numpy(float), df["band"].astype(str).to_numpy())


def _num(x) -> float | None:
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def analyze(lc: MLLightCurve, model: classify.MLModel) -> dict:
    if len(lc.t) < MIN_POINTS:
        raise CLIError(f"Veri yetersiz: {len(lc.t)} geçerli nokta < {MIN_POINTS}.", EXIT_DATA)
    fit, robust = fit_pspl_pair(lc, when=is_event)
    feats = extract(lc, fit, robust=robust)
    missing = [n for n in model.feature_names if n not in feats]
    if missing:
        raise CLIError(f"Modelin istediği öznitelikler üretilemiyor: {missing}", EXIT_MODEL)
    X = pd.DataFrame([{n: feats[n] for n in model.feature_names}])
    p = classify.predict_proba(model, X).iloc[0]
    probs = {c: float(p[c.value]) for c in MLClass}
    res = decide_microlens(fit, feats, probs)
    fit_summary = {"t0": _num(fit.t0), "u0": _num(fit.u0), "tE": _num(fit.tE), "fs": _num(fit.fs),
                   "fb": _num(fit.fb), "chi2": _num(fit.chi2), "chi2_flat": _num(fit.chi2_flat),
                   "delta_chi2": _num(fit.delta_chi2), "dof": int(fit.dof),
                   "converged": bool(fit.converged), "at_bound": bool(fit.at_bound)}
    return {"event_id": lc.event_id, "n_points": int(len(lc.t)), "fit": fit_summary,
            "probs": res["probs"], "status": res["status_code"], "status_code": res["status_code"],
            "status_tr": res["status_tr"], "reasons": res["reasons"], "checks": res["checks"],
            "notice": "Ön eleme sonucudur; olay ya da gezegen onayı değildir."}


def _fmt(v, nd=3) -> str:
    v = _num(v)
    return "-" if v is None else f"{v:.{nd}g}"


def render_text(r: dict) -> str:
    f = r["fit"]
    out = [f"Olay: {r['event_id']}  ({r['n_points']} nokta)", "", "Fit özeti (tek mercek, PSPL)",
           f"  t0={_fmt(f['t0'], 8)} gün  u0={_fmt(f['u0'])}  tE={_fmt(f['tE'])} gün  "
           f"fs={_fmt(f['fs'])}  fb={_fmt(f['fb'])}",
           f"  χ²={_fmt(f['chi2'], 6)}  χ²_düz={_fmt(f['chi2_flat'], 6)}  Δχ²={_fmt(f['delta_chi2'], 6)}  "
           f"dof={f['dof']}",
           f"  yakınsadı={'evet' if f['converged'] else 'hayır'}  "
           f"sınırda={'evet' if f['at_bound'] else 'hayır'}", "", "Sınıf olasılıkları (kalibre)"]
    for k, v in sorted(r["probs"].items(), key=lambda kv: -kv[1]):
        out.append(f"  {k:<22} {v:6.3f}")
    out += ["", f"Statü: {r['status_tr']}", "Gerekçeler"]
    out += [f"  - {x}" for x in r["reasons"]]
    out += ["", "Kontrol tablosu", f"  {'kontrol':<14}{'sonuç':<8}{'etki':<9}{'değer':>10}"
            f"{'eşik':>8}  birim"]
    for c in r["checks"]:
        out.append(f"  {c['code']:<14}{c['result']:<8}{c['effect']:<9}{_fmt(c['value']):>10}"
                   f"{_fmt(c['threshold']):>8}  {c['unit'] or ''}")
    out += ["", r["notice"]]
    return "\n".join(out)


def _clean(o):
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, (float, np.floating)):
        return _num(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="python -m astrai.microlens.cli",
        description="Tek mikromercek olayı için ön eleme: PSPL fiti, öznitelikler, sınıf olasılıkları, "
                    "statü ve gerekçe. Sonuç ön elemedir; olay ya da gezegen onayı değildir.",
        epilog="İç şema dosyası (Parquet): gözlem başına bir satır; kolonlar event_id (str), "
               "t (gün, HJD-2450000), mag (kadir), mag_err (kadir), band (str). RGES-PIT önbellek "
               "dosyaları aynı kolonlara sahiptir ve doğrudan kabul edilir.")
    ap.add_argument("--parquet", type=Path, required=True, help="iç şema Parquet dosyası")
    ap.add_argument("--event", required=True, help="olay kimliği (event_id kolonu)")
    ap.add_argument("--model", type=Path, default=Path(DEFAULT_MODEL),
                    help="eğitilmiş model (varsayılan: depo kökünde models/microlens_xgb.joblib; "
                         "evaluate --model-out ile üretilir)")
    ap.add_argument("--json", action="store_true", help="yalnızca JSON yaz (enum'lar metin)")
    return ap


def main(argv=None) -> int:
    utf8_console()
    a = build_parser().parse_args(argv)
    try:
        lc = load_curve(a.parquet, a.event)
        if not a.model.is_file():
            raise CLIError(f"Model dosyası bulunamadı: {a.model}. Önce modeli eğitin "
                           "(python -m astrai.microlens.bench.evaluate --rows ... --split dev "
                           "--model-out models/microlens_xgb.joblib) ya da --model ile yol verin.",
                           EXIT_MODEL)
        try:
            model = classify.load(a.model)
        except Exception as e:  # noqa: BLE001
            raise CLIError(f"Model okunamadı ({type(e).__name__}): {e}", EXIT_MODEL) from e
        with contextlib.redirect_stdout(sys.stderr):  # kütüphane çıktıları JSON'u bozmasın
            result = analyze(lc, model)
    except CLIError as e:
        print(f"Hata: {e}", file=sys.stderr)
        return e.code
    if a.json:
        print(json.dumps(_clean(result), ensure_ascii=False, indent=2, allow_nan=False))
    else:
        print(render_text(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
