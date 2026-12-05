from pathlib import Path

from paper_generator import generate_pdf_report

TRANSIT = {"period_days": 3.5225, "transit_depth_percent": 0.9, "depth_err_plus": 0.01, "depth_err_minus": 0.01,
           "transit_duration_hours": 3.2, "inclination_deg": 84.0, "impact_param_b": 0.7, "snr": 300.0,
           "semi_major_axis_au": 0.048, "scale_height_km": 500.0, "atm_signal_ppm": 120.0}
STAR = {"teff_k": 6213.0, "radius_srad": 1.486, "mass_smass": 1.213, "logg": 4.17}
ML = {"decision": "GEZEGEN LEHİNE (ML)", "planet_prob": 93.0, "estimated_radius_earth": 15.9, "estimated_teq_k": 1700.0}
VERDICT = {"status": "BİLİNEN GEZEGEN", "reasons": ["Periyot NASA kataloğundaki Kepler-8 b ile eşleşiyor"]}


def test_report_states_rule_based_verdict_and_no_invented_affiliation(tmp_path, monkeypatch):
    monkeypatch.delenv("ASTRAI_AFFILIATION", raising=False)
    generate_pdf_report("Kepler-8", TRANSIT, STAR, ML, str(tmp_path), verdict=VERDICT)
    tex = Path(tmp_path, "AstrAI_Research_Note.tex").read_text(encoding="utf-8")
    assert "BİLİNEN GEZEGEN" in tex or "Known planet" in tex
    assert "Ege University" not in tex
    assert "Validation" not in tex.split("\\begin{abstract}")[0]
    assert Path(tmp_path, "AstrAI_Research_Note.pdf").exists()


def test_affiliation_comes_from_env(tmp_path, monkeypatch):
    monkeypatch.setenv("ASTRAI_AFFILIATION", "Örnek Üniversitesi")
    generate_pdf_report("Kepler-8", TRANSIT, STAR, ML, str(tmp_path), verdict=VERDICT)
    tex = Path(tmp_path, "AstrAI_Research_Note.tex").read_text(encoding="utf-8")
    assert "Örnek Üniversitesi" in tex


def test_report_shows_b_uncertainty(tmp_path):
    transit = {**TRANSIT, "impact_param_b_err": [0.1, 0.2], "inclination_deg_err": [0.5, 0.7]}
    generate_pdf_report("Kepler-8", transit, STAR, ML, str(tmp_path), verdict=VERDICT)
    tex = Path(tmp_path, "AstrAI_Research_Note.tex").read_text(encoding="utf-8")
    assert "^{+0.20}_{-0.10}" in tex
    assert "^{+0.70}_{-0.50}" in tex


def test_report_without_b_uncertainty_has_no_invented_errors(tmp_path):
    generate_pdf_report("Kepler-8", TRANSIT, STAR, ML, str(tmp_path), verdict=VERDICT)
    tex = Path(tmp_path, "AstrAI_Research_Note.tex").read_text(encoding="utf-8")
    assert tex.count("^{+") == 1  # yalnızca derinlik; b ve i için hata uydurulmaz


def test_paper_does_not_invent_missing_values(tmp_path):
    generate_pdf_report("X", {"period_days": 3.0}, {}, {}, str(tmp_path), verdict=VERDICT)
    tex = Path(tmp_path, "AstrAI_Research_Note.tex").read_text(encoding="utf-8")
    assert "95.00" not in tex and "0.0500" not in tex and "88" not in tex
    assert "ölçülmedi" in tex
    assert "^{+" not in tex


def test_paper_flags_assumed_stellar_parameters(tmp_path):
    star = {"teff_k": 5778.0, "radius_srad": 1.0, "mass_smass": 1.0, "logg": 4.44, "is_fallback": True}
    generate_pdf_report("X", TRANSIT, star, ML, str(tmp_path), verdict=VERDICT)
    tex = Path(tmp_path, "AstrAI_Research_Note.tex").read_text(encoding="utf-8")
    assert "assumed" in tex.lower()


def _tex_for(tmp_path, star):
    generate_pdf_report("Kepler-8", TRANSIT, star, ML, str(tmp_path), verdict=VERDICT)
    return Path(tmp_path, "AstrAI_Research_Note.tex").read_text(encoding="utf-8")


def test_stellar_intro_names_tic_when_parameters_came_from_tic(tmp_path):
    tex = _tex_for(tmp_path, {**STAR, "source": "TESS Input Catalog (TIC 123)"})
    assert "TESS Input Catalog" in tex
    assert "composite catalog" not in tex


def test_stellar_intro_names_exoplanet_archive_for_pscomppars(tmp_path):
    tex = _tex_for(tmp_path, {**STAR, "source": "NASA Exoplanet Archive (Kepler-8)"})
    assert "NASA Exoplanet Archive composite catalog" in tex
