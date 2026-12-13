"""Kural tabanlı nihai karar.

Statüyü dil modeli değil bu modül belirler; Gemini kurulu yalnızca bu kararı açıklar.
Sistem tek başına hiçbir sinyali "onaylanmış gezegen" ilan etmez: onay radyal hız veya
istatistiksel doğrulama gibi bağımsız gözlemler gerektirir.

Tek kaynak `transit_checks`: yapısal Check listesi. `decide()` (Türkçe statü + gerekçeler) ve
`vetting_checks()` (arayüz için dilden bağımsız kayıtlar) bu listeden ve `resolve_status`'tan türetilir.
"""
from astrai.core import legacy
from astrai.core.verdict import Check, CheckResult, Effect, Status, resolve_status
from astrai.transit.checks import (CENTROID_ARCSEC_LIMIT, CENTROID_VERDICTS, DIFF_IMAGE_OFFSET_LIMIT,
                                   ODD_EVEN_SIGMA_LIMIT, SECONDARY_RATIO_LIMIT, SECONDARY_SIGMA_LIMIT)

__all__ = ["decide", "vetting_checks", "transit_checks", "STATUSES", "STATUS_CODES",
           "SNR_STRONG", "MAX_PLANET_RADIUS_EARTH", "KEPLER_YEAR_BAND", "MIN_A_RS",
           "KNOWN_PERIOD_TOLERANCE", "ML_PROB_CAP",
           "_match_known", "_match_known_planet", "_check", "_bound_check"]

SNR_STRONG = 10.0
# Aşağıdaki üç eşik ölçüt yıldızları hariç KOI kataloğunda (2597 onaylı / 4755 FP) bağımsız doğrulandı:
# bölgedeki sinyallerin ≥ %98'i FP, kaybedilen onaylı gezegen ≤ %0.4. a/R* için katalog `koi_dor` ile:
# < 1.5 bölgesinde 455 KOI = 454 FP + 1 onaylı (%99.8 FP; kayıp 1/2597 = %0.04); < 2.0'de 742 FP + 6 onaylı.
# Uyarı: `koi_dor` NASA'nın uydurmasıdır, bizim yoğunluk önselli MCMC tahmincimiz değil; eşiği doğrular, tahmincimizi değil.
MAX_PLANET_RADIUS_EARTH = 25.0   # ~2.2 R_Jüpiter; en şişkin sıcak Jüpiterler (~2 R_J) bunun altında
KEPLER_YEAR_BAND = (330.0, 400.0)  # Kepler'in Güneş yörüngesi 372.5 g: yıllık sistematikler (sıcaklık, odak)
MIN_A_RS = 1.5                   # a/R* < 1.5: yörünge yıldız yüzeyini sıyırır, gezegen gelgitle parçalanır
KNOWN_PERIOD_TOLERANCE = 0.005   # katalog periyoduyla %0.5 eşleşme
ML_PROB_CAP = 50.0               # ML gezegen olasılığı (%) bunun altındaysa aday üst sınırı

STATUSES = tuple(s.tr for s in Status)

# Arayüz için dilden bağımsız statü kodları (STATUSES'in Türkçe metinleri decide() çıktısında kalır)
STATUS_CODES = {s.tr: s.code for s in Status}

_PASS, _FAIL = CheckResult.PASS, CheckResult.FAIL
_UNTESTED, _NA = CheckResult.UNTESTED, CheckResult.NOT_APPLICABLE

# decide() gerekçe sırası (check sırasından farklı): FP → şüphe → yapılamayan testler → aday üst sınırı
_REASON_ORDER = (("odd_even", _FAIL), ("secondary", _FAIL), ("half_period", _FAIL), ("centroid", _FAIL),
                 ("radius", _FAIL), ("kepler_year", _FAIL), ("a_rs", _FAIL),
                 ("centroid", _UNTESTED), ("odd_even", _UNTESTED), ("secondary", _UNTESTED),
                 ("snr", _FAIL), ("ml_prob", _FAIL))
_STRONG_REASON = "Tüm sahte pozitif testleri temiz, SNR yüksek, ML gezegen lehine"


