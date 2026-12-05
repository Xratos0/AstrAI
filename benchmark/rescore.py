"""Yalnızca karar kurallarını (vetting) değiştiren bir turu ölçümleri yeniden yapmadan puanlar.

Ölçümler (periyot, a/R*, yarıçap, centroid...) aynı kaldığı için önceki turun satırlarına yeni kurallar
uygulanır: SAHTE POZİTİF satırlar korunur; yeni bir şüphe kuralı tetiklenirse statü SAHTE POZİTİF ŞÜPHESİ olur.
"""
import argparse
import json
from pathlib import Path

import vetting


def suspect_reasons(row: dict) -> list:
    """vetting.decide içindeki tur 2 şüphe kurallarının satır alanlarıyla birebir karşılığı."""
    out = []
    radius = row.get("rp_earth")
    if radius is not None and radius > vetting.MAX_PLANET_RADIUS_EARTH:
        out.append("radius")
    p = row.get("period_days")
    lo, hi = vetting.KEPLER_YEAR_BAND
    if row.get("mission", "Kepler") == "Kepler" and p is not None and lo < p < hi:
        out.append("kepler_year")
    a = row.get("a_rs")
    if a is not None and a < vetting.MIN_A_RS:
        out.append("a_rs")
    return out


def rescore(rows: list) -> list:
    new = []
    for r in rows:
        r = dict(r)
        if r.get("detected") and not str(r.get("status", "")).startswith("SAHTE POZİTİF"):
            if suspect_reasons(r):
                r["status"] = "SAHTE POZİTİF ŞÜPHESİ"
        new.append(r)
    return new


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()
    rows = [json.loads(l) for l in a.src.read_text(encoding="utf-8").splitlines() if l.strip()]
    a.out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rescore(rows)), encoding="utf-8")


if __name__ == "__main__":
    main()
