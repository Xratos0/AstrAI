"""benchmark.metrics: saf, ağsız; el yapımı DataFrame'ler."""
import numpy as np
import pandas as pd
import pytest

from benchmark import metrics

NAN = float("nan")


def _targets():
    return pd.DataFrame({
        "kepid": [1, 2, 3, 4],
        "kepoi_name": ["K1.01", "K2.01", "K3.01", "K4.01"],
        "koi_disposition": ["CONFIRMED", "CONFIRMED", "FALSE POSITIVE", "FALSE POSITIVE"],
        "koi_period": [1.0, 2.0, 3.0, 4.0],
        "koi_depth": [1000.0, 2000.0, 500.0, 500.0],
        "koi_duration": [2.0, 4.0, 1.0, 1.0],
        "koi_prad": [2.0, 4.0, 1.0, 1.0],
        "koi_ror": [0.1, 0.2, 0.05, 0.05],
        "koi_impact": [0.2, 0.4, 0.5, 0.5],
        "koi_fpflag_ss": [0, 0, 1, 0],
        "koi_fpflag_co": [0, 0, 0, 1],
        "koi_fpflag_nt": [0, 0, 0, 0],
        "koi_fpflag_ec": [0, 0, 0, 0],
        "other_koi_periods": ["5.0;7.0", "", "", NAN],
    })


def _row(kepid, truth, status, detected, period=None, **kw):
    r = {"kepid": kepid, "truth_class": truth, "status": status, "detected": detected,
         "period_days": period, "depth_ppm": None, "rp_rs": None, "rp_earth": None,
         "duration_hours": None, "impact_b": None, "ml_prob_physical": None,
         "ml_prob_legacy": None, "additional_periods": [], "star_is_fallback": False,
         "runtime_s": 10.0, "error": None}
    r.update(kw)
    return r


def _results():
    return pd.DataFrame([
        _row(1, "CONFIRMED", "KUVVETLİ ADAY", True, 1.0002, depth_ppm=1100.0, rp_rs=0.11,
             rp_earth=2.2, duration_hours=2.2, impact_b=0.3, ml_prob_physical=80.0,
             ml_prob_legacy=70.0, additional_periods=[5.001], star_is_fallback=True, runtime_s=10.0),
        _row(2, "CONFIRMED", "SAHTE POZİTİF", True, 4.0, runtime_s=20.0, ml_prob_physical=20.0,
             ml_prob_legacy=30.0),
        _row(3, "FALSE POSITIVE", "SAHTE POZİTİF ŞÜPHESİ", True, 3.0, runtime_s=30.0,
             ml_prob_physical=10.0, ml_prob_legacy=40.0),
        _row(4, "FALSE POSITIVE", "SİNYAL YOK", False, None, runtime_s=40.0),
    ])


def test_period_match_classes():
    assert metrics.period_match(2.0, 1.0) == "double"
    assert metrics.period_match(0.5, 1.0) == "half"
    assert metrics.period_match(1.0005, 1.0) == "match"
    assert metrics.period_match(None, 1.0) == "none"
    assert metrics.period_match(1.3, 1.0) == "wrong"


def test_score_on_handmade_results():
    m = metrics.score(_results(), _targets())
    assert m["n"] == 4 and m["n_error"] == 0
    assert m["detection_rate_confirmed"] == 1.0
    assert m["detection_rate_fp"] == 0.5
    assert m["period_match_rate"] == 0.5
    assert m["alias_rate"] == 0.5          # kepid 2: 4.0 = 2 * 2.0
    assert m["rel_err"]["depth"]["n"] == 1
    assert m["rel_err"]["depth"]["median"] == pytest.approx(0.1)
    assert m["rel_err"]["rp_rs"]["median"] == pytest.approx(0.1)
    assert m["rel_err"]["rp_earth"]["median"] == pytest.approx(0.1)
    assert m["rel_err"]["duration"]["median"] == pytest.approx(0.1)
    assert m["b_abs_err_median"] == pytest.approx(0.1)
    assert m["fp_caught_rate"] == 0.5
    assert m["fp_caught_by_type"]["ss"] == 1.0
    assert m["fp_caught_by_type"]["co"] == 0.0
    assert m["fp_caught_by_type"]["nt"] is None
    assert m["fp_no_signal_rate"] == 0.5
    assert m["planet_false_fp_rate"] == 0.5
    assert m["planet_suspect_rate"] == 0.0
    assert m["fallback_star_rate"] == 0.25
    assert m["ml_auc_physical"] == pytest.approx(1.0) 
    assert m["ml_auc_legacy"] == pytest.approx(0.5)
    assert m["extra_koi_recovery_rate"] == 0.5          # 5.0 bulundu, 7.0 bulunamadı
    assert m["confusion"]["CONFIRMED"]["SAHTE POZİTİF"] == 1
    assert m["confusion"]["FALSE POSITIVE"]["SİNYAL YOK"] == 1
    assert m["median_runtime_s"] == 25.0


