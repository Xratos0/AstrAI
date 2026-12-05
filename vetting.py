"""Kural tabanlı nihai karar.

Statüyü dil modeli değil bu modül belirler; Gemini kurulu yalnızca bu kararı açıklar.
Sistem tek başına hiçbir sinyali "onaylanmış gezegen" ilan etmez: onay radyal hız veya
istatistiksel doğrulama gibi bağımsız gözlemler gerektirir.
"""
from transit_analyzer import (CENTROID_ARCSEC_LIMIT, DIFF_IMAGE_OFFSET_LIMIT, ODD_EVEN_SIGMA_LIMIT,
                              SECONDARY_RATIO_LIMIT, SECONDARY_SIGMA_LIMIT, UNTESTED)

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

STATUSES = ("SİNYAL YOK", "SAHTE POZİTİF", "SAHTE POZİTİF ŞÜPHESİ", "ADAY", "KUVVETLİ ADAY", "BİLİNEN GEZEGEN")

# Arayüz için dilden bağımsız statü kodları (STATUSES'in Türkçe metinleri decide() çıktısında kalır)
STATUS_CODES = {"SİNYAL YOK": "no_signal", "SAHTE POZİTİF": "false_positive",
                "SAHTE POZİTİF ŞÜPHESİ": "fp_suspect", "ADAY": "candidate",
                "KUVVETLİ ADAY": "strong_candidate", "BİLİNEN GEZEGEN": "known_planet"}


def _match_known_planet(period, known_planets):
    for pl in known_planets or []:
        p_known = pl.get("pl_orbper")
        if p_known and period and abs(period - p_known) / p_known < KNOWN_PERIOD_TOLERANCE:
            return pl
    return None


def _match_known(period, known_planets):
    pl = _match_known_planet(period, known_planets)
    return pl.get("pl_name") if pl else None


def decide(transit, ml, known_planets=None):
    """transit: analyze_target çıktısı, ml: evaluate_exoplanet_signal çıktısı (sinyal yoksa None)."""
    detected = transit.get("detected")
    if detected is None:  # eski/elle hazırlanmış veri: periyot varsa bir tespit kabul edilir
        detected = transit.get("period_days") is not None
    if not detected:
        return {"status": "SİNYAL YOK", "reasons": [transit.get("detection_status", "Anlamlı sinyal yok")],
                "matched_planet": None}

    ml = ml or {}
    reasons, false_positive, suspect, capped = [], False, False, False

    if transit.get("odd_even_verdict") == "EB":
        false_positive = True
        reasons.append(f"Tek-çift derinlik farkı: {transit.get('odd_even_status')}")
    if transit.get("secondary_verdict") == "SECONDARY":
        false_positive = True
        reasons.append(f"İkincil tutulma: {transit.get('secondary_status')}")
    if transit.get("odd_even_verdict") == "HALF_PERIOD":
        capped = True
        reasons.append("Tek-çift testi periyodun yarıya düşmüş olabileceğini gösteriyor")

    centroid = str(transit.get("centroid_status", ""))
    if centroid.startswith("ŞÜPHELİ"):
        suspect = True
        reasons.append(f"Centroid kayması: {centroid}")

    radius = ml.get("estimated_radius_earth")
    if radius is not None and radius > MAX_PLANET_RADIUS_EARTH:
        suspect = True
        reasons.append(f"Yarıçap {radius} R⊕ gezegen için fazla büyük (yıldız boyutunda eşlik olabilir)")

    period = transit.get("period_days")
    if (transit.get("mission") == "Kepler" and period is not None
            and KEPLER_YEAR_BAND[0] < float(period) < KEPLER_YEAR_BAND[1]):
        suspect = True
        reasons.append(f"Periyot {float(period):.1f} g Kepler'in yörünge yılına (372.5 g) yakın: "
                       f"yıllık alet sistematiği olabilir")

    a_rs = transit.get("a_rs")
    if a_rs is not None and float(a_rs) < MIN_A_RS:
        suspect = True
        reasons.append(f"Uydurulan a/R* = {float(a_rs):.2f} < {MIN_A_RS}: yörünge yıldız yüzeyini sıyırıyor "
                       f"(temas eden çift yıldız olabilir)")

    for key, name in (("centroid_status", "Centroid"), ("odd_even_status", "Tek-çift"),
                      ("secondary_status", "İkincil tutulma")):
        if str(transit.get(key, "")).startswith("TEST EDİLEMEDİ"):
            capped = True
            reasons.append(f"{name} testi yapılamadı")

    snr = float(transit.get("snr") or 0.0)
    if snr < SNR_STRONG:
        capped = True
        reasons.append(f"SNR {snr:.1f} < {SNR_STRONG}")

    prob = ml.get("planet_prob")
    if prob is not None and prob < ML_PROB_CAP:
        capped = True
        reasons.append(f"ML sınıflandırıcı gezegen olasılığı düşük (%{prob:.1f})")

    matched = _match_known(transit.get("period_days"), known_planets)
    if matched:
        status = "BİLİNEN GEZEGEN"
        reasons.insert(0, f"Periyot NASA kataloğundaki {matched} ile eşleşiyor")
    elif false_positive:
        status = "SAHTE POZİTİF"
    elif suspect:
        status = "SAHTE POZİTİF ŞÜPHESİ"
    elif capped:
        status = "ADAY"
    else:
        status = "KUVVETLİ ADAY"
        reasons.append("Tüm sahte pozitif testleri temiz, SNR yüksek, ML gezegen lehine")
    return {"status": status, "reasons": reasons, "matched_planet": matched}


def _check(code, result, effect, value=None, threshold=None, unit=None):
    return {"code": code, "result": result, "effect": effect, "value": value, "threshold": threshold, "unit": unit}


