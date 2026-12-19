"""JWST atmosfer sonuçları dosyasını yükler ve katalog adlarıyla eşler."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable

import yaml

RESULTS = ("no_thick_atmosphere", "atmosphere_detected", "inconclusive")


def normalize_name(s: str) -> str:
    return re.sub(r"[\s\-_]+", "", s).lower()


def load_jwst(path: Path, catalog_names: Iterable[str]) -> dict[str, dict]:
    """Katalog adı -> kayıt. Eşleşmeyen ad ya da bilinmeyen sonuç ValueError."""
    by_norm = {normalize_name(n): n for n in catalog_names}
    records = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or []
    out: dict[str, dict] = {}
    for rec in records:
        planet = rec["planet"]
        if rec.get("result") not in RESULTS:
            raise ValueError(f"Bilinmeyen sonuç: {rec.get('result')!r} ({planet})")
        name = by_norm.get(normalize_name(planet))
        if name is None:
            raise ValueError(f"Katalogda yok: {planet}")
        out[name] = rec
    return out
