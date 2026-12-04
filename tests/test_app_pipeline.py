import app


def _boom(*a, **k):
    raise AssertionError("sinyal yokken bu adım çağrılmamalı")


def test_pipeline_skips_ml_and_llm_when_no_signal(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(app, "get_stellar_parameters", lambda t: {"teff_k": 5778, "radius_srad": 1.0})
    monkeypatch.setattr(app, "analyze_target", lambda t, stellar_data=None: {
        "target": "SYN-Noise", "mission": "Kepler", "detected": False,
        "detection_status": "SİNYAL YOK (en güçlü aday SNR 4.0 < 7.1)",
        "plot_path": str(tmp_path / "p.png"), "output_dir": str(tmp_path)})
    monkeypatch.setattr(app, "evaluate_exoplanet_signal", _boom)
    monkeypatch.setattr(app, "generate_astrophysics_report", _boom)
    monkeypatch.setattr(app, "generate_pdf_report", _boom)

    outputs = app.run_astrai_pipeline("SYN-Noise", force_refresh=True)

    assert "SİNYAL YOK" in outputs[-1]
    assert "SİSTEM HATASI" not in outputs[-1]


def test_pipeline_uses_rule_based_verdict_everywhere(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    star = {"teff_k": 5778, "radius_srad": 1.0, "known_planets": [{"pl_name": "SYN b", "pl_orbper": 3.0}]}
    transit = {"target": "SYN", "mission": "Kepler", "detected": True, "period_days": 3.0, "snr": 50.0,
               "transit_depth_percent": 1.0, "transit_duration_hours": 3.0, "centroid_status": "TEMİZ (x)",
               "odd_even_status": "TEMİZ (x)", "odd_even_verdict": "OK", "secondary_status": "TEMİZ (x)",
               "secondary_verdict": "OK", "additional_signals": [], "plot_path": "p.png", "corner_path": None,
               "output_dir": str(tmp_path)}
    seen = {}
    monkeypatch.setattr(app, "get_stellar_parameters", lambda t: star)
    monkeypatch.setattr(app, "analyze_target", lambda t, stellar_data=None: dict(transit))
    monkeypatch.setattr(app, "evaluate_exoplanet_signal", lambda *a, **k: {
        "decision": "GEZEGEN LEHİNE (ML)", "planet_prob": 90.0, "estimated_radius_earth": 11.0})

    def fake_report(td, ml_results=None, stellar_data=None, verdict=None):
        seen["report"] = verdict
        return "rapor"

    def fake_pdf(name, td, sd, ml, out, verdict=None):
        seen["pdf"] = verdict
        return str(tmp_path / "x.pdf"), str(tmp_path / "x.tex")

    monkeypatch.setattr(app, "generate_astrophysics_report", fake_report)
    monkeypatch.setattr(app, "generate_pdf_report", fake_pdf)
    monkeypatch.setattr(app, "create_interactive_transit_plot", lambda td: None)
    monkeypatch.setattr(app, "create_3d_orbit_viewer", lambda td, sd: None)

    outputs = app.run_astrai_pipeline("SYN", force_refresh=True)

    assert seen["report"]["status"] == "BİLİNEN GEZEGEN"
    assert seen["pdf"]["status"] == "BİLİNEN GEZEGEN"
    assert "BİLİNEN GEZEGEN" in outputs[0]      # KPI paneli
    assert "BİLİNEN GEZEGEN" in outputs[-1]     # rapor metni
    assert "ONAYLI" not in outputs[0]


def test_old_format_cache_is_ignored_and_target_reanalyzed(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    d = tmp_path / "observations" / "Kepler-7"
    d.mkdir(parents=True)
    for name in ("transit_plot.png", "corner_plot.png", "full_report.md", "AstrAI_Research_Note.pdf"):
        (d / name).write_text("eski", encoding="utf-8")
    # Eski biçim: şema sürümü ve karar yok, periyot yanlış (P/2)
    (d / "cached_session.json").write_text(
        '{"transit_data": {"period_days": 2.44292}, "stellar_data": {}, "ml_results": {"planet_prob": 86}}',
        encoding="utf-8")
    called = {}
    monkeypatch.setattr(app, "get_stellar_parameters", lambda t: {})

    def fake_analyze(t, stellar_data=None):
        called["analyze"] = True
        return {"target": t, "mission": "Kepler", "detected": False, "detection_status": "SİNYAL YOK (x)",
                "plot_path": str(d / "transit_plot.png"), "output_dir": str(d)}

    monkeypatch.setattr(app, "analyze_target", fake_analyze)
    app.run_astrai_pipeline("Kepler-7", force_refresh=False)
    assert called.get("analyze"), "eski biçimli önbellek kullanılmamalı"


def test_gradio_share_follows_env(monkeypatch):
    monkeypatch.delenv("GRADIO_SHARE", raising=False)
    assert app.share_enabled() is False
    monkeypatch.setenv("GRADIO_SHARE", "true")
    assert app.share_enabled() is True


def test_kpi_banner_shows_b_with_uncertainty():
    transit = {"target": "X", "mission": "Kepler", "period_days": 3.0, "inclination_deg": 87.0,
               "impact_param_b": 0.39, "impact_param_b_err": [0.1, 0.2]}
    ml = {"planet_prob": 90.0}
    STAR = {"teff_k": 5778, "radius_srad": 1.0}
    verdict = {"status": "ADAY", "reasons": []}
    html = app._build_kpi_banner(transit, STAR, ml, verdict)
    assert "b = 0.39 (+0.20/−0.10)" in html
    transit.pop("impact_param_b_err")
    assert "b = 0.39<" in app._build_kpi_banner(transit, STAR, ml, verdict)
    transit.pop("impact_param_b")
    assert "b = " not in app._build_kpi_banner(transit, STAR, ml, verdict)


def test_kpi_banner_does_not_invent_missing_values():
    html = app._build_kpi_banner({"target": "X", "mission": "Kepler"}, None, {"decision": "?"}, {"status": "ADAY", "reasons": []})
    assert "ölçülmedi" in html
    for invented in ("5778", "%50.0", "88.0"):
        assert invented not in html


def test_kpi_banner_flags_assumed_star():
    star = {"teff_k": 5778, "radius_srad": 1.0, "is_fallback": True}
    html = app._build_kpi_banner({"target": "X"}, star, {"planet_prob": 90.0}, {"status": "ADAY", "reasons": []})
    assert "varsayım" in html
