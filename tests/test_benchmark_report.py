"""benchmark.report: saf, ağsız; el yapımı 6 satır."""
import pandas as pd

from benchmark import metrics, report

NAN = float("nan")


def _targets():
    return pd.DataFrame({
        "kepid": [1, 2, 3, 4, 5, 6],
        "kepoi_name": ["K1.01", "K2.01", "K3.01", "K4.01", "K5.01", "K6.01"],
        "koi_disposition": ["CONFIRMED", "CONFIRMED", "CONFIRMED", "FALSE POSITIVE",
                            "FALSE POSITIVE", "CONFIRMED"],
        "koi_period": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0],
        "koi_depth": [1000.0] * 6, "koi_duration": [2.0] * 6,
        "koi_prad": [2.0] * 6, "koi_ror": [0.1] * 6, "koi_impact": [0.3] * 6,
        "koi_fpflag_ss": [0, 0, 0, 1, 0, 0], "koi_fpflag_co": [0, 0, 0, 0, 1, 0],
        "koi_fpflag_nt": [0] * 6, "koi_fpflag_ec": [0] * 6,
        "other_koi_periods": [""] * 6,
    })


def _row(kepid, truth, status, detected, period=None, **kw):
    r = {"kepid": kepid, "truth_class": truth, "status": status, "detected": detected,
         "period_days": period, "depth_ppm": 1000.0, "rp_rs": 0.1, "rp_earth": 2.2,
         "duration_hours": 2.0, "impact_b": 0.3, "ml_prob_physical": None,
         "ml_prob_legacy": None, "additional_periods": [], "star_is_fallback": False,
         "runtime_s": 10.0, "error": None}
    r.update(kw)
    return r


def _results():
    return pd.DataFrame([
        _row(1, "CONFIRMED", "KUVVETLİ ADAY", True, 1.0, ml_prob_physical=80.0, ml_prob_legacy=70.0),
        _row(2, "CONFIRMED", "ADAY", True, 7.7, ml_prob_physical=60.0, ml_prob_legacy=55.0),
        _row(3, "CONFIRMED", "SAHTE POZİTİF", True, 3.0, ml_prob_physical=20.0, ml_prob_legacy=30.0),
        _row(4, "FALSE POSITIVE", "SAHTE POZİTİF", True, 4.0, ml_prob_physical=10.0, ml_prob_legacy=40.0),
        _row(5, "FALSE POSITIVE", "SİNYAL YOK", False, None),
        _row(6, "CONFIRMED", None, False, None, error="ağ hatası"),
    ])


def test_report_files_and_honesty(tmp_path):
    t, r = _targets(), _results()
    m = metrics.score(r, t)
    path = report.write_report(m, r, t, tmp_path, "Test Raporu")
    assert path == tmp_path / "rapor.md"
    for name in ("period_accuracy.png", "radius_error.png", "confusion.png", "roc.png"):
        assert (tmp_path / name).stat().st_size > 0
    text = path.read_text(encoding="utf-8")
    assert "K2.01" in text  # yanlış periyot
    assert "K3.01" in text  # gezegene SAHTE POZİTİF
    assert "K6.01" in text  # hata satırı
    assert "onaylandı" not in text.lower()
    assert "# Test Raporu" in text
