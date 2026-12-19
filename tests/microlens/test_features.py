import numpy as np
import pytest

from astrai.microlens.features import FEATURE_NAMES, NO_EVENT_DCHI2, extract
from astrai.microlens.fit import MAG_ZP, PSPLFit, fit_pspl
from astrai.microlens.schema import MLLightCurve
from tests.microlens.synth_ml import (
    add_outlier,
    make_binary_star,
    make_flat,
    make_planetary,
    make_pspl,
    make_variable,
    with_gap,
)

# Olay yokken de hesaplananlar (inceleme düzeltmesi: chi2_dof her zaman hesaplanır).
NON_FIT = {"eta_von_neumann", "skew_mag", "chi2_dof"}


def _feat(lc):
    return extract(lc, fit_pspl(lc))


def _all_finite(d):
    return all(np.isfinite(v) for v in d.values())


V1_NAMES = [
    "delta_chi2_per_dof", "log_tE", "u0", "blend_frac", "peak_snr", "asymmetry",
    "max_resid_run", "max_window_chi2", "peak_coverage", "near_edge",
    "eta_von_neumann", "skew_mag", "n_event_points", "chi2_dof",
]
V2_NEW = ["exc_chi2_1h", "exc_chi2_3h", "exc_chi2_12h", "binned_run_1h", "bump_dchi2",
          "robust_log_tE", "robust_at_bound", "dchi2_std_vs_robust"]


def test_feature_names():
    from astrai.microlens.features import FEATURE_NAMES_BY_VERSION, FEATURE_NAMES_V1, FEATURE_VERSION

    assert FEATURE_NAMES_V1 == V1_NAMES  # sürüm 1 değişmez (Tur 0/1 yeniden üretimi)
    assert FEATURE_VERSION == 2
    assert FEATURE_NAMES == V1_NAMES + V2_NEW
    assert FEATURE_NAMES_BY_VERSION == {1: V1_NAMES, 2: V1_NAMES + V2_NEW}
    assert "n_points" not in FEATURE_NAMES  # ham nokta sayısı kaynak sızıntısı (C3 kararı)
    from astrai.microlens.features import NON_FIT_FEATURES

    assert set(NON_FIT_FEATURES) == NON_FIT


@pytest.mark.parametrize("make", [make_pspl, make_planetary, make_binary_star, make_variable, make_flat])
def test_all_finite_and_named(make):
    d = _feat(make())
    assert set(d) == set(FEATURE_NAMES)
    assert list(d) == FEATURE_NAMES  # C7 matrisi bu sırayla kurar
    assert _all_finite(d)
    assert all(isinstance(v, float) for v in d.values())


def test_planetary_has_resid_run():
    assert _feat(make_planetary())["max_resid_run"] >= 5
    assert _feat(make_pspl())["max_resid_run"] <= 2


def test_single_outlier_not_run():
    from astrai.microlens.vetting import ANOMALY_MIN_BINNED_RUN, ANOMALY_MIN_RUN
    d = _feat(add_outlier(make_pspl(), 1000))
    assert d["max_resid_run"] < ANOMALY_MIN_RUN            # tek aykırı nokta run kapısını geçemez
    assert d["binned_run_1h"] < ANOMALY_MIN_BINNED_RUN     # ne de binned kapıyı


def test_flat_no_nan():
    lc = make_flat()
    f = fit_pspl(lc)
    d = extract(lc, f)
    assert _all_finite(d)
    assert f.delta_chi2 < NO_EVENT_DCHI2  # olay yok (mutlak Δχ² kapısı)
    for k in FEATURE_NAMES:
        if k not in NON_FIT:
            assert d[k] == 0.0, k
    assert 1.8 < d["eta_von_neumann"] < 2.2  # beyaz gürültü ≈ 2
    assert abs(d["skew_mag"]) < 0.2
    # chi2_dof olay yokken de hesaplanır: fit kullanılabilir (yakınsadı) → χ²/dof ≈ 1.
    assert f.converged
    assert d["chi2_dof"] == f.chi2 / f.dof
    assert 0.9 < d["chi2_dof"] < 1.1