def _match_known_planet(period, known_planets):
    for pl in known_planets or []:
        p_known = pl.get("pl_orbper")
        if p_known and period and abs(period - p_known) / p_known < KNOWN_PERIOD_TOLERANCE:
            return pl
    return None


def _match_known(period, known_planets):
    pl = _match_known_planet(period, known_planets)
    return pl.get("pl_name") if pl else None


def _check(code, result, effect, value=None, threshold=None, unit=None):
    """Eski sözlük biçimli kayıt (geriye dönük uyumluluk için dışa aktarılır)."""
    return {"code": code, "result": result, "effect": effect, "value": value, "threshold": threshold, "unit": unit}


def _bound_check(code, value, threshold, effect, unit, fail):
    """Değer yoksa not_applicable; aksi halde fail koşuluna göre fail/pass (eski sözlük biçimi)."""
    if value is None:
        return _check(code, "not_applicable", effect, None, threshold, unit)
    return _check(code, "fail" if fail else "pass", effect, value, threshold, unit)


def _detected(transit):
    detected = transit.get("detected")
    if detected is None:  # eski/elle hazırlanmış veri: periyot varsa bir tespit kabul edilir
        detected = transit.get("period_days") is not None
    return detected


# Başarısızlık token'ları: yapısal verdict bunlardan biriyse metin ne derse desin kazanır.
_FAIL_TOKENS = {"odd_even": ("EB", "HALF_PERIOD"), "secondary": ("SECONDARY",)}


def _test_untested(transit, test):
    """Tek-çift / ikincil testi yapılamadı mı (temkinli birleştirme kuralı).

    (i) yapısal `<test>_verdict` bir başarısızlık token'ıysa (EB / HALF_PERIOD / SECONDARY) test yapılmış sayılır;
    (ii) aksi halde verdict "UNTESTED" diyorsa YA DA legacy statü metni "TEST EDİLEMEDİ" ile başlıyorsa yapılamadı;
    (iii) aksi halde yapılmış (sonucu verdict, yoksa metin belirler).
    """
    verdict = transit.get(f"{test}_verdict")
    if verdict in _FAIL_TOKENS[test]:
        return False
    return (verdict == "UNTESTED"
            or legacy.check_verdict_from_status(transit.get(f"{test}_status")) == "UNTESTED")


def _centroid_token(transit):
    """Centroid token'ı (None | UNTESTED | SHIFT | OK), temkinli birleştirme kuralıyla.

    Yalnızca CENTROID_VERDICTS içindeki yapısal `centroid_verdict` kabul edilir; tanınmayanı yok sayılır.
    (i) yapısal SHIFT kazanır; (ii) aksi halde yapısal token YA DA legacy metin UNTESTED diyorsa UNTESTED;
    (iii) aksi halde yapısal token, yoksa legacy metin (tanınmayan metin eskisi gibi kayma sayılmaz: OK).
    """
    token = transit.get("centroid_verdict")
    if token not in CENTROID_VERDICTS:
        token = None
    if token == "SHIFT":
        return token
    try:
        text_token = legacy.centroid_verdict_from_status(transit.get("centroid_status"))
    except ValueError:
        text_token = "OK"
    if "UNTESTED" in (token, text_token):
        return "UNTESTED"
    return token if token is not None else text_token


def _bound(code, value, threshold, effect, unit, fail, reason):
    """Değer yoksa not_applicable; aksi halde fail koşuluna göre fail/pass."""
    if value is None:
        return Check(code, _NA, effect, None, threshold, unit)
    return Check(code, _FAIL if fail else _PASS, effect, value, threshold, unit, reason() if fail else None)


