import survey_engine as se
from synth import make_lc, with_centroids

STAR = {"teff_k": 5778.0, "radius_srad": 1.0, "mass_smass": 1.0, "logg": 4.44, "is_fallback": False,
        "known_planets": []}


def test_survey_runs_vetting_on_each_target(monkeypatch):
    curves = {
        "SYN-EB": make_lc(2.0, 0.02, 3.0, odd_depth=0.008, seed=3),
        "SYN-NOISE": make_lc(5.0, 0.0, 3.0, seed=4),
        "SYN-PLANET": with_centroids(make_lc(10.0, 0.0004, 4.0, seed=1), period=10.0),
    }
    monkeypatch.setattr(se, "fetch_light_curves", lambda t: ([curves[t]], "Kepler"))
    monkeypatch.setattr(se, "get_stellar_parameters", lambda t: dict(STAR))

    rows = {r["Hedef Yıldız"]: r for r in se.run_blind_survey(list(curves))}

    assert rows["SYN-EB"]["Durum"].startswith("SAHTE POZİTİF")
    assert rows["SYN-NOISE"]["Durum"] == "SİNYAL YOK"
    assert rows["SYN-PLANET"]["Durum"] in ("KUVVETLİ ADAY", "ADAY")
    assert float(rows["SYN-PLANET"]["Periyot (Gün)"]) == __import__("pytest").approx(10.0, rel=1e-3)


def test_survey_passes_mission_to_vetting(monkeypatch):
    lc = with_centroids(make_lc(10.0, 0.0004, 4.0, seed=1), period=10.0)
    monkeypatch.setattr(se, "fetch_light_curves", lambda t: ([lc], "Kepler"))
    monkeypatch.setattr(se, "get_stellar_parameters", lambda t: dict(STAR))
    seen = []
    real = se.decide
    monkeypatch.setattr(se, "decide", lambda td, *a, **k: seen.append(dict(td)) or real(td, *a, **k))
    se.run_blind_survey(["SYN-PLANET"])
    assert seen and seen[0].get("mission") == "Kepler"