def _bound_check(code, value, threshold, effect, unit, fail):
    """Değer yoksa not_applicable; aksi halde fail koşuluna göre fail/pass."""
    if value is None:
        return _check(code, "not_applicable", effect, None, threshold, unit)
    return _check(code, "fail" if fail else "pass", effect, value, threshold, unit)


def vetting_checks(transit, ml, known_planets=None):
    """decide() ile aynı kurallardan dilden bağımsız, yapısal test kayıtları üretir (arayüz için).

    Her kayıt: ölçülen değer, eşik ve sonuç. `effect` bu testin sonucunun statüye etkisidir
    (fail/untested: gerçek etki; pass/not_applicable: başarısız olsaydı doğuracağı etki; known_match: info).
    Statü önceliği decide() ile aynıdır: bilinen > fp > şüphe > aday üst sınırı > kuvvetli.
    """
    detected = transit.get("detected")
    if detected is None:
        detected = transit.get("period_days") is not None
    if not detected:
        return {"status_code": STATUS_CODES["SİNYAL YOK"], "matched_planet": None, "checks": []}

    ml = ml or {}
    mission = transit.get("mission")
    period = transit.get("period_days")
    checks = []

    known = _match_known_planet(period, known_planets)
    if known and not known.get("pl_name"):  # decide() eşleşmeyi addan okur: adsız kayıt eşleşme sayılmaz
        known = None
    checks.append(_check("known_match", "pass" if known else "not_applicable", "info",
                         float(known["pl_orbper"]) if known else None, KNOWN_PERIOD_TOLERANCE, "fraction"))

    oe_untested = str(transit.get("odd_even_status", "")).startswith(UNTESTED)
    oe_verdict = transit.get("odd_even_verdict")
    if oe_untested:
        oe_result = "untested"
    elif oe_verdict is None and transit.get("odd_even_status") is None:
        oe_result = "not_applicable"
    else:
        oe_result = "fail" if oe_verdict == "EB" else "pass"
    checks.append(_check("odd_even", oe_result, "cap" if oe_result == "untested" else "fp",
                         transit.get("odd_even_sigma"), ODD_EVEN_SIGMA_LIMIT, "sigma"))
    hp_result = ("not_applicable" if oe_result in ("untested", "not_applicable")
                 else "fail" if oe_verdict == "HALF_PERIOD" else "pass")
    checks.append(_check("half_period", hp_result, "cap"))

    if str(transit.get("secondary_status", "")).startswith(UNTESTED):
        sec_result = "untested"
    elif transit.get("secondary_verdict") is None and transit.get("secondary_status") is None:
        sec_result = "not_applicable"
    else:
        sec_result = "fail" if transit.get("secondary_verdict") == "SECONDARY" else "pass"
    checks.append(_check("secondary", sec_result, "cap" if sec_result == "untested" else "fp",
                         transit.get("secondary_sigma"), [SECONDARY_SIGMA_LIMIT, SECONDARY_RATIO_LIMIT], "sigma"))

    centroid = transit.get("centroid_status")
    if transit.get("centroid_method") == "difference_image":
        c_value = transit.get("centroid_offset_arcsec")
        c_limit = DIFF_IMAGE_OFFSET_LIMIT.get(mission, DIFF_IMAGE_OFFSET_LIMIT["TESS"])
    else:
        c_value = transit.get("centroid_shift_arcsec")
        c_limit = CENTROID_ARCSEC_LIMIT.get(mission, 2.0)
    if centroid is None:
        c_result = "not_applicable"
    elif str(centroid).startswith(UNTESTED):
        c_result = "untested"
    else:
        c_result = "fail" if str(centroid).startswith("ŞÜPHELİ") else "pass"
    checks.append(_check("centroid", c_result, "cap" if c_result == "untested" else "suspect",
                         c_value, c_limit, "arcsec"))

    radius = ml.get("estimated_radius_earth")
    checks.append(_bound_check("radius", radius, MAX_PLANET_RADIUS_EARTH, "suspect", "R_earth",
                               radius is not None and radius > MAX_PLANET_RADIUS_EARTH))

    band = list(KEPLER_YEAR_BAND)
    if mission == "Kepler" and period is not None:
        checks.append(_check("kepler_year", "fail" if band[0] < float(period) < band[1] else "pass",
                             "suspect", float(period), band, "days"))
    else:
        checks.append(_check("kepler_year", "not_applicable", "suspect", None, band, "days"))

    a_rs = transit.get("a_rs")
    checks.append(_bound_check("a_rs", None if a_rs is None else float(a_rs), MIN_A_RS, "suspect", "ratio",
                               a_rs is not None and float(a_rs) < MIN_A_RS))

    snr = float(transit.get("snr") or 0.0)
    checks.append(_check("snr", "fail" if snr < SNR_STRONG else "pass", "cap", snr, SNR_STRONG, "sigma"))

    prob = ml.get("planet_prob")
    checks.append(_bound_check("ml_prob", prob, ML_PROB_CAP, "cap", "percent",
                               prob is not None and prob < ML_PROB_CAP))

    # fail ya da untested bir testin etkisi statüyü belirler (untested her zaman cap)
    effects = {c["effect"] for c in checks if c["result"] == "fail" or c["result"] == "untested"}
    if known:
        status = "BİLİNEN GEZEGEN"
    elif "fp" in effects:
        status = "SAHTE POZİTİF"
    elif "suspect" in effects:
        status = "SAHTE POZİTİF ŞÜPHESİ"
    elif "cap" in effects:
        status = "ADAY"
    else:
        status = "KUVVETLİ ADAY"
    return {"status_code": STATUS_CODES[status], "matched_planet": known.get("pl_name") if known else None,
            "checks": checks}
