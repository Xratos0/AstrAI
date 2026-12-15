"""Sınıflandırıcı öznitelikleri: PSPL fiti + ışık eğrisi. Her değer sonlu (NaN/inf yok).

Hepsi yalnızca fitin kullandığı bantta (en çok noktalı bant) hesaplanır; çok bantlı eş
zamanlı epoklar dizi uzunluklarını şişirmez. lc.meta asla okunmaz. Mutlak parlaklık, taban
çizgisi uzunluğu ya da ham nokta sayısı öznitelik değildir (FalsePositives / RGES-PIT
kaynak sızıntısı); hepsi göreli ya da ölçekten bağımsızdır.
"""
from __future__ import annotations

import numpy as np

from astrai.microlens.cadence import near_season_edge, peak_coverage, season_windows
from astrai.microlens.fit import MAG_ZP, PSPLFit, _band_mask, _magnification
from astrai.microlens.schema import MLLightCurve

FEATURE_NAMES: list[str] = [
    "delta_chi2_per_dof", "log_tE", "u0", "blend_frac", "peak_snr", "asymmetry",
    "max_resid_run", "max_window_chi2", "peak_coverage", "near_edge",
    "eta_von_neumann", "skew_mag", "n_event_points", "chi2_dof",
]
# Olay yokken de hesaplanır (chi2_dof: kullanılamayan fitte χ²_düz/dof).
NON_FIT_FEATURES = ("eta_von_neumann", "skew_mag", "chi2_dof")

# Mutlak Δχ² kapısı: altında "olay yok", fit tabanlı alanlar 0. Δχ²/dof eğri uzunluğuna
# bağlıydı (46,5k noktada 0,01/dof = Δχ² < ~465; doğru fitlenmiş zayıf gerçek olayları
# siliyordu). Düz sentetik eğrilerde Δχ² ≈ 11–20.
NO_EVENT_DCHI2 = 50.0
RESID_SIGMA = 3.0  # max_resid_run eşiği (|r| > 3)
EVENT_SIGMA = 3.0  # n_event_points: gözlenen referans tabandan > 3σ parlak
# n_event_points / peak_snr referansı: [t0 ± tE] DIŞINDAKİ noktaların medyanı (gözlenen
# taban); dışarıda bundan az nokta varsa bandın tüm noktalarının medyanı. Fitin dışa
# uzatılmış fs + fb tabanı kullanılmaz: tE = 500'e dayanmış ya da eğilim fitlerinde gözlenen
# seviyenin çok altına düşüp her noktayı "olay noktası" sayıyordu.
MIN_REF_PTS = 20
# n_event_points = max(0, round(N_3σ − NOISE_TAIL_3SIGMA · N_pencere)): pencere içinde
# referanstan > 3σ parlak nokta sayısının, tek yanlı Gauss 3σ kuyruğu beklentisini
# (P(z > 3) ≈ 0,00135) aşan kısmı. Geniş pencerede (ör. tE = 500, 8,5k nokta) saf gürültü
# ~12 nokta verir; fazlalık ~0 olur. Dar pencerede (kısa olay) düzeltme ihmal edilebilir.
NOISE_TAIL_3SIGMA = 0.00135
WINDOW_DAYS = 1.0  # max_window_chi2 kayan pencere
# Daha az noktalı pencere sayılmaz: sezon/boşluk kenarındaki 3–9 noktalık pencerelerde tek
# nokta orana hükmeder (temiz PSPL'de 1,4 yerine 2,6). 12,1 dk kadansta tam pencere ~119 nokta.
MIN_WINDOW_PTS = 10
N_BRIGHTEST = 3  # peak_snr: en parlak 3 nokta
BLEND_FRAC_MAX = 10.0  # fs < 0 iken fs + fb → 0 sınırında patlamasın
WHITE_NOISE_ETA = 2.0  # varyans 0 ya da < 2 nokta: beyaz gürültü değeri (yapı yok)
_LN = 0.4 * np.log(10.0)


