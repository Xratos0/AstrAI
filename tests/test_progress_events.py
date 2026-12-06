"""Hat adım bildirimi (progress), live_slug ve ortak hat çağrısı (run_pipeline) testleri."""
import sys
import types

import numpy as np

import transit_analyzer as ta
from synth import make_lc, with_centroids

SUN = {"teff_k": 5778.0, "radius_srad": 1.0, "mass_smass": 1.0, "logg": 4.44, "is_fallback": False}


def _by_code(events):
    """Olayları ilk görülme sırasına göre {kod: [durumlar]} yapar."""
    out = {}
    for code, state in events:
        out.setdefault(code, []).append(state)
    return out


def test_progress_detected(tmp_path):
    events = []
    lc = with_centroids(make_lc(3.0, 0.01, 3.0), period=3.0)
    res = ta.analyze_segments([lc], "Kepler", "SYN", dict(SUN), fast=True, output_dir=tmp_path,
                              progress=lambda c, s: events.append((c, s)))
    assert res["detected"]
    by = _by_code(events)
    assert list(by) == ["search", "checks", "difference_image", "fit"]
    assert by["search"] == ["start", "done"]
    assert by["checks"] == ["start", "done"]
    assert by["difference_image"] == ["start", "skipped"]  # sağlayıcı yok
    assert by["fit"] == ["start", "done"]


def test_progress_difference_image_provider(tmp_path):
    events = []
    lc = with_centroids(make_lc(3.0, 0.01, 3.0), period=3.0)
    ta.analyze_segments([lc], "Kepler", "SYN", dict(SUN), fast=True, output_dir=tmp_path,
                        centroid_provider=lambda P, t0, d: {"status": "TEST EDİLEMEDİ"},
                        progress=lambda c, s: events.append((c, s)))
    assert _by_code(events)["difference_image"] == ["start", "done"]


def test_progress_no_signal(tmp_path):
    events = []
    t = np.arange(0.0, 360.0, 29.4 / 1440.0)
    import lightkurve as lk
    flat = lk.LightCurve(time=t, flux=1.0 + np.random.default_rng(1).normal(0, 1e-4, t.size),
                         flux_err=np.full_like(t, 1e-4))
    res = ta.analyze_segments([flat], "Kepler", "SYN", dict(SUN), fast=True, output_dir=tmp_path,
                              progress=lambda c, s: events.append((c, s)))
    assert not res["detected"]
    assert events == [("search", "start"), ("search", "done"), ("checks", "skipped"),
                      ("difference_image", "skipped"), ("fit", "skipped")]


def test_progress_default_none_unchanged(tmp_path):
    lc = with_centroids(make_lc(3.0, 0.01, 3.0), period=3.0)
    res = ta.analyze_segments([lc], "Kepler", "SYN", dict(SUN), fast=True, output_dir=tmp_path)
    assert res["detected"] and "period_days" in res


def test_progress_callback_exception_never_breaks(tmp_path):
    def boom(code, state):
        raise RuntimeError("bildirim patladı")

    lc = with_centroids(make_lc(3.0, 0.01, 3.0), period=3.0)
    res = ta.analyze_segments([lc], "Kepler", "SYN", dict(SUN), fast=True, output_dir=tmp_path, progress=boom)
    assert res["detected"]


def test_analyze_target_reports_download(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    lc = with_centroids(make_lc(3.0, 0.01, 3.0), period=3.0)
    monkeypatch.setattr(ta, "fetch_light_curves", lambda target: ([lc], "Kepler"))
    monkeypatch.setattr(ta, "fetch_tpf", lambda target, mission: None)
    monkeypatch.setattr(ta, "load_tpf_cubes", lambda target, mission, **kw: [])
    events = []
    ta.analyze_target("SYN-HJ", stellar_data=dict(SUN), fast=True, progress=lambda c, s: events.append((c, s)))
    assert events[:2] == [("download", "start"), ("download", "done")]
    assert events[2] == ("search", "start")


def test_live_slug():
    from target_names import live_slug
    assert live_slug("kepler 5") == "live-kepler-5"
    assert live_slug("KIC 8191672") == "live-kic-8191672"
    assert live_slug("TOI-700 d") == "live-toi-700-d"


def test_catalog_engine_still_exports_normalize():
    import catalog_engine
    from target_names import normalize_target_name
    assert catalog_engine.normalize_target_name is normalize_target_name


def _install_fakes(monkeypatch, detected):
    transit = {"detected": detected, "output_dir": "out"}

    def fake_analyze_target(name, stellar_data=None, progress=None, **kw):
        assert name == "Kepler-5"
        for code in ("download", "search"):
            progress(code, "start"); progress(code, "done")
        return transit

    mods = {
        "catalog_engine": {"get_stellar_parameters": lambda n: {"known_planets": []}},
        "transit_analyzer": {"analyze_target": fake_analyze_target},
        "ml_validator": {"evaluate_exoplanet_signal": lambda t, s, output_dir=None: {"decision": "x"}},
        "vetting": {"decide": lambda t, ml, known_planets=None: {"status_code": "candidate"}},
        "paper_generator": {"generate_pdf_report": lambda *a, **k: ("n.pdf", "n.tex")},
    }
    for name, attrs in mods.items():
        real = sys.modules.get(name)
        fake = types.ModuleType(name)
        if real is not None:
            fake.__dict__.update({k: v for k, v in real.__dict__.items() if not k.startswith("__")})
        fake.__dict__.update(attrs)
        monkeypatch.setitem(sys.modules, name, fake)
    return transit


def test_run_pipeline_reports_star_classify_note(monkeypatch):
    from api.pipeline_run import run_pipeline
    _install_fakes(monkeypatch, True)
    events = []
    out = run_pipeline("kepler 5", progress=lambda c, s: events.append((c, s)))
    assert out[4:] == ("n.pdf", "n.tex") and out[3] == {"status_code": "candidate"}
    assert events == [("star", "start"), ("star", "done"), ("download", "start"), ("download", "done"),
                      ("search", "start"), ("search", "done"), ("classify", "start"), ("classify", "done"),
                      ("note", "start"), ("note", "done")]


def test_run_pipeline_no_signal_skips_classify_note(monkeypatch):
    from api.pipeline_run import run_pipeline
    _install_fakes(monkeypatch, False)
    events = []
    out = run_pipeline("kepler 5", progress=lambda c, s: events.append((c, s)))
    assert out[2:] == (None, None, None, None)
    assert events[-2:] == [("classify", "skipped"), ("note", "skipped")]


def test_run_pipeline_works_without_progress(monkeypatch):
    from api.pipeline_run import run_pipeline
    _install_fakes(monkeypatch, True)
    monkeypatch.setitem(sys.modules, "transit_analyzer", types.SimpleNamespace(
        analyze_target=lambda name, stellar_data=None, progress=None: {"detected": True, "output_dir": "o"}))
    assert run_pipeline("kepler 5")[0]["detected"]
