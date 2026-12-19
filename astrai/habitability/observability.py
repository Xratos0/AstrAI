"""Gözlenebilirlik metrikleri: TSM (Kempton vd. 2018) ve ESM."""
from __future__ import annotations

import math

import numpy as np

# Kempton et al. 2018, PASP 130 114401 (arXiv:1805.03671), Tablo 1:
# (yarıçap üst sınırı R⊕, ölçek çarpanı). Üst sınır dışlayıcıdır (rade < sınır).
TSM_SCALE = [(1.5, 0.190), (2.75, 1.26), (4.0, 1.28), (10.0, 1.15)]
# Kempton vd. 2018: yüksek öncelik eşiği (yarıçap < 1,5 için 10; 1,5–10 için 90).
TSM_THRESHOLD = [(1.5, 10.0), (10.0, 90.0)]
ESM_THRESHOLD = 7.5  # Kempton vd. 2018, kayalık gezegenler için ESM eşiği
ESM_WAVELENGTH_M = 7.5e-6  # MIRI 7.5 µm bandı (Kempton vd. 2018, Denk. 4)
ESM_SCALE = 4.29e6  # Kempton vd. 2018, Denk. 4
ESM_TDAY_FACTOR = 1.10  # gündüz yüzü sıcaklığı = 1,10·Teq (Kempton vd. 2018)
TSM_NO_MASS_FLAG = "tsm_no_mass"

_R_EARTH_M = 6.371e6  # IAU 2015 B3 nominal
_R_SUN_M = 6.957e8  # IAU 2015 B3 nominal
_H = 6.62607015e-34  # J s, SI
_C = 2.99792458e8  # m/s, SI
_K = 1.380649e-23  # J/K, SI


def _bad(x) -> bool:
    return x is None or not math.isfinite(float(x))


def _lookup(table, rade: float):
    for upper, value in table:
        if rade < upper:
            return value
    return None


def tsm(rade, mass, teq, rstar, jmag) -> float | None:
    """TSM = ölçek·R³·Teq/(M·R*²)·10^(−J/5). Kütle yoksa None (tahmin yapılmaz)."""
    if any(_bad(v) for v in (rade, mass, teq, rstar, jmag)):
        return None
    if rade <= 0 or mass <= 0 or teq <= 0 or rstar <= 0:
        return None
    scale = _lookup(TSM_SCALE, rade)
    if scale is None:
        return None
    return float(scale * rade**3 * teq / (mass * rstar**2) * 10 ** (-jmag / 5))


def _planck(wavelength: float, temp: float) -> float:
    return 2 * _H * _C**2 / wavelength**5 / np.expm1(_H * _C / (wavelength * _K * temp))


def esm(rade, rstar, teq, teff, kmag) -> float | None:
    if any(_bad(v) for v in (rade, rstar, teq, teff, kmag)):
        return None
    if rade <= 0 or rstar <= 0 or teq <= 0 or teff <= 0:
        return None
    ratio = _planck(ESM_WAVELENGTH_M, ESM_TDAY_FACTOR * teq) / _planck(ESM_WAVELENGTH_M, teff)
    area = (rade * _R_EARTH_M / (rstar * _R_SUN_M)) ** 2
    return float(ESM_SCALE * ratio * area * 10 ** (-kmag / 5))


def jwst_observable(rade, tsm_value, esm_value) -> bool:
    """Kempton vd. 2018: TSM eşiğin üstünde (kesin ">") ya da rade < 1,5 için ESM ≥ 7,5."""
    threshold = _lookup(TSM_THRESHOLD, rade) if not _bad(rade) else None
    if threshold is not None and not _bad(tsm_value) and tsm_value > threshold:
        return True
    return bool(not _bad(rade) and rade < 1.5 and not _bad(esm_value) and esm_value >= ESM_THRESHOLD)
