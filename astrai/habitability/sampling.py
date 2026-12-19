"""Split-normal (asimetrik hata payı) Monte Carlo örnekleyici."""
from __future__ import annotations

import numpy as np
import pandas as pd

N_SAMPLES = 4000
MAX_REDRAW_ROUNDS = 10

# çıktı anahtarı -> (değer sütunu, üst hata sütunu, alt hata sütunu, positive)
_FIELDS = {
    "rade": ("pl_rade", "pl_radeerr1", "pl_radeerr2", True),
    "mass": ("pl_bmasse", "pl_bmasseerr1", "pl_bmasseerr2", True),
    "a": ("pl_orbsmax", "pl_orbsmaxerr1", "pl_orbsmaxerr2", True),
    "insol": ("pl_insol", "pl_insolerr1", "pl_insolerr2", True),
    "teff": ("st_teff", "st_tefferr1", "st_tefferr2", True),
    "rstar": ("st_rad", "st_raderr1", "st_raderr2", True),
    "mstar": ("st_mass", "st_masserr1", "st_masserr2", True),
    # st_lum arşivde log10(L/Lsun); log uzayda örneklenir, sonra 10**x
    "lum": ("st_lum", "st_lumerr1", "st_lumerr2", False),
}


def _clean(x) -> float | None:
    """None/NaN/±inf/pd.NA -> None; aksi halde float."""
    if x is None:
        return None
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None  # pd.NA ve sayıya çevrilemeyenler
    return x if np.isfinite(x) else None


def sample_split_normal(value, err_plus, err_minus, n: int, rng: np.random.Generator,
                        positive: bool = True) -> tuple[np.ndarray | None, bool]:
    """(örnekler, no_uncertainty). Hatalar mutlak değerdir; eksik değer -> (None, False)."""
    value = _clean(value)
    if value is None:
        return None, False
    sp, sm = _clean(err_plus), _clean(err_minus)
    sp = abs(sp) if sp is not None else 0.0
    sm = abs(sm) if sm is not None else 0.0

    if sp == 0.0 and sm == 0.0:
        return np.full(n, value, dtype=float), True
    flag = False
    if sp == 0.0:
        sp, flag = sm, True
    elif sm == 0.0:
        sm, flag = sp, True

    def draw(m: int) -> np.ndarray:
        z = np.abs(rng.standard_normal(m))
        # Arşiv değeri medyan, hatalar %16/%84 farkı: her yarı eşit kütleli (p=0.5).
        # (σ₋/(σ₋+σ₊) olasılığı süreklilik modunu korur ama medyanı kaydırır.)
        lower = rng.random(m) < 0.5
        return np.where(lower, value - sm * z, value + sp * z)

    out = draw(n)
    if positive:
        for _ in range(MAX_REDRAW_ROUNDS):
            bad = out <= 0
            if not bad.any():
                break
            out[bad] = draw(int(bad.sum()))
        # Brief np.nextafter(0, 1) (denormal) der; denormal kareleme/bölmede 0'a düşer,
        # bu yüzden en küçük normal sayı kullanıldı (bilinçli sapma).
        out[out <= 0] = np.finfo(float).tiny
    return out, flag


def sample_planet(row: pd.Series, n: int = N_SAMPLES, seed: int = 0) -> dict:
    """Bir gezegen satırından tüm girdileri örnekler; eksik olan None kalır.

    ``out["no_uncertainty"]``: hata payı (bir ya da iki tarafı) olmayan değer sütunlarının
    adları (ör. ``"pl_rade"``). Hangisinin etikete dönüşeceğine, girdiyi gerçekten kullanan
    ``tiers.assess`` karar verir (``no_uncertainty:<sütun>``).
    """
    rng = np.random.default_rng(seed)
    out: dict = {}
    point: set[str] = set()
    for key, (val, ep, em, positive) in _FIELDS.items():
        s, no_unc = sample_split_normal(row.get(val), row.get(ep), row.get(em), n, rng,
                                        positive=positive)
        if key == "lum" and s is not None:
            s = 10.0 ** s
        out[key] = s
        if no_unc:
            point.add(val)
    out["no_uncertainty"] = point
    return out
