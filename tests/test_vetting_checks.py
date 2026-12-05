import pytest
from vetting import decide, vetting_checks, STATUS_CODES

BASE = {"detected": True, "mission": "Kepler", "period_days": 3.5, "snr": 40.0, "a_rs": 9.0,
        "odd_even_verdict": "OK", "odd_even_status": "TEMİZ (...)", "odd_even_sigma": 0.4,
        "secondary_verdict": "OK", "secondary_status": "TEMİZ (...)", "secondary_sigma": 0.5,
        "centroid_status": "TEMİZ (...)", "centroid_method": "light_curve", "centroid_shift_arcsec": 0.01}
ML = {"planet_prob": 80.0, "estimated_radius_earth": 2.0}

CASES = {
    "clean": ({}, ML),
    "eb": ({"odd_even_verdict": "EB", "odd_even_status": "ŞÜPHELİ (...)", "odd_even_sigma": 5.0}, ML),
    "secondary": ({"secondary_verdict": "SECONDARY", "secondary_status": "ŞÜPHELİ (...)", "secondary_sigma": 8.0}, ML),
    "half": ({"odd_even_verdict": "HALF_PERIOD", "odd_even_status": "ŞÜPHELİ (Yarım...)"}, ML),
    "centroid_di": ({"centroid_status": "ŞÜPHELİ (Fark...)", "centroid_method": "difference_image",
                     "centroid_offset_arcsec": 4.3, "centroid_z": 35.0}, ML),
    "untested": ({"centroid_status": "TEST EDİLEMEDİ (...)"}, ML),
    "low_snr": ({"snr": 8.0}, ML),
    "kepler_year": ({"period_days": 372.0}, ML),
    "a_rs": ({"a_rs": 1.2}, ML),
    "big_radius": ({}, {"planet_prob": 80.0, "estimated_radius_earth": 30.0}),
    "multi_fault": ({"odd_even_verdict": "EB", "odd_even_status": "ŞÜPHELİ (...)", "odd_even_sigma": 5.0,
                     "centroid_status": "ŞÜPHELİ (...)", "centroid_shift_arcsec": 0.9,
                     "secondary_status": "TEST EDİLEMEDİ (...)", "snr": 8.0}, ML),
    "low_ml": ({}, {"planet_prob": 20.0, "estimated_radius_earth": 2.0}),
}


def _check(t, ml, code, **kw):
    return next(x for x in vetting_checks(t, ml, **kw)["checks"] if x["code"] == code)


@pytest.mark.parametrize("name", CASES)
def test_status_matches_decide(name):
    over, ml = CASES[name]
    t = {**BASE, **over}
    assert vetting_checks(t, ml)["status_code"] == STATUS_CODES[decide(t, ml)["status"]]


def test_known_match_and_no_signal():
    t = {**BASE}
    r = vetting_checks(t, ML, known_planets=[{"pl_name": "X b", "pl_orbper": 3.5}])
    assert r["status_code"] == "known_planet" and r["matched_planet"] == "X b"
    assert vetting_checks({"detected": False}, None) == {"status_code": "no_signal", "matched_planet": None, "checks": []}


def test_check_records_carry_measured_value_and_threshold():
    r = vetting_checks({**BASE, **CASES["centroid_di"][0]}, ML)
    c = next(x for x in r["checks"] if x["code"] == "centroid")
    assert c == {"code": "centroid", "result": "fail", "effect": "suspect", "value": 4.3, "threshold": 1.5, "unit": "arcsec"}
    assert [x["code"] for x in r["checks"]] == ["known_match", "odd_even", "half_period", "secondary", "centroid",
                                                 "radius", "kepler_year", "a_rs", "snr", "ml_prob"]


def test_tess_kepler_year_not_applicable():
    r = vetting_checks({**BASE, "mission": "TESS"}, ML)
    assert next(x for x in r["checks"] if x["code"] == "kepler_year")["result"] == "not_applicable"