def transit_checks(transit, ml, known_planets=None):
    """Tek kaynak: (Check listesi, periyotla eşleşen bilinen gezegen kaydı).

    Sinyal yoksa ([], None). Eşleşen kayıt adsız olabilir: adsız kayıt eşleşme sayılmaz (known_match
    not_applicable kalır) ama decide() bugünkü gibi `matched_planet` alanına adını ("") yazar.
    Her check'in `effect`'i başarısızlıkta statüye etkisidir; untested her zaman cap (resolve_status).
    Fail/untested check'ler decide() gerekçesini `reason_tr`'de taşır.
    """
    if not _detected(transit):
        return [], None

    ml = ml or {}
    mission = transit.get("mission")
    period = transit.get("period_days")
    checks = []

    record = _match_known_planet(period, known_planets)
    name = record.get("pl_name") if record else None
    checks.append(Check("known_match", _PASS if name else _NA, Effect.INFO,
                        float(record["pl_orbper"]) if name else None, KNOWN_PERIOD_TOLERANCE, "fraction",
                        f"Periyot NASA kataloğundaki {name} ile eşleşiyor" if name else None))

    oe_status = transit.get("odd_even_status")
    oe_verdict = transit.get("odd_even_verdict")
    if _test_untested(transit, "odd_even"):
        oe = Check("odd_even", _UNTESTED, Effect.CAP, transit.get("odd_even_sigma"), ODD_EVEN_SIGMA_LIMIT,
                   "sigma", "Tek-çift testi yapılamadı")
    elif oe_verdict is None and oe_status is None:
        oe = Check("odd_even", _NA, Effect.FP, transit.get("odd_even_sigma"), ODD_EVEN_SIGMA_LIMIT, "sigma")
    elif oe_verdict == "EB":
        oe = Check("odd_even", _FAIL, Effect.FP, transit.get("odd_even_sigma"), ODD_EVEN_SIGMA_LIMIT, "sigma",
                   f"Tek-çift derinlik farkı: {oe_status}")
    else:
        oe = Check("odd_even", _PASS, Effect.FP, transit.get("odd_even_sigma"), ODD_EVEN_SIGMA_LIMIT, "sigma")
    checks.append(oe)
    if oe.result in (_UNTESTED, _NA):
        checks.append(Check("half_period", _NA, Effect.CAP))
    elif oe_verdict == "HALF_PERIOD":
        checks.append(Check("half_period", _FAIL, Effect.CAP, reason_tr="Tek-çift testi periyodun yarıya "
                                                                         "düşmüş olabileceğini gösteriyor"))
    else:
        checks.append(Check("half_period", _PASS, Effect.CAP))

    sec_status = transit.get("secondary_status")
    sec_verdict = transit.get("secondary_verdict")
    sec_args = (transit.get("secondary_sigma"), [SECONDARY_SIGMA_LIMIT, SECONDARY_RATIO_LIMIT], "sigma")
    if _test_untested(transit, "secondary"):
        checks.append(Check("secondary", _UNTESTED, Effect.CAP, *sec_args, "İkincil tutulma testi yapılamadı"))
    elif sec_verdict is None and sec_status is None:
        checks.append(Check("secondary", _NA, Effect.FP, *sec_args))
    elif sec_verdict == "SECONDARY":
        checks.append(Check("secondary", _FAIL, Effect.FP, *sec_args, f"İkincil tutulma: {sec_status}"))
    else:
        checks.append(Check("secondary", _PASS, Effect.FP, *sec_args))

    if transit.get("centroid_method") == "difference_image":
        c_value = transit.get("centroid_offset_arcsec")
        c_limit = DIFF_IMAGE_OFFSET_LIMIT.get(mission, DIFF_IMAGE_OFFSET_LIMIT["TESS"])
    else:
        c_value = transit.get("centroid_shift_arcsec")
        c_limit = CENTROID_ARCSEC_LIMIT.get(mission, 2.0)
    token = _centroid_token(transit)
    if token is None:
        checks.append(Check("centroid", _NA, Effect.SUSPECT, c_value, c_limit, "arcsec"))
    elif token == "UNTESTED":
        checks.append(Check("centroid", _UNTESTED, Effect.CAP, c_value, c_limit, "arcsec",
                            "Centroid testi yapılamadı"))
    elif token == "SHIFT":
        checks.append(Check("centroid", _FAIL, Effect.SUSPECT, c_value, c_limit, "arcsec",
                            f"Centroid kayması: {transit.get('centroid_status') or ''}"))
    else:
        checks.append(Check("centroid", _PASS, Effect.SUSPECT, c_value, c_limit, "arcsec"))

    radius = ml.get("estimated_radius_earth")
    checks.append(_bound("radius", radius, MAX_PLANET_RADIUS_EARTH, Effect.SUSPECT, "R_earth",
                         radius is not None and radius > MAX_PLANET_RADIUS_EARTH,
                         lambda: f"Yarıçap {radius} R⊕ gezegen için fazla büyük (yıldız boyutunda eşlik olabilir)"))

    band = list(KEPLER_YEAR_BAND)
    if mission == "Kepler" and period is not None:
        in_band = band[0] < float(period) < band[1]
        checks.append(Check("kepler_year", _FAIL if in_band else _PASS, Effect.SUSPECT, float(period), band, "days",
                            f"Periyot {float(period):.1f} g Kepler'in yörünge yılına (372.5 g) yakın: "
                            f"yıllık alet sistematiği olabilir" if in_band else None))
    else:
        checks.append(Check("kepler_year", _NA, Effect.SUSPECT, None, band, "days"))

    a_rs = transit.get("a_rs")
    checks.append(_bound("a_rs", None if a_rs is None else float(a_rs), MIN_A_RS, Effect.SUSPECT, "ratio",
                         a_rs is not None and float(a_rs) < MIN_A_RS,
                         lambda: f"Uydurulan a/R* = {float(a_rs):.2f} < {MIN_A_RS}: yörünge yıldız yüzeyini "
                                 f"sıyırıyor (temas eden çift yıldız olabilir)"))

    snr = float(transit.get("snr") or 0.0)
    checks.append(Check("snr", _FAIL if snr < SNR_STRONG else _PASS, Effect.CAP, snr, SNR_STRONG, "sigma",
                        f"SNR {snr:.1f} < {SNR_STRONG}" if snr < SNR_STRONG else None))

    prob = ml.get("planet_prob")
    checks.append(_bound("ml_prob", prob, ML_PROB_CAP, Effect.CAP, "percent",
                         prob is not None and prob < ML_PROB_CAP,
                         lambda: f"ML sınıflandırıcı gezegen olasılığı düşük (%{prob:.1f})"))
    return checks, record


