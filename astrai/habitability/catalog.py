"""NASA Exoplanet Archive ``pscomppars`` tablosunu TAP üzerinden çeker."""
from __future__ import annotations

import io
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

TAP_URL = "https://exoplanetarchive.ipac.caltech.edu/TAP/sync"

COLUMNS = [
    "pl_name", "hostname",
    "pl_rade", "pl_radeerr1", "pl_radeerr2", "pl_radelim", "pl_rade_reflink",
    "pl_bmasse", "pl_bmasseerr1", "pl_bmasseerr2", "pl_bmasselim", "pl_bmassprov",
    "pl_orbper", "tran_flag",
    "pl_orbsmax", "pl_orbsmaxerr1", "pl_orbsmaxerr2",
    "pl_insol", "pl_insolerr1", "pl_insolerr2",
    "st_teff", "st_tefferr1", "st_tefferr2",
    "st_rad", "st_raderr1", "st_raderr2",
    "st_mass", "st_masserr1", "st_masserr2",
    "st_lum", "st_lumerr1", "st_lumerr2",
    "sy_dist", "sy_jmag", "sy_kmag", "disc_facility",
]

DEFAULT_CACHE = Path("data/habitability/pscomppars.csv")


def fetch_pscomppars(cache: Path = DEFAULT_CACHE, refresh: bool = False) -> pd.DataFrame:
    """Tabloyu döndürür; ``refresh`` False ve önbellek varsa ağa çıkmaz."""
    cache = Path(cache)
    if cache.exists() and not refresh:
        df = pd.read_csv(cache)
        eksik = set(COLUMNS) - set(df.columns)
        if eksik:
            raise ValueError(
                f"Önbellek {cache} eski biçimde: beklenen sütunlar yok: {sorted(eksik)}. "
                "Kataloğu yeniden çekmek için --refresh ile çalıştırın "
                "(python -m astrai.habitability.run --refresh).")
        if len(df) == 0:
            raise ValueError(f"Önbellek {cache} boş (0 satır). --refresh ile yeniden çekin.")
        return df

    query = f"select {','.join(COLUMNS)} from pscomppars"
    resp = requests.get(TAP_URL, params={"query": query, "format": "csv"}, timeout=120)
    resp.raise_for_status()
    try:
        df = pd.read_csv(io.StringIO(resp.text))
    except Exception as exc:
        raise ValueError(f"Arşiv yanıtı CSV olarak okunamadı: {exc}") from exc
    eksik = set(COLUMNS) - set(df.columns)
    if eksik:
        raise ValueError(f"Arşiv yanıtında beklenen sütunlar yok: {sorted(eksik)}")
    if len(df) == 0:
        raise ValueError("Arşiv yanıtı boş (0 satır); önbellek yazılmadı.")

    cache.parent.mkdir(parents=True, exist_ok=True)
    _atomic_write(cache, lambda f: df.to_csv(f, index=False))
    meta = {
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": TAP_URL,
        "table": "pscomppars",
        "rows": int(len(df)),
    }
    _atomic_write(cache.with_suffix(".meta.json"), lambda f: f.write(json.dumps(meta, indent=2)))
    return df


def _atomic_write(path: Path, write) -> None:
    """Geçici dosyaya yaz, sonra os.replace; hata olursa kısmi dosya kalmaz."""
    tmp = path.with_name(path.name + ".tmp")
    try:
        with open(tmp, "w", encoding="utf-8", newline="") as f:
            write(f)
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()
