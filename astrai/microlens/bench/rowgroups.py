"""Olay → üst kaynak row group vekili eşlemesi (yalnız duyarlılık aralığı için).

Bölme grubu "ml-<rgespit_event_id // 50>" bir row group ya da gökyüzü bölgesi değildir: gözlem
dosyası `(id − 3000) mod 16` kalanına göre 16 iç içe geçişten oluşur ve bir row group aynı
kalandan, aralarında 16 fark olan ~21 kimlik taşır (docs/microlens-data-schema.md, "Fiziksel
düzen"). Bu modül her ML olayına row group vekilini verir:

    rg-<(id − 3000) mod 16>-<((id − 3000) // 16) // 21>

Vekil yaklaşıktır: gerçek row group sınırları satır sayısından gelir (~1.048.576 satır), 21 kimlik
blokları ile birebir hizalı değildir. Kaynak yalnız önbellek footer'ındaki gerçek tablosunun
`rgespit_event_id` alanıdır; eşleme dosyası yalnız event_id → row group taşır (etiket, sınıf,
yanlış pozitif adı yoktur). Yanlış pozitifler (FP önbelleği) eşlenmez; evaluate onları kendi
`group` anahtarıyla kümeler.

    python -m astrai.microlens.bench.rowgroups --cache ML_ÖNBELLEK.parquet --out rowgroups.csv
    python -m astrai.microlens.bench.evaluate --rows ... --split dev --rowgroup-map rowgroups.csv
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from astrai.microlens.console import utf8_console

ID_BASE = 3000          # şema belgesi: geçiş = (event_id − 3000) mod 16
N_PASSES = 16           # iç içe geçiş sayısı
IDS_PER_ROWGROUP = 21   # row group başına ~21 olay (şema belgesi)


def proxy_rowgroup(rgespit_event_id: int) -> str:
    k = int(rgespit_event_id) - ID_BASE
    return f"rg-{k % N_PASSES}-{(k // N_PASSES) // IDS_PER_ROWGROUP}"


def rowgroup_map(truth: dict[str, dict]) -> dict[str, str]:
    """Gerçek tablosu (opak event_id → {rgespit_event_id, ...}) → event_id → row group vekili.
    `rgespit_event_id` alanı olmayan kayıtlar (yanlış pozitifler) atlanır; başka alan okunmaz."""
    return {eid: proxy_rowgroup(t["rgespit_event_id"]) for eid, t in truth.items()
            if t.get("rgespit_event_id") is not None}


def build_from_cache(cache_path: Path) -> pd.DataFrame:
    """ML önbelleğinin footer'ından (eğri okunmaz) event_id, rowgroup tablosu."""
    from astrai.microlens.data import rgespit
    m = rowgroup_map(rgespit.load_truth(Path(cache_path)))
    return pd.DataFrame(sorted(m.items()), columns=["event_id", "rowgroup"])


def main(argv=None) -> None:
    utf8_console()
    ap = argparse.ArgumentParser(description="ML önbelleğinden event_id → row group vekili CSV'si yazar.")
    ap.add_argument("--cache", type=Path, required=True, help="RGES-PIT ML önbellek dosyası (.parquet)")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    df = build_from_cache(a.cache)
    if df.empty:
        raise SystemExit(f"Önbellekte rgespit_event_id'li olay yok: {a.cache}")
    a.out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(a.out, index=False)
    print(f"{len(df)} olay, {df['rowgroup'].nunique()} row group vekili -> {a.out}")


if __name__ == "__main__":
    main()
