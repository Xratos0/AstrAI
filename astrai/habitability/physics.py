"""Vektörel fizik fonksiyonları: HZ, kompozisyon, akı, Teq. Girdi None -> çıktı None."""
from __future__ import annotations

import numpy as np

from astrai.habitability import constants as C

MSINI_REASON = ("yalnızca M·sin(i) biliniyor: kütle alt sınırdır, bu nedenle "
                "P(kayalık) bir üst tahmindir")
# Yarıçap ölçülmüş ve kütle M·sin(i) ise yön tersine döner: Zeng sınırı kütleyle büyür.
MSINI_RADIUS_REASON = ("kütle yalnızca M·sin(i) (alt sınır): Zeng yarıçap sınırı da alt sınırdır, "
                       "bu nedenle P(kayalık) bir alt tahmindir")

_BOUNDS = {
    "conservative": ("maximum_greenhouse", "runaway_greenhouse"),  # (dış, iç)
    "optimistic": ("early_mars", "recent_venus"),
}


def seff(teff: np.ndarray, boundary: str) -> np.ndarray:
    s0, a, b, c, d = C.KOPPARAPU_2014[boundary]
    t = np.asarray(teff, dtype=float) - C.KOPPARAPU_T_REF
    return s0 + a * t + b * t**2 + c * t**3 + d * t**4


def hz_extrapolated(teff: np.ndarray | None) -> bool:
    """Medyan Teff Kopparapu geçerlilik aralığı dışındaysa True (HZ yine hesaplanır)."""
    if teff is None:
        return False
    m = float(np.median(teff))
    return m < C.TEFF_RANGE[0] or m > C.TEFF_RANGE[1]


def insolation(insol, a, lum, rstar, teff) -> tuple[np.ndarray | None, str]:
    """Öncelik: insol > lum/a² > rstar²(teff/5772)⁴/a². Hiçbiri yoksa (None, 'none')."""
    if insol is not None:
        return np.asarray(insol, dtype=float), "insol"
    if a is not None and lum is not None:
        return np.asarray(lum, dtype=float) / np.asarray(a, dtype=float) ** 2, "lum_a2"
    if a is not None and rstar is not None and teff is not None:
        L = np.asarray(rstar, dtype=float) ** 2 * (np.asarray(teff, dtype=float) / C.TEFF_SUN) ** 4
        return L / np.asarray(a, dtype=float) ** 2, "rstar_teff_a2"
    return None, "none"


def p_in_hz(S: np.ndarray, teff: np.ndarray, kind: str) -> float:
    if kind not in _BOUNDS:
        raise ValueError(f"bilinmeyen HZ türü: {kind!r}")
    outer, inner = _BOUNDS[kind]
    S = np.asarray(S, dtype=float)
    inside = (S >= seff(teff, outer)) & (S <= seff(teff, inner))
    return float(np.mean(inside))


def rocky_radius_limit(mass: np.ndarray) -> np.ndarray:
    """Zeng vd. 2016, CMF = 0 (saf silikat) üst sınırı."""
    return 1.07 * np.asarray(mass, dtype=float) ** (1 / 3.7)


def p_rocky(rade, mass, mass_is_msini: bool) -> tuple[float | None, set[str]]:
    if rade is not None and mass is not None:
        flags = {"mass_msini"} if mass_is_msini else set()
        return float(np.mean(np.asarray(rade) <= rocky_radius_limit(mass))), flags
    if rade is not None:
        return float(np.mean(np.asarray(rade) <= C.RADIUS_ROCKY_ONLY)), set()
    if mass is not None:
        flags = {"msini_only"} if mass_is_msini else set()
        return float(np.mean(np.asarray(mass) <= C.MASS_ROCKY_ONLY)), flags
    return None, set()


def p_subneptune_zone(rade) -> float | None:
    if rade is None:
        return None
    r = np.asarray(rade)
    return float(np.mean((r > C.RADIUS_ROCKY_ONLY) & (r <= C.RADIUS_SUBNEPTUNE_MAX)))


def teq(teff, rstar, a, albedo: float = 0.0) -> np.ndarray:
    return (np.asarray(teff, dtype=float)
            * np.sqrt(np.asarray(rstar, dtype=float) * C.R_SUN_AU / (2 * np.asarray(a, dtype=float)))
            * (1 - albedo) ** 0.25)
