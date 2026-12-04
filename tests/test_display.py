from display import fmt_measure


def test_fmt_measure_missing_is_not_measured():
    assert fmt_measure(None) == "ölçülmedi"
    assert fmt_measure(float("nan")) == "ölçülmedi"
    assert fmt_measure("N/A") == "ölçülmedi"
    assert fmt_measure(3.14159, ".2f", " gün") == "3.14 gün"