def test_no_event_gate_is_absolute_dchi2():
    assert NO_EVENT_DCHI2 == 50.0
    lc = make_pspl()
    n = len(lc.t)
    # Δχ² = 49 → olay yok; Δχ² = 51 → olay (dof'tan bağımsız: 51/dof ≈ 0,006 < 0,01).
    weak = PSPLFit(36.0, 0.1, 20.0, 1.0, 0.0, 1000.0, 1049.0, n - 5, True)
    dw = extract(lc, weak)
    assert _zeros_except_non_fit(dw)
    assert dw["chi2_dof"] == 1000.0 / (n - 5)  # kullanılabilir fit: χ²/dof (kapı geçilmese de)
    kept = PSPLFit(36.0, 0.1, 20.0, 1.0, 0.0, 1000.0, 1051.0, n - 5, True)
    d = extract(lc, kept)
    assert 51.0 / (n - 5) < 0.01
    assert d["delta_chi2_per_dof"] == 51.0 / (n - 5)  # tanım değişmedi
    assert d["log_tE"] != 0.0 and d["chi2_dof"] > 0.0


@pytest.mark.parametrize("seed", [0, 1])
def test_weak_event_on_long_curve_keeps_fit_features(seed):
    # ~45k nokta (380 gün, 12,1 dk), zayıf ama gerçek PSPL: Δχ² ≈ 370 ≫ 50, Δχ²/dof ≈ 0,008.
    # Eski Δχ²/dof < 0,01 kapısı bu olayın fit özniteliklerini siliyordu (gerçek veride
    # Δχ² ≈ 130'luk doğru fitlenmiş tek mercek olayı gibi).
    lc = make_pspl(t0=190.0, u0=1.5, tE=1.0, noise_mag=0.1, season_days=380.0, seed=seed)
    assert len(lc.t) > 45000
    f = fit_pspl(lc)
    d = extract(lc, f)
    assert abs(f.t0 - 190.0) < 0.1
    assert f.delta_chi2 > 5 * NO_EVENT_DCHI2
    assert d["delta_chi2_per_dof"] < 0.01
    assert d["delta_chi2_per_dof"] > 0.0
    assert d["chi2_dof"] > 0.0 and d["log_tE"] != 0.0 and d["peak_coverage"] > 0.9
    assert d["u0"] > 0.0 and d["peak_snr"] != 0.0
    # n_event_points burada ~1: zirvede akı fazlası %13, nokta başına σ ≈ %9 (≈1,4σ);
    # olay toplam Δχ²'de görünür, tek tek 3σ noktalarda değil. Kapı bunu silmemeli.


def test_n_event_points_pspl():
    d = _feat(make_pspl())
    assert d["n_event_points"] >= 5


@pytest.mark.parametrize("delta_mag", [-0.3, -1.0, -2.0])
def test_cosmic_ray_on_flat_is_not_an_event(delta_mag):
    # C5: tek kozmik ışın düz eğride tek noktalık "olay" olarak fitlenebilir.
    lc = make_flat()
    lc = add_outlier(lc, int(np.argmin(np.abs(lc.t - 25.2))), delta_mag)
    d = _feat(lc)
    assert _all_finite(d)
    assert d["n_event_points"] <= 2
    assert d["max_resid_run"] <= 2


def test_chi2_dof_clean_pspl():
    d = _feat(make_pspl())
    assert 0.9 < d["chi2_dof"] < 1.1


def test_residuals_reproduce_fit_chi2():
    # Artıklar fit.py'nin modeli ve ağırlıklarıyla kurulur: Σr² = fit.chi2.
    from astrai.microlens.features import _residuals

    lc = make_planetary()
    f = fit_pspl(lc)
    r = _residuals(lc.t, lc.mag, lc.mag_err, f)
    assert abs(float(r @ r) - f.chi2) / f.chi2 < 1e-9


def test_pspl_values():
    d = _feat(make_pspl(u0=0.1, tE=20.0, fs=1.0))
    assert abs(d["log_tE"] - np.log10(20.0)) < 0.03
    assert abs(d["u0"] - 0.1) < 0.01
    assert 0.0 <= d["blend_frac"] < 0.05
    assert d["peak_snr"] > 100  # ~2,6 mag / 0,01
    assert abs(d["asymmetry"]) < 0.2
    assert d["max_window_chi2"] < 2.0
    assert d["peak_coverage"] > 0.95
    assert d["near_edge"] == 0.0
    assert d["delta_chi2_per_dof"] > 1.0
    assert d["skew_mag"] < 0  # parlama: kadir dağılımı negatif çarpık


