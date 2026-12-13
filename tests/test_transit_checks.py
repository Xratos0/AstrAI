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


# --- Temkinli birleştirme: başarısızlık token'ı (EB/HALF_PERIOD/SECONDARY/SHIFT) kazanır; aksi halde token
# YA DA metin "yapılamadı" diyorsa untested; aksi halde yapısal verdict, yoksa metin karar verir ---

def _drop(d, key):
    d = dict(d)
    d.pop(key)
    return d


def _checks(t):
    return {c["code"]: c for c in vetting.vetting_checks(t, ML)["checks"]}


def test_verdict_only_untested_odd_even_caps():
    """Metinsiz `odd_even_verdict="UNTESTED"` (benchmark JSONL biçimi): yapısal token yapılamadı sayılır."""
    t = {**_drop(CLEAN, "odd_even_status"), "odd_even_verdict": "UNTESTED"}
    assert vetting.decide(t, ML) == {"status": "ADAY", "reasons": ["Tek-çift testi yapılamadı"],
                                     "matched_planet": None}
    checks = _checks(t)
    assert (checks["odd_even"]["result"], checks["odd_even"]["effect"]) == ("untested", "cap")
    assert checks["half_period"]["result"] == "not_applicable"
    assert vetting.vetting_checks(t, ML)["status_code"] == "candidate"


def test_verdict_only_untested_secondary_caps():
    """Metinsiz `secondary_verdict="UNTESTED"`: yapısal token yapılamadı sayılır."""
    t = {**_drop(CLEAN, "secondary_status"), "secondary_verdict": "UNTESTED"}
    assert vetting.decide(t, ML) == {"status": "ADAY", "reasons": ["İkincil tutulma testi yapılamadı"],
                                     "matched_planet": None}
    checks = _checks(t)
    assert (checks["secondary"]["result"], checks["secondary"]["effect"]) == ("untested", "cap")
    assert checks["half_period"]["result"] == "pass"
    assert vetting.vetting_checks(t, ML)["status_code"] == "candidate"


def test_eb_verdict_wins_over_untested_text():
    """Çelişkili çift: EB verdict + "TEST EDİLEMEDİ" metni → verdict kazanır, iki çıktı da SAHTE POZİTİF."""
    t = {**CLEAN, "odd_even_verdict": "EB", "odd_even_status": "TEST EDİLEMEDİ (...)"}
    assert vetting.decide(t, ML) == {"status": "SAHTE POZİTİF",
                                     "reasons": ["Tek-çift derinlik farkı: TEST EDİLEMEDİ (...)"],
                                     "matched_planet": None}
    assert _checks(t)["odd_even"]["result"] == "fail"
    assert vetting.vetting_checks(t, ML)["status_code"] == "false_positive"


def test_secondary_verdict_wins_over_untested_text():
    """Çelişkili çift: SECONDARY verdict + "TEST EDİLEMEDİ" metni → verdict kazanır, iki çıktı da SAHTE POZİTİF."""
    t = {**CLEAN, "secondary_verdict": "SECONDARY", "secondary_status": "TEST EDİLEMEDİ (...)"}
    assert vetting.decide(t, ML) == {"status": "SAHTE POZİTİF",
                                     "reasons": ["İkincil tutulma: TEST EDİLEMEDİ (...)"],
                                     "matched_planet": None}
    assert _checks(t)["secondary"]["result"] == "fail"
    assert vetting.vetting_checks(t, ML)["status_code"] == "false_positive"


def test_centroid_ok_verdict_wins_over_shift_text():
    """Çelişkili çift: centroid_verdict="OK" + "ŞÜPHELİ" metni → centroid pass, centroid gerekçesi yok."""
    t = {**CLEAN, "centroid_verdict": "OK", "centroid_status": "ŞÜPHELİ (Kayma ...)"}
    assert _checks(t)["centroid"]["result"] == "pass"
    out = vetting.decide(t, ML)
    assert out["status"] == "KUVVETLİ ADAY"
    assert not any(r.startswith("Centroid") for r in out["reasons"])
    assert vetting.vetting_checks(t, ML)["status_code"] == "strong_candidate"


# --- Temkinli birleştirme: OK verdict + "TEST EDİLEMEDİ" metni yapılamadı sayılır (refactor öncesiyle aynı) ---

