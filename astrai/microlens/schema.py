"""İç şema: ışık eğrisi, etiket ve sınıf. Zaman gün (HJD-2450000), parlaklık mag."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

import numpy as np

PLANET_Q_MAX = 0.03


class MLClass(str, Enum):
    SINGLE_LENS = "single_lens"
    PLANETARY_ANOMALY = "planetary_anomaly"
    BINARY_STAR = "binary_star"
    VARIABLE_OR_ARTIFACT = "variable_or_artifact"


@dataclass
class MLLightCurve:
    event_id: str
    t: np.ndarray
    mag: np.ndarray
    mag_err: np.ndarray
    band: np.ndarray
    meta: dict = field(default_factory=dict)

    def __post_init__(self):
        self.t = np.asarray(self.t, dtype=float)
        self.mag = np.asarray(self.mag, dtype=float)
        self.mag_err = np.asarray(self.mag_err, dtype=float)
        self.band = np.asarray(self.band)
        n = len(self.t)
        if not (len(self.mag) == len(self.mag_err) == len(self.band) == n):
            raise ValueError("t, mag, mag_err ve band eşit uzunlukta olmalı")
        good = np.isfinite(self.t) & np.isfinite(self.mag) & np.isfinite(self.mag_err)
        if not good.all():
            self.t, self.mag = self.t[good], self.mag[good]
            self.mag_err, self.band = self.mag_err[good], self.band[good]
        if len(self.t) > 1 and np.any(np.diff(self.t) < 0):
            order = np.argsort(self.t, kind="stable")
            self.t, self.mag = self.t[order], self.mag[order]
            self.mag_err, self.band = self.mag_err[order], self.band[order]


@dataclass
class MLLabel:
    event_id: str
    cls: MLClass
    t0: float | None
    u0: float | None
    tE: float | None
    q: float | None
    s: float | None
    rho: float | None
    source: str


def class_from_lens(n_lenses: int, q: float | None, is_variable: bool) -> MLClass:
    if is_variable:
        return MLClass.VARIABLE_OR_ARTIFACT
    if n_lenses == 1:
        return MLClass.SINGLE_LENS
    if n_lenses == 2:
        if q is not None and q < PLANET_Q_MAX:
            return MLClass.PLANETARY_ANOMALY
        return MLClass.BINARY_STAR
    raise ValueError(f"Desteklenmeyen mercek sayısı: {n_lenses}")
