"""Bir analiz koşusunu arayüzün çizdiği tek, dilden bağımsız JSON belgesine (paket) çevirir.

Saf fonksiyonlar: dosya yolu, `decide()` gerekçe metni ya da `*_status` metni taşımaz.
"""
import json
import math
import re

import numpy as np

from vetting import vetting_checks

PACKAGE_SCHEMA = 1
_MAX_TRANSIT_POINTS = 20000


# ---------------------------------------------------------------- sayı temizliği
def _num(x):
    """numpy skaler -> Python float; sonlu değilse ya da sayı değilse None."""
    if x is None or isinstance(x, (bool, np.bool_)):
        return None
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _int(x):
    v = _num(x)
    return None if v is None else int(v)


def _pair(x):
    """[eksi, artı] hata çifti; eksik ya da tamamen boşsa None."""
    if x is None:
        return None
    try:
        a, b = x
    except (TypeError, ValueError):
        return None
    out = [_num(a), _num(b)]
    return None if out == [None, None] else out


def _scaled(x, k):
    v = _num(x)
    return None if v is None else v * k


def _val_err(value, err):
    return {"value": _num(value), "err": _pair(err)}


def _clean(o):
    """Rastgele iç içe yapıyı JSON'a güvenli hale getirir (numpy -> Python, nan/inf -> None)."""
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple, np.ndarray)):
        return [_clean(v) for v in o]
    if isinstance(o, (bool, np.bool_)):
        return bool(o)
    if isinstance(o, (str, type(None))):
        return o
    if isinstance(o, (int, np.integer)):
        return int(o)
    return _num(o)


# ---------------------------------------------------------------- ışık eğrisi
def _phase_days(t, period, t0):
    """Her noktanın en yakın t0 + n·P merkezine gün cinsinden uzaklığı."""
    return np.abs((t - t0 + period / 2.0) % period - period / 2.0)


def downsample_series(t, f, period, t0, duration, max_points=4000):
    """-> (t_bin, f_bin, t_transit, f_transit).

    Geçiş dışı noktalar eşit zaman kutularında (kutu t = ortalama zaman, f = medyan) indirgenir,
    en çok `max_points` nokta. Geçiş çevresi (|faz| < 1.5 × süre) tam çözünürlükte ayrı döner
    (en fazla 20 000 nokta; aşarsa eşit adımla seyreltilir). `period` None ise geçiş dizileri boştur.
    """
    t = np.asarray(t, dtype=float)
    f = np.asarray(f, dtype=float)
    ok = np.isfinite(t) & np.isfinite(f)
    t, f = t[ok], f[ok]
    order = np.argsort(t, kind="stable")
    t, f = t[order], f[order]

    p, t0v, dur = _num(period), _num(t0), _num(duration)
    if p is not None and p > 0 and t0v is not None and dur is not None and dur > 0:
        in_tr = _phase_days(t, p, t0v) < 1.5 * dur
    else:
        in_tr = np.zeros(t.shape, dtype=bool)

    t_tr, f_tr = t[in_tr], f[in_tr]
    if len(t_tr) > _MAX_TRANSIT_POINTS:
        idx = np.unique(np.linspace(0, len(t_tr) - 1, _MAX_TRANSIT_POINTS).astype(int))
        t_tr, f_tr = t_tr[idx], f_tr[idx]

    t_o, f_o = t[~in_tr], f[~in_tr]
    if len(t_o) <= max_points:
        t_bin, f_bin = t_o, f_o
    else:
        edges = np.linspace(t_o[0], t_o[-1], max_points + 1)
        # son kenar dahil olacak şekilde kutu indeksi
        b = np.minimum(np.searchsorted(edges, t_o, side="right") - 1, max_points - 1)
        counts = np.bincount(b, minlength=max_points)
        sums = np.bincount(b, weights=t_o, minlength=max_points)
        keep = np.flatnonzero(counts)
        t_bin = sums[keep] / counts[keep]
        # t_o sıralı olduğundan her kutu bitişik bir dilimdir
        starts = np.concatenate(([0], np.cumsum(counts)))
        f_bin = np.array([np.median(f_o[starts[i]:starts[i + 1]]) for i in keep])
    return t_bin.tolist(), f_bin.tolist(), t_tr.tolist(), f_tr.tolist()