def test_odd_even_and_half_period_records():
    eb = _check({**BASE, **CASES["eb"][0]}, ML, "odd_even")
    assert eb == {"code": "odd_even", "result": "fail", "effect": "fp", "value": 5.0, "threshold": 3.0, "unit": "sigma"}
    half = {**BASE, **CASES["half"][0]}
    assert _check(half, ML, "odd_even")["result"] == "pass"
    assert _check(half, ML, "half_period")["result"] == "fail"
    assert _check(half, ML, "half_period")["effect"] == "cap"
    assert _check(BASE, ML, "half_period")["result"] == "pass"


def test_untested_odd_even_makes_half_period_not_applicable():
    t = {**BASE, "odd_even_verdict": "UNTESTED", "odd_even_status": "TEST EDİLEMEDİ (...)"}
    assert _check(t, ML, "odd_even")["result"] == "untested"
    assert _check(t, ML, "odd_even")["effect"] == "cap"
    assert _check(t, ML, "half_period")["result"] == "not_applicable"


def test_secondary_record_has_both_thresholds():
    c = _check({**BASE, **CASES["secondary"][0]}, ML, "secondary")
    assert c == {"code": "secondary", "result": "fail", "effect": "fp", "value": 8.0,
                 "threshold": [3.0, 0.10], "unit": "sigma"}


def test_centroid_light_curve_and_untested():
    c = _check({**BASE, "centroid_status": "ŞÜPHELİ (...)", "centroid_shift_arcsec": 0.9}, ML, "centroid")
    assert (c["result"], c["value"], c["threshold"]) == ("fail", 0.9, 0.40)
    u = _check({**BASE, **CASES["untested"][0]}, ML, "centroid")
    assert (u["result"], u["effect"]) == ("untested", "cap")


def test_pass_records_carry_would_be_effect():
    assert _check(BASE, ML, "odd_even")["effect"] == "fp"
    assert _check(BASE, ML, "radius")["effect"] == "suspect"
    assert _check(BASE, ML, "snr")["effect"] == "cap"


def test_radius_ml_and_missing_values():
    r = _check({**BASE}, {"planet_prob": 20.0, "estimated_radius_earth": 30.0}, "radius")
    assert (r["result"], r["value"], r["threshold"], r["unit"]) == ("fail", 30.0, 25.0, "R_earth")
    assert _check(BASE, None, "radius")["result"] == "not_applicable"
    assert _check(BASE, None, "ml_prob")["result"] == "not_applicable"
    assert _check(BASE, {"planet_prob": 20.0}, "ml_prob")["result"] == "fail"
    assert _check({**BASE, "a_rs": None}, ML, "a_rs")["result"] == "not_applicable"


def test_snr_none_counts_as_zero_like_decide():
    t = {**BASE, "snr": None}
    c = _check(t, ML, "snr")
    assert c["result"] == "fail" and c["value"] == 0.0
    assert vetting_checks(t, ML)["status_code"] == STATUS_CODES[decide(t, ML)["status"]]


def test_known_match_record():
    kp = [{"pl_name": "X b", "pl_orbper": 3.5}]
    c = _check(BASE, ML, "known_match", known_planets=kp)
    assert (c["result"], c["effect"], c["value"]) == ("pass", "info", 3.5)
    n = _check(BASE, ML, "known_match", known_planets=[{"pl_name": "Y", "pl_orbper": 9.0}])
    assert (n["result"], n["value"]) == ("not_applicable", None)


def test_nameless_catalog_entry_is_not_a_known_match_like_decide():
    kp = [{"pl_orbper": 3.5}]
    r = vetting_checks(BASE, ML, known_planets=kp)
    assert r["status_code"] == STATUS_CODES[decide(BASE, ML, known_planets=kp)["status"]] == "strong_candidate"
    assert r["matched_planet"] is None
    assert next(x for x in r["checks"] if x["code"] == "known_match")["result"] == "not_applicable"
