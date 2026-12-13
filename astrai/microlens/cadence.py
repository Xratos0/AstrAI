"""Kadans, boşluk ve kısmi eğri araçları. Zaman gün cinsindendir."""
from __future__ import annotations

import numpy as np

from astrai.microlens.schema import MLLightCurve

OBSERVED_GAP_DAYS = 1.0 / 24.0  # 1 saati aşan boşluk "gözlenmemiş"


def truncate(lc: MLLightCurve, t_now: float) -> MLLightCurve:
    """t <= t_now noktalarıyla yeni bir eğri döndürür (girdiyi değiştirmez)."""
    m = lc.t <= t_now
    return MLLightCurve(
        event_id=lc.event_id,
        t=lc.t[m].copy(),
        mag=lc.mag[m].copy(),
        mag_err=lc.mag_err[m].copy(),
        band=lc.band[m].copy(),
        meta=dict(lc.meta),
    )


def season_windows(t: np.ndarray, gap_days: float = 5.0) -> list[tuple[float, float]]:
    """gap_days'ten büyük boşluklarla ayrılmış (başlangıç, bitiş) aralıkları."""
    t = np.sort(np.asarray(t, dtype=float))
    t = t[np.isfinite(t)]
    if t.size == 0:
        return []
    cuts = np.flatnonzero(np.diff(t) > gap_days)
    starts = np.concatenate([[0], cuts + 1])
    ends = np.concatenate([cuts, [t.size - 1]])
    return [(float(t[s]), float(t[e])) for s, e in zip(starts, ends)]


def peak_coverage(lc: MLLightCurve, t0: float, tE: float) -> float:
    """[t0-tE, t0+tE] aralığının gözlenen kesri. 1 saati aşan boşluk gözlenmemiş."""
    if not (np.isfinite(t0) and np.isfinite(tE)) or tE <= 0 or len(lc.t) == 0:
        return 0.0
    lo, hi = t0 - tE, t0 + tE
    t = np.sort(lc.t)
    if len(t) < 2:
        return 0.0
    a, b = t[:-1], t[1:]
    ok = (b - a) <= OBSERVED_GAP_DAYS
    seg = np.clip(b[ok], lo, hi) - np.clip(a[ok], lo, hi)
    cov = float(seg.sum()) / (hi - lo)
    return min(max(cov, 0.0), 1.0)


def near_season_edge(
    t0: float, windows: list[tuple[float, float]], margin_days: float = 0.5
) -> bool:
    """t0 bir pencerenin başına/sonuna margin_days içindeyse ya da tüm pencerelerin dışındaysa True."""
    inside = False
    for s, e in windows:
        if s <= t0 <= e:
            inside = True
            if t0 - s <= margin_days or e - t0 <= margin_days:
                return True
        elif abs(t0 - s) <= margin_days or abs(t0 - e) <= margin_days:
            return True
    return not inside
