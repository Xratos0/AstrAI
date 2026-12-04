import pytest

import catalog_engine as ce


class _Resp:
    def __init__(self, text, status=200):
        self.text, self.status_code = text, status


PSCOMP_CSV = (
    "pl_name,hostname,pl_orbper,st_teff,st_rad,st_mass,st_logg,sy_plx\n"
    "Kepler-10 b,Kepler-10,0.837491,5708,1.065,0.913,4.34,5.4\n"
    "Kepler-10 c,Kepler-10,45.29,5708,1.065,0.913,4.34,5.4\n"
)


def test_known_planets_are_returned(monkeypatch):
    monkeypatch.setattr(ce.requests, "get", lambda *a, **k: _Resp(PSCOMP_CSV))
    info = ce.get_stellar_parameters("Kepler-10")
    assert info["is_fallback"] is False
    periods = sorted(p["pl_orbper"] for p in info["known_planets"])
    assert periods == pytest.approx([0.837491, 45.29])


def test_tic_is_used_before_sun_fallback(monkeypatch):
    monkeypatch.setattr(ce.requests, "get", lambda *a, **k: _Resp("pl_name,hostname\n"))
    monkeypatch.setattr(ce, "query_tic", lambda name: {"teff_k": 6100.0, "radius_srad": 1.3,
                                                       "mass_smass": 1.15, "logg": 4.27, "tic_id": "123"})
    info = ce.get_stellar_parameters("KIC 10848459")
    assert info["is_fallback"] is False
    assert info["teff_k"] == 6100.0
    assert "TIC" in info["source"]
    assert info["known_planets"] == []


def test_sun_fallback_only_when_everything_fails(monkeypatch):
    monkeypatch.setattr(ce.requests, "get", lambda *a, **k: _Resp("pl_name,hostname\n"))
    monkeypatch.setattr(ce, "query_tic", lambda name: None)
    info = ce.get_stellar_parameters("Bilinmeyen-1")
    assert info["is_fallback"] is True


def _no_http(*a, **k):
    raise AssertionError("blind modda requests.get cagrilmamali")


def test_blind_mode_never_queries_pscomppars(monkeypatch):
    monkeypatch.setattr(ce.requests, "get", _no_http)
    monkeypatch.setattr(ce, "query_tic", lambda name: {"teff_k": 6100.0, "radius_srad": 1.3,
                                                       "mass_smass": 1.15, "logg": 4.27, "tic_id": "123"})
    info = ce.get_stellar_parameters("Kepler-10", blind=True)
    assert "TIC" in info["source"]
    assert info["known_planets"] == []


def test_blind_mode_falls_back_to_sun_flagged(monkeypatch):
    monkeypatch.setattr(ce.requests, "get", _no_http)
    monkeypatch.setattr(ce, "query_tic", lambda name: None)
    info = ce.get_stellar_parameters("Kepler-10", blind=True)
    assert info["is_fallback"] is True
    assert info["known_planets"] == []


@pytest.mark.live
def test_tic_live_for_kepler_field_star():
    res = ce.query_tic("KIC 10848459")
    assert res is not None and res["teff_k"] > 3000
