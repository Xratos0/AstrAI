"""Gerçek analiz hattı tek yerde: build_demo ve canlı mod aynı çağrıyı kullanır."""
import subprocess
from datetime import datetime, timezone
from pathlib import Path


def code_commit():
    """Çalışan kodun kısa git özeti; git yoksa None."""
    try:
        r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                           cwd=Path(__file__).resolve().parent.parent, timeout=10)
        return r.stdout.strip() or None if r.returncode == 0 else None
    except Exception:
        return None


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def run_pipeline(query, progress=None):
    """Gerçek hat; app.run_astrai_pipeline ile aynı sıra, Gradio'suz. LLM burada çağrılmaz.

    progress: callable(kod, durum) ya da None. Kodlar: star, download, search, checks,
    difference_image, fit, classify, note; durum start/done/skipped. Bildirim hatası hattı bozmaz."""
    # Ağır modüller tembel içe aktarılır (birim testler hızlı ve ağsız kalsın)
    from catalog_engine import get_stellar_parameters
    from target_names import normalize_target_name
    from transit_analyzer import analyze_target
    from ml_validator import evaluate_exoplanet_signal
    from vetting import decide
    from paper_generator import generate_pdf_report

    def emit(code, state):
        if progress is None:
            return
        try:
            progress(code, state)
        except Exception:
            pass

    clean_target = normalize_target_name(query)  # app.py ile aynı ad temizliği
    emit("star", "start")
    stellar = get_stellar_parameters(clean_target)
    emit("star", "done")
    transit = analyze_target(clean_target, stellar_data=stellar, progress=progress)
    if not transit.get("detected", True):
        emit("classify", "skipped")
        emit("note", "skipped")
        return transit, stellar, None, None, None, None
    emit("classify", "start")
    ml = evaluate_exoplanet_signal(transit, stellar, output_dir=transit["output_dir"])
    verdict = decide(transit, ml, known_planets=stellar.get("known_planets"))
    emit("classify", "done")
    emit("note", "start")
    pdf, tex = generate_pdf_report(clean_target, transit, stellar, ml, transit["output_dir"], verdict=verdict)
    emit("note", "done")
    return transit, stellar, ml, verdict, pdf, tex