def test_planetary_window_chi2_and_asymmetry():
    p, s = _feat(make_planetary()), _feat(make_pspl())
    assert p["max_window_chi2"] > 20 * s["max_window_chi2"]
    assert abs(p["asymmetry"]) > abs(s["asymmetry"])


def test_blended_pspl_blend_frac():
    d = _feat(make_pspl(u0=0.1, tE=20.0, fs=0.4))
    assert abs(d["blend_frac"] - 0.6) < 0.05


def _dip():
    lc = make_pspl(u0=0.3, tE=5.0)
    return MLLightCurve("e", lc.t, 2 * 20.0 - lc.mag, lc.mag_err, lc.band)


def test_dimming_dip_blend_frac_above_one():
    # C5 ertelenen not: fs < 0 (sönükleşme) blend_frac > 1 olarak görünür; olay noktası yok.
    # fit_pspl t0'ı parlak kutulardan başlattığı için sönükleşmeyi kendisi bulmayabilir;
    # tanım elle kurulmuş fs < 0 fitiyle sınanır.
    dip = _dip()
    f0 = 10 ** (-0.4 * (20.0 - MAG_ZP))
    f = PSPLFit(36.0, 0.3, 5.0, -0.2 * f0, 1.2 * f0, 1e5, 1e7, len(dip.t) - 5, True)
    d = extract(dip, f)
    assert _all_finite(d)
    assert abs(d["blend_frac"] - 1.2) < 1e-9
    # Referans gözlenen taban (pencere dışı medyan): pencere içi noktalar sönük, yalnızca
    # gürültü 3σ'yı geçebilir (~1200 noktada beklenen ~1,6) ve fazlalık formülü onu düşer.
    assert d["n_event_points"] <= 2
    assert d["peak_snr"] < 5  # en parlak noktalar tabanda: anlamlı parlama yok


def test_nonpositive_baseline_flux_guard():
    # fs + fb ≤ 0 (fiziksel olmayan taban): blend_frac sınırda. n_event_points / peak_snr
    # fitin tabanını değil gözlenen tabanı kullandığından etkilenmez (yalnızca gürültü).
    from astrai.microlens.features import BLEND_FRAC_MAX

    dip = _dip()
    f0 = 10 ** (-0.4 * (20.0 - MAG_ZP))
    f = PSPLFit(36.0, 0.3, 5.0, -2.0 * f0, 1.0 * f0, 1e5, 1e7, len(dip.t) - 5, True)
    d = extract(dip, f)
    assert _all_finite(d)
    assert d["blend_frac"] == BLEND_FRAC_MAX
    assert d["n_event_points"] <= 2
    assert d["peak_snr"] < 5
    # Fitin kendisi sönükleşmede de hata vermez ve sonlu öznitelik üretir.
    assert _all_finite(_feat(dip))


def test_gap_over_peak_low_coverage():
    d = _feat(with_gap(make_pspl(tE=6.0), 30.0, 42.0))
    assert _all_finite(d)
    assert d["peak_coverage"] < 0.1


def test_event_at_season_edge():
    lc = make_pspl(t0=71.9, tE=5.0)
    d = _feat(lc)
    assert d["near_edge"] == 1.0


def test_truncated_before_peak_finite():
    from astrai.microlens.cadence import truncate

    d = _feat(truncate(make_pspl(), 31.0))
    assert _all_finite(d)


def test_fitting_band_only():
    # Azınlık banttaki noktalar (aynı epoklar, başka kadir) öznitelikleri değiştirmemeli.
    lc = make_pspl()
    k = slice(None, None, 7)
    t = np.concatenate([lc.t, lc.t[k]])
    mag = np.concatenate([lc.mag, lc.mag[k] + 1.5])
    err = np.concatenate([lc.mag_err, lc.mag_err[k] * 3])
    band = np.concatenate([lc.band.astype(object), np.full(len(lc.t[k]), "F087", dtype=object)])
    multi = MLLightCurve("e", t, mag, err, band)
    f = fit_pspl(multi)
    assert extract(multi, f) == extract(lc, f)


