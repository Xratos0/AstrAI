"""Yalnızca karar kurallarını (vetting) değiştiren bir turu ölçümleri yeniden yapmadan puanlar.

Ölçümler (periyot, a/R*, yarıçap, centroid...) aynı kaldığı için önceki turun satırlarına yeni kurallar
uygulanır: SAHTE POZİTİF satırlar korunur; yeni bir şüphe kuralı tetiklenirse statü SAHTE POZİTİF ŞÜPHESİ olur.
"""
import argparse
import json
from pathlib import Path

import vetting
from benchmark.rows import row_to_inputs


def rescore(rows: list) -> list:
    new = []
    for r in rows:
        r = dict(r)
        if r.get("detected") and not str(r.get("status", "")).startswith("SAHTE POZİTİF"):
            if vetting.decide(*row_to_inputs(r))["status"] == "SAHTE POZİTİF ŞÜPHESİ":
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
