"""PSPL (nokta kaynak, nokta mercek) fiti. Zaman gün, parlaklık mag; akı yalnızca burada."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.optimize import minimize

from astrai.microlens.schema import MLLightCurve

U0_BOUNDS = (1e-4, 3.0)
TE_BOUNDS = (0.05, 500.0)  # gün
U0_START = 0.3
TE_START = 10.0  # gün
N_BRIGHT = 5
N_PARAMS = 5  # t0, u0, tE, fs, fb
MAG_ZP = 22.0  # MulensModel'in akı sıfır noktası; fs/fb aynı birimde
LOG_STEP = 0.3  # log10 u0 / log10 tE için başlangıç simpleks adımı


@dataclass
class PSPLFit:
    t0: float
    u0: float
    tE: float
    fs: float
    fb: float
    chi2: float
    chi2_flat: float
    dof: int
    converged: bool

    @property
    def delta_chi2(self) -> float:
        return self.chi2_flat - self.chi2


def _band_mask(lc: MLLightCurve, band: str | None) -> np.ndarray:
    names = np.asarray(lc.band).astype(str)
    if names.size == 0:
        return np.zeros(0, dtype=bool)
    if band is None:  # varsayılan: en çok noktası olan bant
        vals, counts = np.unique(names, return_counts=True)
        band = str(vals[np.argmax(counts)])
    return names == band


def _failed(chi2_flat: float, n: int) -> PSPLFit:
    """Başarısız fit: parametreler NaN, chi2 = chi2_flat (delta_chi2 = 0, sonlu)."""
    nan = float("nan")
    c = chi2_flat if np.isfinite(chi2_flat) else 0.0
    return PSPLFit(nan, nan, nan, nan, nan, c, c, max(n - N_PARAMS, 0), False)


def fit_pspl(lc: MLLightCurve, band: str | None = None) -> PSPLFit:
    """Tek bantta PSPL fiti. Hata fırlatmaz; başarısızlıkta converged=False.

    Yalnızca lc.t / lc.mag / lc.mag_err / lc.band okunur; lc.meta (gerçek değerler) asla.
    """
    chi2_flat, n = 0.0, 0
    try:
        m = _band_mask(lc, band)
        t, mag, err = lc.t[m], lc.mag[m], lc.mag_err[m]
        n = len(t)
        if n == 0:
            return _failed(0.0, 0)
        flux = 10.0 ** (-0.4 * (mag - MAG_ZP))
        w = 1.0 / (flux * err * (0.4 * np.log(10.0))) ** 2
        fmean = float(w @ flux) / float(w.sum())
        chi2_flat = float(w @ (flux - fmean) ** 2)  # sabit parlaklık (ağırlıklı ortalama)
        if n <= N_PARAMS or not np.isfinite(chi2_flat):
            return _failed(chi2_flat, n)
        t0_start = float(np.median(t[np.argsort(mag, kind="stable")[:N_BRIGHT]]))
        return _fit(t, flux, w, fmean, chi2_flat, t0_start)
    except Exception:
        return _failed(chi2_flat, n)


def _magnification(t, t0, u0, tE):
    """Nokta kaynak Paczyński büyütmesi (nokta kaynak için analitik ve kesin)."""
    tau = (t - t0) / tE
    u2 = u0 * u0 + tau * tau
    return (u2 + 2.0) / np.sqrt(u2 * (u2 + 4.0))


def _fit(t, flux, w, fmean, chi2_flat, t0_start) -> PSPLFit:
    # Akı ağırlıklı ortalamaya göre merkezlenir: F' = F − F̄. Model fs·A + fb'in doğrusal
    # ağırlıklı en küçük kareler çözümü fs = Σw·Ac·F' / Σw·Ac², χ² = χ²_düz − fs·Σw·Ac·F'
    # (Ac = A − Ā). MulensModel Event.get_chi2 ile aynı χ² (testte karşılaştırılır).
    sw = float(w.sum())
    wfc = w * (flux - fmean)

    def solve(x):
        a = _magnification(t, x[0], 10.0 ** x[1], 10.0 ** x[2])
        abar = float(w @ a) / sw
        ac = a - abar
        saa = float((w * ac) @ ac)
        saf = float(wfc @ ac)
        fs = saf / saa if saa > 0.0 else 0.0
        return chi2_flat - fs * saf, fs, fmean - fs * abar

    def chi2(x):
        c = solve(x)[0]
        return c if np.isfinite(c) else 1e300

    lo = np.array([-np.inf, np.log10(U0_BOUNDS[0]), np.log10(TE_BOUNDS[0])])
    hi = np.array([np.inf, np.log10(U0_BOUNDS[1]), np.log10(TE_BOUNDS[1])])
    bounds = list(zip(lo, hi))

    def run(t0, u0, tE):
        x0 = np.clip([t0, np.log10(u0), np.log10(tE)], lo, hi)
        simplex = [x0]
        for i, step in enumerate((0.2 * 10.0 ** x0[2], LOG_STEP, LOG_STEP)):
            v = x0.copy()
            # Sınırdaki başlangıçta adım içeri yönelir; yoksa kırpılan köşe x0'la çakışır.
            v[i] += step if x0[i] + step <= hi[i] else -step
            simplex.append(v)
        return minimize(chi2, x0, method="Nelder-Mead", bounds=bounds,
                        options=dict(initial_simplex=np.array(simplex)))

    first = run(t0_start, U0_START, TE_START)
    t0_1, u0_1, tE_1 = first.x[0], 10.0 ** first.x[1], 10.0 ** first.x[2]
    best = first
    for k in (-1.0, 0.0, 1.0):  # ±tE ızgarasında 3 t0 başlangıcı, en düşük χ² seçilir
        r = run(t0_1 + k * tE_1, u0_1, tE_1)
        if r.fun < best.fun:
            best = r
    x = best.x
    c, fs, fb = solve(x)
    ok = bool(best.success) and np.isfinite(c) and np.isfinite(fs) and np.isfinite(fb)
    return PSPLFit(float(x[0]), float(10.0 ** x[1]), float(10.0 ** x[2]), float(fs),
                   float(fb), float(c), chi2_flat, len(t) - N_PARAMS, ok)