def test_does_not_read_meta():
    lc = make_planetary()
    f = fit_pspl(lc)
    d0 = extract(lc, f)
    lc.meta = dict(t0=0.0, u0=2.0, tE=400.0, kind="flat", n_points=1, mag_base=99.0)
    assert extract(lc, f) == d0


def _zeros_except_non_fit(d):
    return all(d[k] == 0.0 for k in FEATURE_NAMES if k not in NON_FIT)


def test_empty_curve():
    lc = MLLightCurve("e", np.array([]), np.array([]), np.array([]), np.array([]))
    d = extract(lc, fit_pspl(lc))
    assert list(d) == FEATURE_NAMES and _all_finite(d)
    assert _zeros_except_non_fit(d)
    assert d["chi2_dof"] == 0.0  # dof = 0


def test_three_points():
    lc = make_pspl()
    small = MLLightCurve("e", lc.t[:3], lc.mag[:3], lc.mag_err[:3], lc.band[:3])
    d = extract(small, fit_pspl(small))
    assert _all_finite(d) and _zeros_except_non_fit(d)
    assert d["chi2_dof"] == 0.0  # dof = max(3 − 5, 0) = 0


def test_constant_magnitudes():
    lc = make_pspl()
    const = MLLightCurve("e", lc.t, np.full(len(lc.t), 20.0), lc.mag_err, lc.band)
    d = extract(const, fit_pspl(const))
    assert _all_finite(d) and _zeros_except_non_fit(d)
    assert d["skew_mag"] == 0.0
    assert 0.0 <= d["chi2_dof"] < 1e-12  # χ² = χ²_düz ≈ 0 (yuvarlama ~1e-25)


def test_not_converged_is_no_event():
    lc = make_pspl()
    nan = float("nan")
    f = PSPLFit(nan, nan, nan, nan, nan, 100.0, 5000.0, len(lc.t) - 5, False)
    d = extract(lc, f)
    assert _all_finite(d) and _zeros_except_non_fit(d)
    assert d["chi2_dof"] == 5000.0 / (len(lc.t) - 5)  # kullanılamayan fit: χ²_düz/dof
    # Yakınsamış ama parametreleri bozuk (sonsuz) fit de olay sayılmaz.
    f2 = PSPLFit(36.0, 0.1, np.inf, 1.0, 0.0, 100.0, 5000.0, len(lc.t) - 5, True)
    d2 = extract(lc, f2)
    assert _zeros_except_non_fit(d2)
    assert d2["chi2_dof"] == 5000.0 / (len(lc.t) - 5)


def test_zero_dof_no_raise():
    lc = make_pspl()
    f = PSPLFit(36.0, 0.1, 20.0, 1.0, 0.0, 0.0, 10.0, 0, True)
    d = extract(lc, f)
    assert _all_finite(d) and _zeros_except_non_fit(d)
    assert d["chi2_dof"] == 0.0


@pytest.mark.parametrize("t0, tE", [(1e17, 0.05), (36.0, 1e-15)])
def test_collapsed_window_no_raise(t0, tE):
    # t0 ± tE tek bir float'a çöküyor (peak_coverage hi − lo = 0'a bölüyordu): olay yok.
    lc = make_pspl()
    n = len(lc.t)
    f = PSPLFit(t0, 0.1, tE, 1.0, 0.0, 1000.0, 2000.0, n - 5, True)
    d = extract(lc, f)
    assert list(d) == FEATURE_NAMES and _all_finite(d)
    assert _zeros_except_non_fit(d)
    assert d["chi2_dof"] == 2000.0 / (n - 5)  # kullanılamayan fit: χ²_düz/dof


# Gözlenen taban + gürültü fazlalığı: tE = 500'de pencere tüm sezonu (8568 nokta) kapsar →
# saf gürültüden beklenen 3σ sayısı ≈ 0,00135 × 8568 ≈ 11,6. n_event_points bunun üstündeki
# fazlalıktır (max(0, round(N_3σ − 0,00135 · N_pencere))). Eski fs + fb tabanıyla 8567.


