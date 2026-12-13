"""benchmark.rows.row_to_inputs: benchmark satırı -> decide()/vetting_checks() girdisi."""
from benchmark.rows import row_to_inputs


def test_row_to_inputs_untested_maps_to_status_prefix():
    transit, ml = row_to_inputs({"detected": True, "period_days": 5.0, "odd_even_verdict": "UNTESTED"})
    assert transit["odd_even_status"].startswith("TEST EDİLEMEDİ")
    assert ml == {"planet_prob": None, "estimated_radius_earth": None}


def test_row_to_inputs_no_detection_has_no_ml():
    assert row_to_inputs({"detected": False})[1] is None