def test_ok_verdict_with_untested_text_odd_even_caps():
    t = {**CLEAN, "odd_even_verdict": "OK", "odd_even_status": "TEST EDİLEMEDİ (...)"}
    assert vetting.decide(t, ML) == {"status": "ADAY", "reasons": ["Tek-çift testi yapılamadı"],
                                     "matched_planet": None}
    checks = _checks(t)
    assert (checks["odd_even"]["result"], checks["odd_even"]["effect"]) == ("untested", "cap")
    assert checks["half_period"]["result"] == "not_applicable"
    assert vetting.vetting_checks(t, ML)["status_code"] == "candidate"


def test_ok_verdict_with_untested_text_secondary_caps():
    t = {**CLEAN, "secondary_verdict": "OK", "secondary_status": "TEST EDİLEMEDİ (...)"}
    assert vetting.decide(t, ML) == {"status": "ADAY", "reasons": ["İkincil tutulma testi yapılamadı"],
                                     "matched_planet": None}
    checks = _checks(t)
    assert (checks["secondary"]["result"], checks["secondary"]["effect"]) == ("untested", "cap")
    assert vetting.vetting_checks(t, ML)["status_code"] == "candidate"


def test_ok_verdict_with_untested_text_centroid_caps():
    t = {**CLEAN, "centroid_verdict": "OK", "centroid_status": "TEST EDİLEMEDİ (...)"}
    assert vetting.decide(t, ML) == {"status": "ADAY", "reasons": ["Centroid testi yapılamadı"],
                                     "matched_planet": None}
    checks = _checks(t)
    assert (checks["centroid"]["result"], checks["centroid"]["effect"]) == ("untested", "cap")
    assert vetting.vetting_checks(t, ML)["status_code"] == "candidate"


def test_half_period_verdict_wins_over_untested_text():
    """HALF_PERIOD başarısızlık token'ı: kazanır. Statü refactor öncesiyle aynı (ADAY / candidate); eski decide()
    ayrıca "Tek-çift testi yapılamadı" gerekçesini de ekliyordu, EB/SECONDARY'deki gibi bu gerekçe artık yok."""
    t = {**CLEAN, "odd_even_verdict": "HALF_PERIOD", "odd_even_status": "TEST EDİLEMEDİ (...)"}
    assert vetting.decide(t, ML) == {"status": "ADAY",
                                     "reasons": ["Tek-çift testi periyodun yarıya düşmüş olabileceğini gösteriyor"],
                                     "matched_planet": None}
    checks = _checks(t)
    assert checks["odd_even"]["result"] == "pass"
    assert (checks["half_period"]["result"], checks["half_period"]["effect"]) == ("fail", "cap")
    assert vetting.vetting_checks(t, ML)["status_code"] == "candidate"


def test_unknown_odd_even_verdict_with_untested_text_caps():
    t = {**CLEAN, "odd_even_verdict": "garbage", "odd_even_status": "TEST EDİLEMEDİ (...)"}
    assert vetting.decide(t, ML)["reasons"] == ["Tek-çift testi yapılamadı"]


# --- Tanınmayan yapısal centroid token'ı yok sayılır, legacy metne düşülür ---

def test_lowercase_centroid_token_with_shift_text_is_suspect():
    t = {**CLEAN, "centroid_verdict": "shift", "centroid_status": "ŞÜPHELİ (x)"}
    assert _checks(t)["centroid"]["result"] == "fail"
    assert vetting.decide(t, ML) == {"status": "SAHTE POZİTİF ŞÜPHESİ", "reasons": ["Centroid kayması: ŞÜPHELİ (x)"],
                                     "matched_planet": None}
    assert vetting.vetting_checks(t, ML)["status_code"] == "fp_suspect"


def test_unknown_centroid_token_with_shift_text_is_suspect():
    t = {**CLEAN, "centroid_verdict": "BILINMEYEN", "centroid_status": "ŞÜPHELİ (x)"}
    assert vetting.decide(t, ML)["status"] == "SAHTE POZİTİF ŞÜPHESİ"


def test_unknown_centroid_token_with_none_text_is_not_applicable():
    t = {**CLEAN, "centroid_verdict": "shift", "centroid_status": None}
    assert _checks(t)["centroid"]["result"] == "not_applicable"
    assert vetting.decide(t, ML)["status"] == "KUVVETLİ ADAY"


def test_shift_token_without_text_reason_has_no_none():
    t = {**CLEAN, "centroid_verdict": "SHIFT", "centroid_status": None}
    assert vetting.decide(t, ML)["reasons"] == ["Centroid kayması: "]