def test_excess_count_formula():
    from astrai.microlens.features import NOISE_TAIL_3SIGMA, _excess_count

    assert NOISE_TAIL_3SIGMA == 0.00135
    assert _excess_count(12, 8568) == 0  # 12 − 11,57 = 0,43 → 0
    assert _excess_count(5, 8568) == 0  # negatif fazlalık → 0
    assert _excess_count(20, 8568) == 8  # 20 − 11,57 = 8,43 → 8
    assert _excess_count(3, 20) == 3  # dar pencere: düzeltme 0,027
    assert _excess_count(0, 0) == 0


def test_noise_only_wide_window_has_no_event_points():
    # Saf gürültü, tE = 500 (tüm sezon) penceresi, kapıdan geçen elle kurulmuş fit.
    lc = make_flat()
    n = len(lc.t)
    f0 = 10 ** (-0.4 * (20.0 - MAG_ZP))
    f = PSPLFit(36.0, 1.0, 500.0, 0.01 * f0, f0, 1000.0, 1100.0, n - 5, True)
    d = extract(lc, f)
    assert d["n_event_points"] <= 2


@pytest.mark.parametrize("seed, t_out", [(1, 0.5), (3, 71.5)])
def test_dimming_outlier_long_window_uses_observed_baseline(seed, t_out):
    lc = make_flat(seed=seed)
    lc = add_outlier(lc, int(np.argmin(np.abs(lc.t - t_out))), +1.0)  # +1 mag sönük
    f = fit_pspl(lc)
    assert f.delta_chi2 >= NO_EVENT_DCHI2 and f.tE >= 499.0  # ön koşul: kapıdan geçen fit
    d = extract(lc, f)
    assert _all_finite(d)
    assert d["n_event_points"] <= 2  # önce 8567; ham 3σ sayısı 5–8 < beklenen 11,6
    assert d["peak_snr"] < 5  # önce 51–59; saf gürültüde en parlak 3'ün ortalaması ≈ 3,7σ


@pytest.mark.parametrize("seed", [0, 1, 2, 3])
def test_linear_trend_uses_observed_baseline(seed):
    lc = make_flat(seed=seed)
    trend = MLLightCurve("e", lc.t, lc.mag + 0.02 * (lc.t / 72.0 - 0.5), lc.mag_err, lc.band)
    f = fit_pspl(trend)
    assert f.delta_chi2 >= NO_EVENT_DCHI2  # ön koşul: eğilim "olay" olarak fitleniyor
    d = extract(trend, f)
    assert _all_finite(d)
    assert d["n_event_points"] <= 50  # önce 6910–8568
    assert d["peak_snr"] < 6  # önce 7,9–27


def test_short_weak_event_three_points_kept():
    # Dar pencerede (~12 nokta) 3 parlak nokta: gürültü düzeltmesi 0,016 → sayı 3 kalır.
    lc = make_flat()
    i = int(np.argmin(np.abs(lc.t - 36.0)))
    mag = lc.mag.copy()
    mag[i - 1:i + 2] -= 0.06  # 3 ardışık nokta, her biri ~6σ parlak
    spike = MLLightCurve("e", lc.t, mag, lc.mag_err, lc.band)
    f0 = 10 ** (-0.4 * (20.0 - MAG_ZP))
    f = PSPLFit(float(lc.t[i]), 1.0, 0.05, 0.1 * f0, f0, 8600.0, 8700.0, len(lc.t) - 5, True)
    d = extract(spike, f)
    assert 2 <= d["n_event_points"] <= 4


@pytest.mark.parametrize("seed", [0, 1, 2])
def test_short_weak_event_fit_keeps_event_points(seed):
    # Uçtan uca: kısa (tE = 0,07 g), zayıf (u0 = 1, zirvede %34 akı ≈ 3,7σ) olay; dar
    # pencerede birkaç 3σ nokta. Fazlalık formülü bunları silmemeli.
    lc = make_pspl(t0=36.0, u0=1.0, tE=0.07, noise_mag=0.1, seed=seed)
    f = fit_pspl(lc)
    assert f.delta_chi2 >= NO_EVENT_DCHI2 and abs(f.t0 - 36.0) < 0.05  # ön koşul
    d = extract(lc, f)
    assert d["n_event_points"] >= 2


