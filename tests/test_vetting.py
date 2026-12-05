"""Kademe 3: kural tabanlı nihai karar (LLM değil)."""
import vetting


def _transit(**over):
    base = {
        "detected": True, "period_days": 3.5, "snr": 40.0,
        "odd_even_verdict": "OK", "odd_even_status": "TEMİZ (...)",
        "secondary_verdict": "OK", "secondary_status": "TEMİZ (...)",
        "centroid_status": "TEMİZ (...)",
    }
    base.update(over)
    return base


ML_YES = {"planet_prob": 85.0, "estimated_radius_earth": 2.0}
ML_NO = {"planet_prob": 20.0, "estimated_radius_earth": 2.0}


def test_missing_detected_flag_with_period_is_treated_as_detection():
    t = _transit()
    del t["detected"]
    assert vetting.decide(t, ML_YES)["status"] != "SİNYAL YOK"


def test_no_signal():
    assert vetting.decide({"detected": False, "detection_status": "SİNYAL YOK (x)"}, None)["status"] == "SİNYAL YOK"


def test_odd_even_eb_is_false_positive():
    v = vetting.decide(_transit(odd_even_verdict="EB", odd_even_status="ŞÜPHELİ (...)"), ML_YES)
    assert v["status"].startswith("SAHTE POZİTİF")
    assert any("Tek-çift" in r for r in v["reasons"])


def test_secondary_eclipse_is_false_positive():
    v = vetting.decide(_transit(secondary_verdict="SECONDARY", secondary_status="ŞÜPHELİ (...)"), ML_YES)
    assert v["status"].startswith("SAHTE POZİTİF")


def test_centroid_shift_is_false_positive_suspect():
    v = vetting.decide(_transit(centroid_status="ŞÜPHELİ (Kayma ...)"), ML_YES)
    assert v["status"].startswith("SAHTE POZİTİF ŞÜPHESİ")


def test_stellar_size_companion():
    v = vetting.decide(_transit(), {"planet_prob": 85.0, "estimated_radius_earth": 35.0})
    assert v["status"].startswith("SAHTE POZİTİF ŞÜPHESİ")


def test_clean_high_snr_ml_positive_is_strong_candidate():
    assert vetting.decide(_transit(), ML_YES)["status"] == "KUVVETLİ ADAY"


def test_ml_negative_is_only_candidate():
    v = vetting.decide(_transit(), ML_NO)
    assert v["status"] == "ADAY"
    assert any("ML" in r for r in v["reasons"])


def test_untested_check_caps_at_candidate():
    v = vetting.decide(_transit(centroid_status="TEST EDİLEMEDİ (...)"), ML_YES)
    assert v["status"] == "ADAY"


def test_low_snr_caps_at_candidate():
    assert vetting.decide(_transit(snr=8.0), ML_YES)["status"] == "ADAY"


def test_known_planet_match_is_reported_as_known():
    known = [{"pl_name": "Kepler-8 b", "pl_orbper": 3.52254}]
    v = vetting.decide(_transit(period_days=3.5225), ML_NO, known_planets=known)
    assert v["status"] == "BİLİNEN GEZEGEN"
    assert v["matched_planet"] == "Kepler-8 b"


def test_known_planet_period_mismatch_is_not_matched():
    known = [{"pl_name": "Kepler-22 b", "pl_orbper": 289.86}]
    v = vetting.decide(_transit(period_days=30.7), ML_YES, known_planets=known)
    assert v["status"] != "BİLİNEN GEZEGEN"


def test_system_never_says_confirmed():
    for t, ml in [(_transit(), ML_YES), (_transit(snr=500), {"planet_prob": 99.9, "estimated_radius_earth": 1})]:
        assert "ONAY" not in vetting.decide(t, ml)["status"]


# ---------- tur 2: KOI kataloğunda bağımsız doğrulanmış fiziksel/sistematik işaretler ----------

def test_kepler_orbital_year_period_is_suspect():
    v = vetting.decide(_transit(period_days=372.0, mission="Kepler"), ML_YES)
    assert v["status"] == "SAHTE POZİTİF ŞÜPHESİ"
    assert any("yörünge yılı" in r for r in v["reasons"])


def test_orbital_year_rule_is_kepler_only_and_bounded():
    assert vetting.decide(_transit(period_days=372.0, mission="TESS"), ML_YES)["status"] == "KUVVETLİ ADAY"
    assert vetting.decide(_transit(period_days=290.0, mission="Kepler"), ML_YES)["status"] == "KUVVETLİ ADAY"
    assert vetting.decide(_transit(period_days=401.0, mission="Kepler"), ML_YES)["status"] == "KUVVETLİ ADAY"


def test_orbit_grazing_stellar_surface_is_suspect():
    v = vetting.decide(_transit(a_rs=1.2), ML_YES)
    assert v["status"] == "SAHTE POZİTİF ŞÜPHESİ"
    assert any("a/R*" in r for r in v["reasons"])
    assert vetting.decide(_transit(a_rs=2.5), ML_YES)["status"] == "KUVVETLİ ADAY"
    assert vetting.decide(_transit(a_rs=None), ML_YES)["status"] == "KUVVETLİ ADAY"


def test_radius_above_25_earth_is_suspect():
    big = {"planet_prob": 85.0, "estimated_radius_earth": 27.0}
    assert vetting.decide(_transit(), big)["status"] == "SAHTE POZİTİF ŞÜPHESİ"
    ok = {"planet_prob": 85.0, "estimated_radius_earth": 22.0}  # şişkin sıcak Jüpiter
    assert vetting.decide(_transit(), ok)["status"] == "KUVVETLİ ADAY"