def test_nan_catalog_values_skipped():
    t = _targets()
    t.loc[0, "koi_depth"] = NAN
    t.loc[0, "koi_impact"] = NAN
    m = metrics.score(_results(), t)
    assert m["rel_err"]["depth"]["n"] == 0
    assert m["rel_err"]["depth"]["median"] is None
    assert m["b_abs_err_median"] is None
    assert m["rel_err"]["rp_rs"]["n"] == 1


def test_error_rows_counted_not_crashing():
    r = _results()
    r.loc[3, "error"] = "boom"
    r.loc[3, "status"] = None
    m = metrics.score(r, _targets())
    assert m["n_error"] == 1
    assert m["confusion"]["FALSE POSITIVE"]["HATA"] == 1


def test_empty_denominators_are_none():
    r = _results().iloc[:0]
    m = metrics.score(r, _targets())
    assert m["n"] == 0
    assert m["detection_rate_confirmed"] is None
    assert m["period_match_rate"] is None
    assert m["median_runtime_s"] is None
    assert metrics.stop_rule_met(m) is False


def test_stop_rule_boundaries():
    ok = {"period_match_rate": 0.90, "fp_caught_rate": 0.70, "planet_false_fp_rate": 0.10}
    assert metrics.stop_rule_met(ok) is True
    assert metrics.stop_rule_met({**ok, "period_match_rate": 0.89}) is False
    assert metrics.stop_rule_met({**ok, "fp_caught_rate": 0.69}) is False
    assert metrics.stop_rule_met({**ok, "planet_false_fp_rate": 0.11}) is False
    assert metrics.stop_rule_met({**ok, "fp_caught_rate": None}) is False


def test_bootstrap_ci_brackets_point_estimate_and_is_deterministic():
    r, t = _results(), _targets()
    big_r = pd.concat([r.assign(kepid=r.kepid + 10 * i) for i in range(10)], ignore_index=True)
    big_t = pd.concat([t.assign(kepid=t.kepid + 10 * i) for i in range(10)], ignore_index=True)
    point = metrics.score(big_r, big_t)
    ci = metrics.bootstrap_ci(big_r, big_t, n_boot=200, seed=1)
    lo, hi = ci["fp_caught_rate"]
    assert lo <= point["fp_caught_rate"] <= hi and lo < hi
    assert 0.0 <= lo and hi <= 1.0
    assert ci == metrics.bootstrap_ci(big_r, big_t, n_boot=200, seed=1)
    for k in metrics.CI_KEYS:
        assert k in ci


def test_bootstrap_ci_handles_undefined_rates():
    r, t = _results(), _targets()
    only_fp = r[r.truth_class == "FALSE POSITIVE"]
    ci = metrics.bootstrap_ci(only_fp, t, n_boot=50, seed=0)
    assert ci["period_match_rate"] is None  # hiç onaylı yok -> tanımsız


def test_bootstrap_flags_reproduce_score_rates():
    r, t = _results(), _targets()
    m = metrics.score(r, t)
    f = metrics._row_flags(r, t)
    rates = metrics._flag_rates(f, np.arange(len(r)))
    for k in metrics.CI_KEYS:
        assert rates[k] == m[k], k