def test_hand_made_fit_values():
    # Elle kurulmuş fit: blend_frac ve chi2_dof tanımlarını doğrudan sınar.
    lc = make_pspl(u0=0.1, tE=20.0, fs=1.0)
    fs, fb = 0.75 * 10 ** (-0.4 * (20.0 - MAG_ZP)), 0.25 * 10 ** (-0.4 * (20.0 - MAG_ZP))
    f = PSPLFit(36.0, 0.1, 20.0, fs, fb, 2000.0, 90000.0, 1000, True)
    d = extract(lc, f)
    assert abs(d["blend_frac"] - 0.25) < 1e-12
    assert d["chi2_dof"] == 2.0
    assert d["delta_chi2_per_dof"] == 88.0


# --- Tur 2: öznitelik sürümü 2 (dayanıklı fit artıkları, pencereli artık öznitelikleri) ----------

CADENCE_D = 12.1 / 1440.0
MIN_BINNED_RUN = 3  # vetting.ANOMALY_MIN_BINNED_RUN'ın başlangıç değeri (brief D)


def _inject_sigma(lc, mask, k):
    """Akı uzayında maskeli noktalara k·σ ekler (σ = fit.py'nin akı hatası)."""
    flux = 10.0 ** (-0.4 * (lc.mag - MAG_ZP))
    sig = flux * lc.mag_err * 0.4 * np.log(10.0)
    flux = flux + k * sig * mask
    return MLLightCurve(lc.event_id, lc.t, MAG_ZP - 2.5 * np.log10(flux), lc.mag_err, lc.band)


def _box(lc, start, hours):
    return ((lc.t >= start) & (lc.t < start + hours / 24.0)).astype(float)


def test_version1_is_exact_subset_of_version2():
    from astrai.microlens.features import FEATURE_NAMES_V1

    for lc in (make_pspl(), make_planetary(), make_variable(), make_flat()):
        f = fit_pspl(lc)
        d1 = extract(lc, f, version=1)
        d2 = extract(lc, f)
        assert list(d1) == FEATURE_NAMES_V1 and list(d2) == FEATURE_NAMES
        assert d1 == {k: d2[k] for k in FEATURE_NAMES_V1}


def test_unknown_version_raises():
    lc = make_pspl()
    with pytest.raises(ValueError):
        extract(lc, fit_pspl(lc), version=3)


def test_v2_fields_zero_without_event():
    for lc in (make_flat(), MLLightCurve("e", np.array([]), np.array([]), np.array([]), np.array([]))):
        d = extract(lc, fit_pspl(lc))
        assert all(d[k] == 0.0 for k in V2_NEW), d


def test_exc_chi2_definition():
    from astrai.microlens.features import _exc_chi2

    t = np.arange(0.0, 2.0, CADENCE_D)
    r = np.zeros_like(t)
    r[100:105] = 3.0  # 5 nokta, Σr² = 45
    assert _exc_chi2(t, r, 1 / 24) == pytest.approx(45.0 - 5.0)   # 1 sa pencere 5 nokta
    assert _exc_chi2(t, r, 3 / 24) == pytest.approx(45.0 - 15.0)  # 3 sa pencere 15 nokta
    assert _exc_chi2(t, r, 0.5) == 0.0  # 60 noktalı pencere: 45 − 60 < 0 → 0'a kırpılır
    # < 3 noktalı pencere sayılmaz
    assert _exc_chi2(np.array([0.0, 0.5, 1.0]), np.array([50.0, 50.0, 50.0]), 1 / 24) == 0.0
    assert _exc_chi2(np.array([]), np.array([]), 1 / 24) == 0.0


