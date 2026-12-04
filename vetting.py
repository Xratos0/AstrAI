"""Kural tabanlı nihai karar.

Statüyü dil modeli değil bu modül belirler; Gemini kurulu yalnızca bu kararı açıklar.
Sistem tek başına hiçbir sinyali "onaylanmış gezegen" ilan etmez: onay radyal hız veya
istatistiksel doğrulama gibi bağımsız gözlemler gerektirir.
"""

SNR_STRONG = 10.0
MAX_PLANET_RADIUS_EARTH = 30.0   # ~2.7 R_Jüpiter; şişkin sıcak Jüpiterler bile bunun altında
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
