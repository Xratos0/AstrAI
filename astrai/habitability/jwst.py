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
    by_norm: dict[str, str] = {}
    ambiguous: dict[str, set[str]] = {}
    for n in catalog_names:
        k = normalize_name(n)
        if k in by_norm and by_norm[k] != n:
            ambiguous.setdefault(k, {by_norm[k]}).add(n)
        by_norm.setdefault(k, n)
    records = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or []
    out: dict[str, dict] = {}
    for rec in records:
        planet = rec.get("planet") if isinstance(rec, dict) else None
        if not isinstance(planet, str) or not planet.strip():
            raise ValueError(f"Kayıtta 'planet' alanı yok ya da boş: {rec!r}")
        if rec.get("result") not in RESULTS:
            raise ValueError(f"Bilinmeyen sonuç: {rec.get('result')!r} ({planet})")
        key = normalize_name(planet)
        if key in ambiguous:
            raise ValueError(f"Ad belirsiz: {planet} katalogda birden çok adla eşleşiyor: "
                             f"{sorted(ambiguous[key])}")
        name = by_norm.get(key)
        if name is None:
            raise ValueError(f"Katalogda yok: {planet}")
        if name in out:
            raise ValueError(f"Aynı gezegen için birden fazla kayıt: {planet} ({name})")
        out[name] = rec
    return out