def test_binned_run_definition():
    from astrai.microlens.features import BIN_PHASES, _binned_run, _binned_run_phase

    run0 = lambda t_, r_: _binned_run_phase(t_, r_, 0.0)  # noqa: E731 - tek faz, kutular t[0]'dan
    t = np.arange(0.0, 1.0, CADENCE_D)
    k = np.floor(t * 24.0 + 1e-9)
    r = np.zeros_like(t)
    r[(k >= 2) & (k <= 4)] = 2.0  # 3 ardışık kutu, kutu başına z = 2·√n ≈ 4,5
    assert run0(t, r) == 3.0
    ray = np.zeros_like(t)
    ray[50] = 100.0  # tek nokta yalnız bir kutuyu etkiler
    assert run0(t, ray) == 1.0 and _binned_run(t, ray) == 1.0  # her fazda tek kutu
    alt = np.zeros_like(t)
    alt[k == 2], alt[k == 3], alt[k == 4] = 2.0, -2.0, 2.0  # işaret değişirse dizi kırılır
    assert run0(t, alt) == 1.0
    gap = k != 3  # ortadaki kutu boş: kutular ardışık değil
    assert run0(t[gap], r[gap]) == 1.0
    one = ~((k == 3) & (np.arange(t.size) % 5 != 0))  # ortadaki kutuda tek nokta: geçersiz kutu
    assert run0(t[one], r[one]) == 1.0
    assert _binned_run(t, np.zeros_like(t)) == 0.0
    assert _binned_run(np.array([]), np.array([])) == 0.0
    # Faz: kutu ortasında başlayan 2 saatlik blok tek fazda yalnız 1 tam kutu kaplar;
    # 15 dk kaydırılmış fazlardan biri 2 kutuyu (≥ %75 dolu) yakalar.
    assert BIN_PHASES == 4
    mid = np.zeros_like(t)
    mid[(t >= 2.5 / 24) & (t < 4.5 / 24)] = 2.0
    assert run0(t, mid) == 1.0
    assert _binned_run(t, mid) == 2.0


def test_bump_dchi2_recovers_injected_gaussian():
    from astrai.microlens.features import _bump_dchi2

    t = np.arange(0.0, 6.0, CADENCE_D)
    sig = np.full(t.size, 0.5)
    g = 3.0 * np.exp(-0.5 * ((t - 3.1) / 0.08) ** 2)  # akı tümseği
    r = g / sig
    gain = _bump_dchi2(t, r, sig, centres=[3.0])
    assert gain == pytest.approx(float(r @ r), rel=1e-3)  # tam modellenebilir: Δχ² = Σr²
    assert _bump_dchi2(t, -r, sig, centres=[3.0]) == pytest.approx(gain, rel=1e-6)  # çukur da
    noise = np.random.default_rng(0).normal(size=t.size)
    assert _bump_dchi2(t, noise, sig, centres=[1.0, 3.0, 5.0]) < 30.0
    assert _bump_dchi2(t, r, sig, centres=[]) == 0.0


@pytest.mark.parametrize("seed", [0, 1, 2])
@pytest.mark.parametrize("t_ray", [30.0, 36.03, 41.7])
def test_cosmic_ray_cannot_reach_binned_run(seed, t_ray):
    # Brief D: tek kozmik ışın noktası (100σ bile) binned_run_1h ≥ 3'e ulaşamaz; yalnız kendi
    # kutusunu etkiler (seed 1'in temiz eğrisinde gürültüden zaten 2'lik bir dizi var).
    lc = make_pspl(u0=0.1, tE=20.0, seed=seed)
    one = np.zeros(len(lc.t))
    one[int(np.argmin(np.abs(lc.t - t_ray)))] = 1.0
    d = _feat(_inject_sigma(lc, one, 100.0))
    assert _all_finite(d)
    assert d["binned_run_1h"] < MIN_BINNED_RUN
    assert d["binned_run_1h"] <= max(1.0, _feat(lc)["binned_run_1h"])


@pytest.mark.parametrize("seed", [0, 1, 2])
def test_two_hour_two_sigma_bump(seed):
    # 2 saatlik, nokta başına +2σ tümsek (~10 nokta, toplam S/N ≈ 6,3). 1 saatlik kutularda en
    # çok 2 tam kutu kaplar → binned_run_1h ≥ 2; brief'in istediği ≥ 3'e ulaşamaz (bkz. rapor).
    lc = make_pspl(u0=0.1, tE=20.0, seed=seed)
    d = _feat(_inject_sigma(lc, _box(lc, 40.013, 2.0), 2.0))
    assert d["binned_run_1h"] >= 2.0