def extract(lc: MLLightCurve, fit: PSPLFit) -> dict[str, float]:
    """FEATURE_NAMES sırasıyla öznitelikler. Hata fırlatmaz; her değer sonlu float.

    Olay yok (fit yakınsamadı, parametre sonlu değil, dof ≤ 0, t0 ± tE penceresi tek bir
    float'a çöküyor ya da Δχ² < NO_EVENT_DCHI2): NON_FIT_FEATURES dışındaki tüm alanlar 0.
    chi2_dof her zaman hesaplanır: kullanılabilir fitte χ²/dof (Δχ² < 50 olsa da), aksi
    halde χ²_düz/dof (dof ≤ 0 ya da sonlu değilse 0). delta_chi2_per_dof öznitelik olarak
    kalır (Δχ²/dof), ama kapı değildir.

    n_event_points = max(0, round(N_3σ − 0,00135 · N_pencere)); N_pencere [t0 − tE, t0 + tE]
    içindeki bant noktaları, N_3σ bunlardan akısı gözlenen referans tabanı (pencere dışı
    medyan; < 20 nokta varsa tüm bandın medyanı) kendi σ'sının 3 katından fazla aşanlar.
    """
    m = _band_mask(lc, None)  # fit_pspl'in varsayılan bandı
    t, mag, err = lc.t[m], lc.mag[m], lc.mag_err[m]
    out = dict.fromkeys(FEATURE_NAMES, 0.0)
    out["eta_von_neumann"] = _eta(mag)
    out["skew_mag"] = _skew(mag)
    if fit.dof > 0:
        out["chi2_dof"] = (fit.chi2 if _usable(fit) else fit.chi2_flat) / fit.dof
    if _is_event(fit) and len(t) > 0:
        out.update(_fit_features(t, mag, err, fit, lc.band[m]))
    return {k: _finite(out[k]) for k in FEATURE_NAMES}


def _finite(x) -> float:
    """Son güvenlik ağı: açık korumalardan kaçan NaN/inf 0 olur."""
    x = float(x)
    return x if np.isfinite(x) else 0.0


def _usable(fit: PSPLFit) -> bool:
    """Fit kullanılabilir mi (Δχ² kapısından bağımsız)."""
    params = (fit.t0, fit.u0, fit.tE, fit.fs, fit.fb, fit.chi2, fit.chi2_flat)
    if not fit.converged or fit.dof <= 0 or not all(np.isfinite(p) for p in params):
        return False
    if fit.tE <= 0 or fit.u0 <= 0:
        return False
    # Pencere tek bir float'a çöküyorsa (ör. t0 = 1e17 ya da tE = 1e-15) peak_coverage
    # hi − lo = 0'a böler; böyle bir fit kullanılamaz.
    return bool(fit.t0 + fit.tE > fit.t0 - fit.tE)


def _is_event(fit: PSPLFit) -> bool:
    return _usable(fit) and fit.delta_chi2 >= NO_EVENT_DCHI2


def _flux_sigma(mag, err) -> tuple[np.ndarray, np.ndarray]:
    """fit.py ile aynı akı ve akı hatası (ağırlık w = 1/σ²)."""
    flux = 10.0 ** (-0.4 * (mag - MAG_ZP))
    return flux, flux * err * _LN


def _residuals(t, mag, err, fit: PSPLFit) -> np.ndarray:
    """Akı uzayında (gözlem − model)/σ; fit.py ile aynı model ve ağırlıklar (Σr² = fit.chi2).
    Pozitif = modelden parlak."""
    flux, sig = _flux_sigma(mag, err)
    model = fit.fs * _magnification(t, fit.t0, fit.u0, fit.tE) + fit.fb
    return (flux - model) / sig


def _fit_features(t, mag, err, fit: PSPLFit, band) -> dict[str, float]:
    flux, sig = _flux_sigma(mag, err)
    r = _residuals(t, mag, err, fit)
    win = np.abs(t - fit.t0) <= fit.tE
    base = fit.fs + fit.fb  # fitin büyütme 1'deki akısı (yalnızca blend_frac için)
    # fs + fb ≤ 0 fiziksel olmayan taban (yalnızca fs < 0'da olası)
    blend = min(max(fit.fb / base, 0.0), BLEND_FRAC_MAX) if base > 0.0 else BLEND_FRAC_MAX
    ref_flux, ref_mag = _reference(flux, mag, win)
    n_event = _excess_count(np.count_nonzero(win & (flux - ref_flux > EVENT_SIGMA * sig)),
                            np.count_nonzero(win))

    band_lc = MLLightCurve("", t, mag, err, band)
    return dict(
        delta_chi2_per_dof=fit.delta_chi2 / fit.dof,
        log_tE=np.log10(fit.tE),
        u0=fit.u0,
        blend_frac=blend,
        peak_snr=_peak_snr(mag, err, ref_mag),
        asymmetry=_asymmetry(t, r, win, fit.t0),
        max_resid_run=_max_run(r),
        max_window_chi2=_max_window_chi2(t, r),
        peak_coverage=peak_coverage(band_lc, fit.t0, fit.tE),
        near_edge=float(near_season_edge(fit.t0, season_windows(t))),
        n_event_points=float(n_event),
    )