_FOLDED_FULL_MAX = 8000
_FOLDED_BINS = 3000


def _bin_folded(t, f):
    """Katlanmış seri <= 8000 noktaysa tam çözünürlük; değilse 3000 eşit faz kutusunda (ort. t, medyan f)."""
    t = np.asarray(t, dtype=float)
    f = np.asarray(f, dtype=float)
    ok = np.isfinite(t) & np.isfinite(f)
    t, f = t[ok], f[ok]
    order = np.argsort(t, kind="stable")
    t, f = t[order], f[order]
    if len(t) <= _FOLDED_FULL_MAX:
        return t.tolist(), f.tolist(), False
    edges = np.linspace(t[0], t[-1], _FOLDED_BINS + 1)
    b = np.minimum(np.searchsorted(edges, t, side="right") - 1, _FOLDED_BINS - 1)
    counts = np.bincount(b, minlength=_FOLDED_BINS)
    sums = np.bincount(b, weights=t, minlength=_FOLDED_BINS)
    starts = np.concatenate(([0], np.cumsum(counts)))
    keep = np.flatnonzero(counts)
    t_b = sums[keep] / counts[keep]
    f_b = [float(np.median(f[starts[i]:starts[i + 1]])) for i in keep]
    return t_b.tolist(), f_b, True


def _transit_times(lc_t, period, t0):
    p, t0v = _num(period), _num(t0)
    t = np.asarray(lc_t, dtype=float) if lc_t is not None else np.array([])
    t = t[np.isfinite(t)]
    if p is None or p <= 0 or t0v is None or len(t) == 0:
        return []
    lo, hi = float(t.min()), float(t.max())
    n0 = math.ceil((lo - t0v) / p - 1e-12)
    n1 = math.floor((hi - t0v) / p + 1e-12)
    return [t0v + n * p for n in range(n0, n1 + 1)]


# ---------------------------------------------------------------- yıldız / paket
def _star(stellar):
    src = str(stellar.get("source") or "")
    m = re.search(r"\(([^)]*)\)", src)
    if src.startswith("NASA"):
        kind = "nasa"
    elif src.startswith("TESS Input"):
        kind = "tic"
    else:
        kind = "solar_fallback"
    label = m.group(1).strip() if (m and kind != "solar_fallback") else None
    return {"source_kind": kind, "source_label": label or None,
            "teff_k": _num(stellar.get("teff_k")), "radius_rsun": _num(stellar.get("radius_srad")),
            "mass_msun": _num(stellar.get("mass_smass")), "logg": _num(stellar.get("logg")),
            "is_fallback": bool(stellar.get("is_fallback"))}


def _period_correction(info):
    """analyze_segments'in yapısal `period_correction_info` kaydı (yoksa None)."""
    if not info:
        return None
    return {"from_days": _num(info.get("from_days")), "to_days": _num(info.get("to_days")),
            "action": info.get("action")}


def _additional(signals):
    out = []
    for s in signals or []:
        out.append({"period_days": _num(s.get("period_days")), "depth_ppm": _num(s.get("depth_ppm")),
                    "duration_hours": _num(s.get("duration_hours")), "snr": _num(s.get("snr")),
                    "n_transits": _int(s.get("n_transits"))})
    return out


