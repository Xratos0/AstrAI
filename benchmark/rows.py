"""Benchmark JSONL satırı -> vetting.decide()/vetting_checks() girdisi (tek eşleme, kural tekrarı yok)."""
from __future__ import annotations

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
