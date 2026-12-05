"""Kural tabanlı nihai karar.

Statüyü dil modeli değil bu modül belirler; Gemini kurulu yalnızca bu kararı açıklar.
Sistem tek başına hiçbir sinyali "onaylanmış gezegen" ilan etmez: onay radyal hız veya
istatistiksel doğrulama gibi bağımsız gözlemler gerektirir.
"""

SNR_STRONG = 10.0
# Aşağıdaki üç eşik ölçüt yıldızları hariç KOI kataloğunda (2597 onaylı / 4755 FP) bağımsız doğrulandı:
# bölgedeki sinyallerin ≥ %98'i FP, kaybedilen onaylı gezegen ≤ %0.4. a/R* için katalog `koi_dor` ile:
# < 1.5 bölgesinde 455 KOI = 454 FP + 1 onaylı (%99.8 FP; kayıp 1/2597 = %0.04); < 2.0'de 742 FP + 6 onaylı.
# Uyarı: `koi_dor` NASA'nın uydurmasıdır, bizim yoğunluk önselli MCMC tahmincimiz değil; eşiği doğrular, tahmincimizi değil.
MAX_PLANET_RADIUS_EARTH = 25.0   # ~2.2 R_Jüpiter; en şişkin sıcak Jüpiterler (~2 R_J) bunun altında
KEPLER_YEAR_BAND = (330.0, 400.0)  # Kepler'in Güneş yörüngesi 372.5 g: yıllık sistematikler (sıcaklık, odak)
MIN_A_RS = 1.5                   # a/R* < 1.5: yörünge yıldız yüzeyini sıyırır, gezegen gelgitle parçalanır
KNOWN_PERIOD_TOLERANCE = 0.005   # katalog periyoduyla %0.5 eşleşme

STATUSES = ("SİNYAL YOK", "SAHTE POZİTİF", "SAHTE POZİTİF ŞÜPHESİ", "ADAY", "KUVVETLİ ADAY", "BİLİNEN GEZEGEN")


def _match_known(period, known_planets):
    for pl in known_planets or []:
        p_known = pl.get("pl_orbper")
        if p_known and period and abs(period - p_known) / p_known < KNOWN_PERIOD_TOLERANCE:
            return pl.get("pl_name")
    return None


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
    if prob is not None and prob < 50.0:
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
