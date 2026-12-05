"""benchmark.rescore: karar kuralı turu önceki ölçümlere uygulanır ve vetting.decide ile tutarlıdır."""
import vetting
from benchmark import rescore

BASE = {"detected": True, "status": "KUVVETLİ ADAY", "period_days": 3.5, "rp_earth": 2.0, "a_rs": 9.0,
        "snr": 40.0, "odd_even_verdict": "OK", "secondary_verdict": "OK", "centroid_status": "TEMİZ (...)",
        "ml_prob_physical": 85.0}


def _decide(row):
    t = {k: row[k] for k in ("detected", "period_days", "snr", "odd_even_verdict", "secondary_verdict",
                             "centroid_status", "a_rs")}
    t["mission"] = "Kepler"
    return vetting.decide(t, {"planet_prob": row["ml_prob_physical"], "estimated_radius_earth": row["rp_earth"]})["status"]


def test_rescore_matches_vetting_decide():
    for over in ({}, {"period_days": 372.0}, {"a_rs": 1.2}, {"rp_earth": 27.0}, {"period_days": 290.0}):
        row = {**BASE, **over}
        assert rescore.rescore([row])[0]["status"] == _decide(row), over


def test_false_positive_and_no_signal_rows_unchanged():
    fp = {**BASE, "status": "SAHTE POZİTİF", "period_days": 372.0}
    ns = {"detected": False, "status": "SİNYAL YOK", "period_days": 372.0}
    assert [r["status"] for r in rescore.rescore([fp, ns])] == ["SAHTE POZİTİF", "SİNYAL YOK"]
