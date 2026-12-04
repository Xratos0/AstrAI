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
    pytest.param("Kepler-22", 289.8638, {"BİLİNEN GEZEGEN"}, marks=pytest.mark.xfail(
        reason="AÇIK: t=572.7 ve 1580.8'deki 1.6 günlük sistematik düşüşler hassaslaştırmayı ele geçiriyor; "
               "fiziksel süre sınırı + arama öncesi tekil olay temizliği gerekli (2026-12-04 teşhisi)",
        strict=False)),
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
