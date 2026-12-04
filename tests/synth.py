"""Testler için cevabı bilinen sentetik Kepler ışık eğrileri."""
import numpy as np
import lightkurve as lk

CADENCE_DAYS = 29.4 / 1440.0  # Kepler uzun kadans


def make_lc(period, depth, dur_hours, baseline=360.0, noise=1e-4, odd_depth=None,
            secondary_depth=0.0, seed=0, t0=1.3):
    """Trapez geçişli ışık eğrisi.

    odd_depth: tek numaralı geçişlerin derinliği (örten çift benzetimi).
    secondary_depth: faz 0.5'teki ikincil tutulma derinliği.
    """
    rng = np.random.default_rng(seed)
    t = np.arange(0.0, baseline, CADENCE_DAYS)
    dur = dur_hours / 24.0
    tau = 0.15 * dur

    def dip(center_phase_shift, depths):
        ph = ((t - t0 - center_phase_shift + 0.5 * period) % period) - 0.5 * period
        shape = np.clip((dur / 2 - np.abs(ph)) / tau, 0.0, 1.0)
        return depths * shape

    epochs = np.round((t - t0) / period).astype(int)
    d = np.full_like(t, depth)
    if odd_depth is not None:
        d[epochs % 2 != 0] = odd_depth
    flux = 1.0 - dip(0.0, d)
    if secondary_depth:
        flux -= dip(0.5 * period, np.full_like(t, secondary_depth))
    flux += rng.normal(0.0, noise, t.size)
    return lk.LightCurve(time=t, flux=flux, flux_err=np.full_like(t, noise))


def inject(lc, period, depth, dur_hours, t0=0.7, odd_depth=None):
    """Var olan ışık eğrisine ikinci bir trapez geçiş ekler (odd_depth: tek numaralı geçişlerin derinliği)."""
    t = lc.time.value
    dur = dur_hours / 24.0
    ph = ((t - t0 + 0.5 * period) % period) - 0.5 * period
    shape = np.clip((dur / 2 - np.abs(ph)) / (0.15 * dur), 0.0, 1.0)
    d = np.full_like(t, depth, dtype=float)
    if odd_depth is not None:
        d[np.round((t - t0) / period).astype(int) % 2 != 0] = odd_depth
    out = lc.copy()
    out.flux = lc.flux.value - d * shape
    return out


def with_centroids(lc, col0=100.0, row0=200.0, shift_px=0.0, period=None, t0=1.3, dur_hours=3.0,
                   jitter=0.002, seed=0):
    """Işık eğrisine centroid sütunları ekler; geçiş sırasında shift_px kadar kayma uygular."""
    rng = np.random.default_rng(seed)
    t = lc.time.value
    col = col0 + rng.normal(0, jitter, t.size)
    row = row0 + rng.normal(0, jitter, t.size)
    if shift_px and period:
        ph = ((t - t0 + 0.5 * period) % period) - 0.5 * period
        col = col + np.where(np.abs(ph) < dur_hours / 48.0, shift_px, 0.0)
    out = lc.copy()
    out["centroid_col"] = col
    out["centroid_row"] = row
    return out