def _excess_count(n_above: int, n_window: int) -> int:
    """max(0, round(n_above − NOISE_TAIL_3SIGMA · n_window)): gürültü beklentisini aşan
    3σ nokta sayısı (Python round, yarımda çifte yuvarlar)."""
    return max(0, round(n_above - NOISE_TAIL_3SIGMA * n_window))


def _reference(flux, mag, win) -> tuple[float, float]:
    """Gözlenen taban: pencere dışı noktaların medyan akısı ve medyan kadiri; dışarıda
    MIN_REF_PTS'ten az nokta varsa bandın tüm noktalarının medyanı."""
    out = ~win
    sel = out if np.count_nonzero(out) >= MIN_REF_PTS else np.ones_like(win)
    return float(np.median(flux[sel])), float(np.median(mag[sel]))


def _peak_snr(mag, err, base_mag: float) -> float:
    """(gözlenen taban mag − en parlak N_BRIGHTEST noktanın ortalaması) / medyan hata."""
    k = min(N_BRIGHTEST, len(mag))
    med_err = float(np.median(err))
    if k == 0 or med_err <= 0.0:
        return 0.0
    brightest = np.partition(mag, k - 1)[:k]
    return (base_mag - float(brightest.mean())) / med_err


def _asymmetry(t, r, win, t0: float) -> float:
    """log10 oranı: [t0 − tE, t0) ve (t0, t0 + tE] yanlarının nokta başına artık χ²'si.

    Nokta başına normalize edilir (tek yanlı boşluk asimetri gibi görünmesin) ve her yana
    beklenen değeri 1 olan bir sahte nokta eklenir: (Σr² + 1)/(n + 1). Boş yan (ör. zirve
    öncesi kesilmiş eğri) böylece sonlu ve nötr kalır.
    """
    r2 = r * r
    pre, post = win & (t < t0), win & (t > t0)
    q_pre = (float(r2[pre].sum()) + 1.0) / (np.count_nonzero(pre) + 1.0)
    q_post = (float(r2[post].sum()) + 1.0) / (np.count_nonzero(post) + 1.0)
    return float(np.log10(q_pre / q_post))


def _max_run(r) -> float:
    """|r| > RESID_SIGMA olan, aynı işaretli ardışık en uzun nokta dizisi (zaman sırası)."""
    s = (r > RESID_SIGMA).astype(np.int8) - (r < -RESID_SIGMA).astype(np.int8)
    if s.size == 0 or not s.any():
        return 0.0
    starts = np.flatnonzero(np.r_[True, s[1:] != s[:-1]])
    lens = np.diff(np.r_[starts, s.size])
    return float(lens[s[starts] != 0].max())


def _max_window_chi2(t, r) -> float:
    """[t_i, t_i + WINDOW_DAYS) pencerelerinde Σr² / n (beklenen değer n) en büyüğü.
    MIN_WINDOW_PTS'ten az noktalı pencereler sayılmaz; hiç pencere yoksa 0."""
    c = np.r_[0.0, np.cumsum(r * r)]
    i = np.arange(t.size)
    j = np.searchsorted(t, t + WINDOW_DAYS, side="left")
    n = j - i
    ok = n >= MIN_WINDOW_PTS
    if not ok.any():
        return 0.0
    return float(((c[j[ok]] - c[i[ok]]) / n[ok]).max())


def _eta(mag) -> float:
    """von Neumann η = ardışık farkların karesel ortalaması / varyans (beyaz gürültüde ≈ 2)."""
    if len(mag) < 2:
        return WHITE_NOISE_ETA
    var = float(np.var(mag))
    if not var > 0.0:
        return WHITE_NOISE_ETA
    return float(np.mean(np.diff(mag) ** 2)) / var


def _skew(mag) -> float:
    """Kadir dağılımının çarpıklığı (m3 / m2^1,5); varyans 0 ya da < 3 nokta → 0."""
    if len(mag) < 3:
        return 0.0
    d = mag - mag.mean()
    m2 = float(np.mean(d * d))
    if not m2 > 0.0:
        return 0.0
    return float(np.mean(d ** 3)) / m2 ** 1.5
