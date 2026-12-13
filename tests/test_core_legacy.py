"""Eski (yalnızca metin içeren) satırlar için tek legacy ayrıştırıcı."""
import pytest

from astrai.core import legacy


@pytest.mark.parametrize("status,token", [
    (None, None),
    ("TEST EDİLEMEDİ (Centroid verisi yok)", "UNTESTED"),
    ("ŞÜPHELİ (Kayma: 3.000\" - Arka Plan Çift Yıldız Riski)", "SHIFT"),
    ("TEMİZ (Kayma: 0.100\" - Hedef Yıldız Üzerinde)", "OK"),
])
def test_centroid_verdict_from_status(status, token):
    assert legacy.centroid_verdict_from_status(status) == token


def test_centroid_verdict_unknown_text_raises():
    with pytest.raises(ValueError):
        legacy.centroid_verdict_from_status("BİLİNMEYEN")


@pytest.mark.parametrize("status,token", [
    (None, None),
    ("TEST EDİLEMEDİ (veri yok)", "UNTESTED"),
    ("TEMİZ (Tek-çift)", "TESTED"),
    ("ŞÜPHELİ (x)", "TESTED"),
    ("herhangi bir metin", "TESTED"),
])
def test_check_verdict_from_status(status, token):
    assert legacy.check_verdict_from_status(status) == token
