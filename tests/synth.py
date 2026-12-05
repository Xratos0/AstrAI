"""Testler için cevabı bilinen sentetik Kepler ışık eğrileri."""
import numpy as np
import lightkurve as lk

CADENCE_DAYS = 29.4 / 1440.0  # Kepler uzun kadans


def make_lc(period, depth, dur_hours, baseline=360.0, noise=1e-4, odd_depth=None,
            secondary_depth=0.0, seed=0, t0=1.3, epoch_depth_jitter=0.0):
    """Trapez geçişli ışık eğrisi.

    odd_depth: tek numaralı geçişlerin derinliği (örten çift benzetimi).
    secondary_depth: faz 0.5'teki ikincil tutulma derinliği.
    epoch_depth_jitter: her geçişin derinliği ×(1 + j·U(-1,1)); geçişten geçişe saçılma
        (leke/TTV/kırmızı gürültü benzetimi). Ayrı bir üreteç kullanır, gürültü dizisini değiştirmez.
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
    if epoch_depth_jitter:
        jrng = np.random.default_rng(seed + 10_000)
        scale = 1.0 + epoch_depth_jitter * jrng.uniform(-1.0, 1.0, epochs.max() - epochs.min() + 1)
        d = d * scale[epochs - epochs.min()]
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


NEIGHBOR_DIRECTIONS = ((1, 0), (0, 1), (-1, 0), (0, -1))  # Kepler dönüşü: komşu her çeyrekte 90° döner


def make_tpf_cubes(on="target", depth_total=1e-3, period=3.0, t0=1.3, dur_hours=3.0, baseline=90.0,
                   noise=1.0, seed=0, size=11, target_flux=1e5, neighbor_flux=2e4, neighbor_sep=2.0, sigma_px=1.0,
                   target_xy=None):
    """Fark görüntüsü testi için sentetik piksel küpleri (çeyrek başına bir küp).

    Hedef target_xy'de (varsayılan pul merkezi (5,5); merkez dışı kırpma için örn. (1.5, 2.0));
    komşu yıldız hedeften neighbor_sep piksel uzakta ve yönü küpten küpe döner.
    on="target": geçiş hedefte; on="neighbor": tutulma komşuda (arka plan örten çift); on="none": geçiş yok.
    depth_total: diyaframdaki toplam akıda görülen kesirsel düşüş.
    """
    rng = np.random.default_rng(seed)
    yy, xx = np.indices((size, size)).astype(float)
    cx, cy = target_xy if target_xy is not None else ((size - 1) / 2.0, (size - 1) / 2.0)

    def psf(x0, y0, flux):
        return flux * np.exp(-((xx - x0) ** 2 + (yy - y0) ** 2) / (2 * sigma_px ** 2)) / (2 * np.pi * sigma_px ** 2)

    total = target_flux + neighbor_flux
    dur = dur_hours / 24.0
    cubes = []
    for q, (dx, dy) in enumerate(NEIGHBOR_DIRECTIONS):
        t = np.arange(0.0, baseline, CADENCE_DAYS) + q * baseline
        ph = ((t - t0 + 0.5 * period) % period) - 0.5 * period
        in_tr = (np.abs(ph) < dur / 2)[:, None, None]
        target = psf(cx, cy, target_flux)[None]
        neighbor = psf(cx + neighbor_sep * dx, cy + neighbor_sep * dy, neighbor_flux)[None]
        if on == "target":
            target = target * (1.0 - in_tr * depth_total * total / target_flux)
        elif on == "neighbor":
            neighbor = neighbor * (1.0 - in_tr * depth_total * total / neighbor_flux)
        flux = target + neighbor + rng.normal(0.0, noise, (t.size, size, size))
        cubes.append({"time": t, "flux": flux.astype(np.float32), "target_xy": (cx, cy)})
    return cubes