def build_package(transit, stellar, ml, llm, meta, files=None, mode="recorded"):
    """Tek analiz koşusundan dilden bağımsız paket sözlüğü üretir."""
    stellar = stellar or {}
    detected = bool(transit.get("detected"))
    period = _num(transit.get("period_days")) if detected else None
    t0 = _num(transit.get("t0")) if detected else None
    dur_h = _num(transit.get("transit_duration_hours")) if detected else None
    dur_d = _num(transit.get("transit_duration_days")) if detected else None
    if dur_d is None and dur_h is not None:
        dur_d = dur_h / 24.0

    verdict = vetting_checks(transit, ml, known_planets=stellar.get("known_planets"))

    lc_t = transit.get("lc_t")
    lc_f = transit.get("lc_f")
    if lc_t is not None and lc_f is not None:
        t_bin, f_bin, t_tr, f_tr = downsample_series(lc_t, lc_f, period, t0, dur_d)
    else:
        t_bin, f_bin, t_tr, f_tr = [], [], [], []

    folded = None
    if detected and transit.get("folded_t") is not None and transit.get("folded_f") is not None:
        ft, ff, binned = _bin_folded(transit.get("folded_t"), transit.get("folded_f"))
        folded = {"t": ft, "f": ff, "model_t": _clean(transit.get("model_t")),
                  "model_f": _clean(transit.get("model_f")), "binned": binned}

    ml_block = None
    if ml:
        ml_block = {"planet_prob": _num(ml.get("planet_prob")),
                    "features": [{"feature": fi.get("feature"), "value": _num(fi.get("value")),
                                  "shap": _num(fi.get("shap"))} for fi in ml.get("feature_impacts") or []]}

    depth_pct = transit.get("transit_depth_percent") if detected else None
    return {
        "schema": PACKAGE_SCHEMA,
        "meta": {"slug": meta.get("slug"), "target": transit.get("target"),
                 "mission": transit.get("mission"), "generated_at": meta.get("generated_at"),
                 "code_commit": meta.get("code_commit"), "mode": mode},
        "star": _star(stellar),
        "verdict": _clean(verdict),
        "detection": {"detected": detected, "snr": _num(transit.get("snr")),
                      "n_transits": _int(transit.get("n_transits")),
                      "period_correction": _period_correction(transit.get("period_correction_info"))},
        "params": {
            "period_days": period, "t0": t0,
            "depth_ppm": {"value": _scaled(depth_pct, 1e4),
                          "err": _pair([_scaled(transit.get("depth_err_minus"), 1e4),
                                        _scaled(transit.get("depth_err_plus"), 1e4)])},
            "rp_rs": _val_err(transit.get("rp_rs_ratio"), transit.get("rp_rs_err")),
            "rp_earth": _num((ml or {}).get("estimated_radius_earth")),
            "b": _val_err(transit.get("impact_param_b"), transit.get("impact_param_b_err")),
            "inclination_deg": _val_err(transit.get("inclination_deg"), transit.get("inclination_deg_err")),
            "a_rs": _val_err(transit.get("a_rs"), transit.get("a_rs_err")),
            "a_rs_prior": _num(transit.get("a_rs_prior")),
            "duration_hours": _val_err(transit.get("transit_duration_hours"), transit.get("duration_hours_err")),
            "semi_major_axis_au": _num(transit.get("semi_major_axis_au")),
            "teq_k": _num((ml or {}).get("estimated_teq_k")),
        },
        "additional_signals": _additional(transit.get("additional_signals")),
        "centroid": {"method": transit.get("centroid_method"),
                     "shift_arcsec": _num(transit.get("centroid_shift_arcsec")),
                     "offset_arcsec": _num(transit.get("centroid_offset_arcsec")),
                     "z": _num(transit.get("centroid_z"))},
        "ml": ml_block,
        "lightcurve": {"t": t_bin, "f": f_bin, "transit_t": t_tr, "transit_f": f_tr,
                       "transit_times": _transit_times(lc_t, period, t0)},
        "folded": folded,
        "llm": _clean(llm) if llm else None,
        "files": _clean(files) if files else {"pdf": None, "tex": None},
    }


# ---------------------------------------------------------------- serileştirme
_DEC = {("lightcurve", "t"): 5, ("lightcurve", "transit_t"): 5, ("lightcurve", "transit_times"): 5,
        ("folded", "t"): 5, ("folded", "model_t"): 5,
        ("lightcurve", "f"): 6, ("lightcurve", "transit_f"): 6,
        ("folded", "f"): 6, ("folded", "model_f"): 6}


def _round_list(xs, nd):
    return [None if v is None else round(v, nd) for v in xs]


def to_json(package):
    """Katı JSON (nan/inf yok). Zaman dizileri 5, akı dizileri 6 ondalık; girdiyi değiştirmez."""
    out = dict(package)
    for (sec, key), nd in _DEC.items():
        block = out.get(sec)
        if isinstance(block, dict) and isinstance(block.get(key), list):
            if block is package.get(sec):
                block = out[sec] = dict(block)
            block[key] = _round_list(block[key], nd)
    return json.dumps(out, allow_nan=False, ensure_ascii=False)
