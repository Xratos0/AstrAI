"""Davranış anlık görüntülerini (golden) üretir: python scripts/make_golden.py

Mevcut kodla çalıştırılır; vetting kararları, benchmark metrikleri ve transit_analyzer adları
tests/golden/ altına yazılır. Refactor görevleri bu dosyalara birebir uymak zorundadır."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

import transit_analyzer  # noqa: E402
import vetting  # noqa: E402
from benchmark import metrics  # noqa: E402

DATA = ROOT / "benchmark" / "rapor" / "data"
GOLDEN = ROOT / "tests" / "golden"

_STATUS_FROM_VERDICT = {
    "UNTESTED": "TEST EDİLEMEDİ (golden)",
    "EB": "ŞÜPHELİ (golden)",
    "HALF_PERIOD": "ŞÜPHELİ (golden)",
    "SECONDARY": "ŞÜPHELİ (golden)",
    "OK": "TEMİZ (golden)",
}


def row_to_inputs(row: dict) -> tuple[dict, dict | None]:
    """Benchmark satırını decide()/vetting_checks() girdisine çevirir."""
    transit = {
        "detected": row.get("detected"),
        "period_days": row.get("period_days"),
        "snr": row.get("snr"),
        "a_rs": row.get("a_rs"),
        "mission": "Kepler",
        "odd_even_verdict": row.get("odd_even_verdict"),
        "secondary_verdict": row.get("secondary_verdict"),
        "centroid_status": row.get("centroid_status"),
        "centroid_method": row.get("centroid_method"),
        "centroid_offset_arcsec": row.get("centroid_offset_arcsec"),
    }
    for verdict_key, status_key in (("odd_even_verdict", "odd_even_status"),
                                    ("secondary_verdict", "secondary_status")):
        status = _STATUS_FROM_VERDICT.get(row.get(verdict_key))
        if status is not None:
            transit[status_key] = status
    ml = None
    if row.get("detected"):
        ml = {"planet_prob": row.get("ml_prob_physical"), "estimated_radius_earth": row.get("rp_earth")}
    return transit, ml


def _known_for(row: dict, idx: int):
    """Her yedinci tespit için periyoduyla eşleşen bilinen gezegen (eşleşme dalını da kapsar)."""
    p = row.get("period_days")
    if row.get("detected") and p and idx % 7 == 0:
        return [{"pl_name": "Golden-b", "pl_orbper": p * 1.001}]
    return None


def _special_cases() -> list[tuple[str, dict, dict | None, list | None]]:
    base = {"detected": True, "period_days": 5.0, "snr": 20.0, "a_rs": 12.0, "mission": "Kepler",
            "odd_even_verdict": "OK", "odd_even_status": "TEMİZ (golden)",
            "secondary_verdict": "OK", "secondary_status": "TEMİZ (golden)",
            "centroid_status": "TEMİZ (golden)", "centroid_method": "light_curve",
            "centroid_offset_arcsec": None}
    ml_ok = {"planet_prob": 80.0, "estimated_radius_earth": 2.0}
    cases = []
    # (a) pl_name boş bilinen gezegen: eşleşme sayılmaz
    cases.append(("ozel_pl_name_bos", dict(base), dict(ml_ok), [{"pl_name": "", "pl_orbper": 5.0}]))
    cases.append(("ozel_pl_name_yok", dict(base), dict(ml_ok), [{"pl_orbper": 5.0}]))
    # (b) bilinen gezegen eşleşmesi + EB aynı anda
    eb = dict(base, odd_even_verdict="EB", odd_even_status="ŞÜPHELİ (golden)")
    cases.append(("ozel_bilinen_ve_eb", eb, dict(ml_ok), [{"pl_name": "Kepler-1 b", "pl_orbper": 5.0}]))
    # (c) üç test de UNTESTED
    unt = dict(base, odd_even_verdict="UNTESTED", odd_even_status="TEST EDİLEMEDİ (golden)",
               secondary_verdict="UNTESTED", secondary_status="TEST EDİLEMEDİ (golden)",
               centroid_status="TEST EDİLEMEDİ (golden)")
    cases.append(("ozel_uc_test_untested", unt, dict(ml_ok), None))
    # (d) centroid_status None ama tespit var
    cen = dict(base, centroid_status=None, centroid_method=None)
    cases.append(("ozel_centroid_none", cen, dict(ml_ok), None))
    return cases


def build_vetting_rows() -> tuple[list[dict], dict[str, int]]:
    rows, counts = [], {}
    for path in sorted(DATA.glob("*.jsonl")):
        n = 0
        with open(path, encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                row = json.loads(line)
                transit, ml = row_to_inputs(row)
                known = _known_for(row, n)
                rows.append(_golden_row(f"{path.name}#{row.get('kepid')}", transit, ml, known))
                n += 1
        counts[path.name] = n
    for name, transit, ml, known in _special_cases():
        rows.append(_golden_row(name, transit, ml, known))
    counts["ozel"] = len(_special_cases())
    return rows, counts


def _golden_row(src, transit, ml, known) -> dict:
    return {"src": src, "transit": transit, "ml": ml, "known": known,
            "decide": vetting.decide(transit, ml, known),
            "checks": vetting.vetting_checks(transit, ml, known)}


def _dump(obj, path: Path) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    GOLDEN.mkdir(parents=True, exist_ok=True)
    rows, counts = build_vetting_rows()
    with open(GOLDEN / "vetting_golden.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")

    results = metrics._load_results(str(DATA / "test_v2.jsonl"))
    targets = pd.read_csv(ROOT / "benchmark" / "targets.csv")
    _dump({"score": metrics.score(results, targets), "bootstrap_ci": metrics.bootstrap_ci(results, targets)},
          GOLDEN / "metrics_test_v2.json")
    _dump(sorted(dir(transit_analyzer)), GOLDEN / "transit_analyzer_names.json")
    print(counts, "toplam:", len(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
