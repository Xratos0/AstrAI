from ml_validator import evaluate_exoplanet_signal

STAR = {"radius_srad": 1.065, "teff_k": 5627.0, "logg": 4.34, "mass_smass": 0.91}


def test_ml_label_never_claims_confirmation():
    for snr in (5.0, 42.5, 300.0):
        res = evaluate_exoplanet_signal({"period_days": 0.8373, "transit_depth_percent": 0.0152,
                                         "rp_rs_ratio": 0.0125, "transit_duration_hours": 1.92, "snr": snr}, STAR)
        assert "ONAY" not in res["decision"].upper()
        assert "CONFIRMED" not in res["decision"].upper()
        assert "LEHİNE" in res["decision"]


def _tdata(snr):
    return {"period_days": 0.8373, "transit_depth_percent": 0.0152,
            "rp_rs_ratio": 0.0125, "transit_duration_hours": 1.92, "snr": snr}


def test_ml_validator_physical_ignores_snr():
    a = evaluate_exoplanet_signal(_tdata(5.0), STAR)
    b = evaluate_exoplanet_signal(_tdata(500.0), STAR)
    assert a["planet_prob"] == b["planet_prob"]


def test_ml_validator_legacy_available():
    res = evaluate_exoplanet_signal(_tdata(42.5), STAR, model="legacy")
    assert "LEHİNE" in res["decision"]
    assert 0.0 <= res["planet_prob"] <= 100.0
