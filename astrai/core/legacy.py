"""Türkçe statü metni ayrıştırma: yalnızca burada. Eski JSONL satırları metin taşır, token taşımaz."""

_UNTESTED = "TEST EDİLEMEDİ"
_SHIFT = "ŞÜPHELİ"
_OK = "TEMİZ"


def centroid_verdict_from_status(status):
    """Centroid statü metninden token: None -> None; UNTESTED | SHIFT | OK; bilinmeyen metin ValueError."""
    if status is None:
        return None
    text = str(status)
    if text.startswith(_UNTESTED):
        return "UNTESTED"
    if text.startswith(_SHIFT):
        return "SHIFT"
    if text.startswith(_OK):
        return "OK"
    raise ValueError(f"Tanınmayan centroid statü metni: {text[:60]!r}")


def check_verdict_from_status(status):
    """Tek-çift / ikincil testi için yalnızca UNTESTED tespiti: UNTESTED | TESTED; None -> None."""
    if status is None:
        return None
    return "UNTESTED" if str(status).startswith(_UNTESTED) else "TESTED"
