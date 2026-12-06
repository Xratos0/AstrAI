"""Hedef adı yardımcıları; ağır bağımlılığı olmayan küçük modül (API ve hat ortak kullanır)."""
import re


def normalize_target_name(name):
    if not name:
        return ""
    clean = str(name).strip()
    # "kepler 10" -> "Kepler-10", "wasp 12" -> "WASP-12", "koi 72" -> "KOI-72", "toi 700" -> "TOI-700"
    clean = re.sub(
        r'^(kepler|wasp|koi|toi|tic|k2|hat-p|hd|gj)\s*[-_ ]\s*(\d+)(.*)$',
        lambda m: f"{m.group(1).title() if m.group(1).lower() == 'kepler' else m.group(1).upper()}-{m.group(2)}{m.group(3)}",
        clean,
        flags=re.IGNORECASE
    )
    return clean


def live_slug(name):
    """Canlı analiz paketinin dizin adı: "kepler 5" -> "live-kepler-5"."""
    return "live-" + re.sub(r"[^a-z0-9]+", "-", normalize_target_name(name).lower()).strip("-")