def _is_known(checks):
    return any(c.code == "known_match" and c.result is _PASS for c in checks)


def decide(transit, ml, known_planets=None):
    """transit: analyze_target çıktısı, ml: evaluate_exoplanet_signal çıktısı (sinyal yoksa None)."""
    if not _detected(transit):
        return {"status": Status.NO_SIGNAL.tr, "reasons": [transit.get("detection_status", "Anlamlı sinyal yok")],
                "matched_planet": None}

    checks, record = transit_checks(transit, ml, known_planets)
    by_code = {c.code: c for c in checks}
    reasons = [by_code[code].reason_tr for code, result in _REASON_ORDER if by_code[code].result is result]
    known = _is_known(checks)
    status = resolve_status(checks, known)
    if known:
        reasons.insert(0, by_code["known_match"].reason_tr)
    elif status is Status.STRONG_CANDIDATE:
        reasons.append(_STRONG_REASON)
    return {"status": status.tr, "reasons": reasons, "matched_planet": record.get("pl_name") if record else None}


def vetting_checks(transit, ml, known_planets=None):
    """decide() ile aynı Check listesinden dilden bağımsız, yapısal test kayıtları üretir (arayüz için).

    Her kayıt: ölçülen değer, eşik ve sonuç. `effect` bu testin sonucunun statüye etkisidir
    (fail/untested: gerçek etki; pass/not_applicable: başarısız olsaydı doğuracağı etki; known_match: info).
    Statü önceliği decide() ile aynıdır: bilinen > fp > şüphe > aday üst sınırı > kuvvetli.
    """
    if not _detected(transit):
        return {"status_code": Status.NO_SIGNAL.code, "matched_planet": None, "checks": []}

    checks, record = transit_checks(transit, ml, known_planets)
    known = _is_known(checks)
    return {"status_code": resolve_status(checks, known).code,
            "matched_planet": record.get("pl_name") if known else None,
            "checks": [c.to_dict() for c in checks]}
