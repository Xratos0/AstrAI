"""Test desteği: cevabı bilinen sentetik mikromercek olayları.

Zaman gün, parlaklık mag. Akı = fs·A + (1 − fs); mag = mag_base − 2,5·log10(akı) + gürültü.
Bant sabit "W146" (Roman geniş bant filtresi adı); gürültü tohumla yeniden üretilebilir.
"""
from __future__ import annotations

import numpy as np

from astrai.microlens.schema import MLLightCurve

BAND = "W146"
_ERR_FLOOR = 1e-4  # noise_mag=0 iken mag_err sonlu ve > 0 kalsın


def paczynski(u: np.ndarray) -> np.ndarray:
    u = np.asarray(u, dtype=float)
    return (u**2 + 2.0) / (u * np.sqrt(u**2 + 4.0))


def _grid(season_days: float, cadence_min: float) -> np.ndarray:
    n = int(season_days * 1440.0 / cadence_min)
    return np.arange(n) * (cadence_min / 1440.0)


def _finish(t, amp, mag_base, fs, noise_mag, seed, event_id, meta) -> MLLightCurve:
    flux = fs * np.asarray(amp, dtype=float) + (1.0 - fs)
    mag = mag_base - 2.5 * np.log10(flux)
    rng = np.random.default_rng(seed)
    if noise_mag > 0:
        mag = mag + rng.normal(0.0, noise_mag, len(t))
    err = np.full(len(t), max(noise_mag, _ERR_FLOOR))
    return MLLightCurve(event_id, t, mag, err, np.full(len(t), BAND), meta)


def make_pspl(t0=36.0, u0=0.1, tE=20.0, mag_base=20.0, fs=1.0, season_days=72.0,
              cadence_min=12.1, noise_mag=0.01, seed=0, event_id="syn") -> MLLightCurve:
    t = _grid(season_days, cadence_min)
    u = np.sqrt(u0**2 + ((t - t0) / tE) ** 2)
    meta = dict(kind="pspl", t0=t0, u0=u0, tE=tE, fs=fs)
    return _finish(t, paczynski(u), mag_base, fs, noise_mag, seed, event_id, meta)


def _binary(t0, u0, tE, q, s, alpha, rho, mag_base=20.0, fs=1.0, season_days=72.0,
            cadence_min=12.1, noise_mag=0.01, seed=0, event_id="syn", kind="binary") -> MLLightCurve:
    import MulensModel as mm

    t = _grid(season_days, cadence_min)
    model = mm.Model(dict(t_0=t0, u_0=u0, t_E=tE, q=q, s=s, alpha=alpha, rho=rho))
    # MulensModel 3.x: alpha derece (karşı-saat yönü, kütle merkezi eksenine göre)
    model.set_magnification_methods([float(t[0]) - 1.0, "VBBL", float(t[-1]) + 1.0])
    amp = model.get_magnification(t)
    meta = dict(kind=kind, t0=t0, u0=u0, tE=tE, q=q, s=s, alpha=alpha, rho=rho, fs=fs)
    return _finish(t, amp, mag_base, fs, noise_mag, seed, event_id, meta)


def make_planetary(t0=36.0, u0=0.1, tE=20.0, q=1e-3, s=1.0, alpha=60.0, rho=1e-3, **kw):
    """İkili mercek (VBBL), gezegen kütle oranı.

    alpha MulensModel 3.x'te derece cinsindendir. Varsayılan alpha=60° (brief'teki 1°'den
    ayarlandı): s=1 rezonant/merkezi kostik, kaynak yolu kostiği keser; PSPL'e göre en
    fazla ~1,1 mag sapma, 12,1 dk kadansta ~2 gün süren, açıkça görünür anomali
    (t0±~1 gün). alpha=1° ise yalnızca ~0,013 mag sapma verir (ölçülemez).
    """
    return _binary(t0, u0, tE, q, s, alpha, rho, kind="planetary", **kw)


def make_binary_star(t0=36.0, u0=0.1, tE=20.0, q=0.3, s=1.0, alpha=60.0, rho=1e-3, **kw):
    """İkili yıldız mercek (q=0,3); alpha derece. Varsayılanda PSPL'den ~2,1 mag sapar."""
    return _binary(t0, u0, tE, q, s, alpha, rho, kind="binary_star", **kw)


def make_variable(period=5.0, amp_mag=0.3, mag_base=20.0, season_days=72.0,
                  cadence_min=12.1, noise_mag=0.01, seed=0, event_id="syn") -> MLLightCurve:
    t = _grid(season_days, cadence_min)
    mag = mag_base + amp_mag * np.sin(2 * np.pi * t / period)
    if noise_mag > 0:
        mag = mag + np.random.default_rng(seed).normal(0.0, noise_mag, len(t))
    err = np.full(len(t), max(noise_mag, _ERR_FLOOR))
    return MLLightCurve(event_id, t, mag, err, np.full(len(t), BAND), dict(kind="variable"))


def make_flat(**kw) -> MLLightCurve:
    """Yalnızca gürültü (olay yok)."""
    kw.setdefault("t0", 1e6)  # olay sezon dışında
    lc = make_pspl(**kw)
    lc.meta = dict(kind="flat")
    return lc


def add_outlier(lc: MLLightCurve, idx: int, delta_mag: float = -1.0) -> MLLightCurve:
    mag = lc.mag.copy()
    mag[idx] += delta_mag
    return MLLightCurve(lc.event_id, lc.t.copy(), mag, lc.mag_err.copy(), lc.band.copy(), dict(lc.meta))


def with_gap(lc: MLLightCurve, start: float, end: float) -> MLLightCurve:
    keep = ~((lc.t >= start) & (lc.t <= end))
    return MLLightCurve(lc.event_id, lc.t[keep], lc.mag[keep], lc.mag_err[keep], lc.band[keep], dict(lc.meta))
