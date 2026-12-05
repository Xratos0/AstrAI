"""Gerçek NASA verisiyle uçtan uca kontrol (ağ gerekir, yavaş): pytest -m live tests/test_live_targets.py"""
import pytest

from catalog_engine import get_stellar_parameters
from ml_validator import evaluate_exoplanet_signal
from transit_analyzer import analyze_target
from vetting import decide

# (hedef, katalogdaki periyot [gün], beklenen statüler)
CASES = [
    ("Kepler-10", 0.837491, {"BİLİNEN GEZEGEN"}),
    ("Kepler-8", 3.52254, {"BİLİNEN GEZEGEN"}),
    ("Kepler-7", 4.885525, {"BİLİNEN GEZEGEN"}),          # eskiden P/2 (2.443) bulunuyordu
    ("Kepler-22", 289.8638, {"BİLİNEN GEZEGEN"}),        # 1-3 günlük sistematikler aramadan önce maskeleniyor
    ("KIC 10848459", 1.73695, {"SAHTE POZİTİF", "SAHTE POZİTİF ŞÜPHESİ", "ADAY"}),  # KOI-754.01, bilinen örten çift
]


@pytest.mark.live
@pytest.mark.parametrize("target,period,expected", CASES)
def test_real_target(target, period, expected, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    star = get_stellar_parameters(target)
    td = analyze_target(target, stellar_data=star)
    assert td["detected"]
    assert td["period_days"] == pytest.approx(period, rel=2e-3)
    ml = evaluate_exoplanet_signal(td, star)
    assert decide(td, ml, known_planets=star.get("known_planets"))["status"] in expected
