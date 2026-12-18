"""2018 WFIRST mikromercek veri yarışması (dış test). Dosyalar elle indirilir.

Biçim, dosyalar incelenince bu docstring'e yazılacak.
"""
from __future__ import annotations

from pathlib import Path

from astrai.microlens.schema import MLLabel, MLLightCurve

DEFAULT_ROOT = Path("data/external/2018_challenge")
SOURCE_URL = "http://microlensing-source.org/data-challenge/"


def load(root: Path = DEFAULT_ROOT) -> tuple[list[MLLightCurve], list[MLLabel]]:
    root = Path(root)
    if not root.is_dir():
        raise FileNotFoundError(
            f"2018 yarışma verisi bulunamadı: {root}\n"
            f"Elle indirin: {SOURCE_URL} (2018 WFIRST microlensing data challenge, ~250 ışık eğrisi) "
            f"ve dosyaları {root} klasörüne açın.")
    raise NotImplementedError("Dosya biçimi henüz incelenmedi")
