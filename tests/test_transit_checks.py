"""Vetting kararları yapısal Check listesinden türetilir (astrai.transit.vetting)."""
import vetting

CLEAN = {"detected": True, "mission": "Kepler", "period_days": 3.5, "snr": 40.0, "a_rs": 9.0,
         "odd_even_verdict": "OK", "odd_even_status": "TEMİZ (...)", "odd_even_sigma": 0.4,
         "secondary_verdict": "OK", "secondary_status": "TEMİZ (...)", "secondary_sigma": 0.5,
         "centroid_status": "TEMİZ (...)", "centroid_method": "light_curve", "centroid_shift_arcsec": 0.01}
ML = {"planet_prob": 80.0, "estimated_radius_earth": 2.0}


def test_transit_checks_structured_fields_win():
    # Metin yok, yalnızca yapısal token: eski metin ayrıştırıcı bunu göremez
    t = {**CLEAN, "centroid_verdict": "SHIFT", "centroid_status": None}

    centroid = next(c for c in vetting.vetting_checks(t, ML)["checks"] if c["code"] == "centroid")
    assert centroid["result"] == "fail"
    assert vetting.vetting_checks(t, ML)["status_code"] == "fp_suspect"
    assert vetting.decide(t, ML)["status"] == "SAHTE POZİTİF ŞÜPHESİ"

    from astrai.core.verdict import CheckResult, Status, resolve_status
    from astrai.transit.vetting import transit_checks
    checks, known = transit_checks(t, ML, None)
    assert known is None
    assert next(c for c in checks if c.code == "centroid").result is CheckResult.FAIL
    assert resolve_status(checks, known=False) is Status.FP_SUSPECT


def test_structured_untested_token_caps_without_text():
    t = {**CLEAN, "centroid_verdict": "UNTESTED", "centroid_status": None}
    centroid = next(c for c in vetting.vetting_checks(t, ML)["checks"] if c["code"] == "centroid")
    assert centroid["result"] == "untested" and centroid["effect"] == "cap"
    assert vetting.decide(t, ML) == {"status": "ADAY", "reasons": ["Centroid testi yapılamadı"],
                                     "matched_planet": None}


def test_private_helpers_still_importable_from_root():
    from vetting import _bound_check, _check, _match_known, _match_known_planet  # noqa: F401
    assert _match_known(3.5, [{"pl_name": "X b", "pl_orbper": 3.5}]) == "X b"