@pytest.mark.parametrize("seed", [0, 1, 2])
def test_four_hour_two_sigma_bump_reaches_binned_gate(seed):
    # 4 saatlik +2σ tümsek her kutu fazında ≥ 3 tam kutu kaplar (kutu başına z ≈ 2·√5 ≈ 4,5).
    lc = make_pspl(u0=0.1, tE=20.0, seed=seed)
    clean = _feat(lc)
    d = _feat(_inject_sigma(lc, _box(lc, 40.013, 4.0), 2.0))
    assert d["binned_run_1h"] >= MIN_BINNED_RUN
    assert d["max_resid_run"] <= 3.0  # nokta başına 3σ dizisi bunu görmez
    assert d["exc_chi2_3h"] > clean["exc_chi2_3h"] + 15.0
    assert d["bump_dchi2"] > clean["bump_dchi2"] + 30.0


def test_planetary_v2_values():
    p, s = _feat(make_planetary()), _feat(make_pspl())
    assert p["exc_chi2_1h"] > 100.0 and p["exc_chi2_12h"] > p["exc_chi2_1h"]
    assert p["binned_run_1h"] >= 3.0
    assert p["bump_dchi2"] > 100.0
    assert s["exc_chi2_3h"] < 30.0 and s["bump_dchi2"] < 40.0 and s["binned_run_1h"] <= 2.0
    assert abs(s["robust_log_tE"] - np.log10(20.0)) < 0.03
    assert s["robust_at_bound"] == 0.0
    assert abs(s["dchi2_std_vs_robust"]) < 1e-3


def test_robust_fit_is_used_and_compared_on_same_points():
    from astrai.microlens.features import _residuals
    from astrai.microlens.fit import fit_pspl_robust

    lc = make_planetary()
    f = fit_pspl(lc)
    rob = fit_pspl_robust(lc, f)
    d = extract(lc, f, robust=rob)
    assert d == extract(lc, f)  # robust verilmezse aynısı burada hesaplanır
    r = _residuals(lc.t, lc.mag, lc.mag_err, rob)
    assert d["dchi2_std_vs_robust"] == pytest.approx((f.chi2 - float(r @ r)) / len(lc.t))
    assert d["robust_log_tE"] == pytest.approx(np.log10(rob.tE))
    same = extract(lc, f, robust=f)  # dayanıklı = standart → fark 0
    assert same["dchi2_std_vs_robust"] == 0.0 and same["robust_log_tE"] == same["log_tE"]


def test_robust_failure_falls_back_to_standard_fit(monkeypatch):
    from astrai.microlens import features as F
    from astrai.microlens.fit import _failed

    lc = make_planetary()
    f = fit_pspl(lc)
    monkeypatch.setattr(F, "fit_pspl_robust", lambda lc_, start=None, band=None: _failed(1.0, 10))
    d = extract(lc, f)
    assert _all_finite(d)
    assert d["robust_log_tE"] == d["log_tE"]
    assert d["robust_at_bound"] == float(f.at_bound)
    assert d["dchi2_std_vs_robust"] == 0.0
    assert d == extract(lc, f, robust=f)  # pencereli alanlar standart fit artıklarından


def test_v2_hand_made_fits_finite():
    # Elle kurulmuş tuhaf fitler (sönükleşme, tE = 500, kısa tE) v2 alanlarında da sonlu.
    dip = _dip()
    f0 = 10 ** (-0.4 * (20.0 - MAG_ZP))
    for lc, f in ((dip, PSPLFit(36.0, 0.3, 5.0, -0.2 * f0, 1.2 * f0, 1e5, 1e7, len(dip.t) - 5, True)),
                  (make_flat(), PSPLFit(36.0, 1.0, 500.0, 0.01 * f0, f0, 1000.0, 1100.0, 8563, True)),
                  (make_flat(), PSPLFit(36.0, 1.0, 0.05, 0.1 * f0, f0, 8600.0, 8700.0, 8563, True))):
        d = extract(lc, f)
        assert list(d) == FEATURE_NAMES and _all_finite(d)
