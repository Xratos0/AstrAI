"""Sınıflandırıcı öznitelikleri: PSPL fiti + ışık eğrisi. Her değer sonlu (NaN/inf yok).

Hepsi yalnızca fitin kullandığı bantta (en çok noktalı bant) hesaplanır; çok bantlı eş
zamanlı epoklar dizi uzunluklarını şişirmez. lc.meta asla okunmaz. Mutlak parlaklık, taban
çizgisi uzunluğu ya da ham nokta sayısı öznitelik değildir (FalsePositives / RGES-PIT
kaynak sızıntısı); hepsi göreli ya da ölçekten bağımsızdır.

Sürüm 2 (Tur 2) sürüm 1'in 14 alanını aynen korur (ad ve değer) ve dayanıklı PSPL fitinin
artıklarından 8 alan ekler; tanımlar `_v2_features` belgesinde.
"""
from __future__ import annotations

import numpy as np
from scipy.optimize import minimize

from astrai.microlens.cadence import near_season_edge, peak_coverage, season_windows
from astrai.microlens.fit import MAG_ZP, PSPLFit, _band_mask, _magnification, fit_pspl_robust
from astrai.microlens.schema import MLLightCurve

FEATURE_NAMES_V1: list[str] = [
    "delta_chi2_per_dof", "log_tE", "u0", "blend_frac", "peak_snr", "asymmetry",
    "max_resid_run", "max_window_chi2", "peak_coverage", "near_edge",
    "eta_von_neumann", "skew_mag", "n_event_points", "chi2_dof",
]
FEATURE_NAMES_V2_NEW: list[str] = [
    "exc_chi2_1h", "exc_chi2_3h", "exc_chi2_12h", "binned_run_1h", "bump_dchi2",
    "robust_log_tE", "robust_at_bound", "dchi2_std_vs_robust",
]
FEATURE_VERSION = 2
FEATURE_NAMES: list[str] = FEATURE_NAMES_V1 + FEATURE_NAMES_V2_NEW
FEATURE_NAMES_BY_VERSION: dict[int, list[str]] = {1: FEATURE_NAMES_V1, 2: FEATURE_NAMES}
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
# --- Sürüm 2 ---
# Olay bölgesi: |t − t0| ≤ max(REGION_TE_MULT · tE, REGION_MIN_DAYS), t0/tE dayanıklı fitten.
REGION_TE_MULT = 2.0
REGION_MIN_DAYS = 1.0
EXC_WINDOWS = (("exc_chi2_1h", 1.0 / 24.0), ("exc_chi2_3h", 3.0 / 24.0), ("exc_chi2_12h", 0.5))
EXC_MIN_PTS = 3
BIN_DAYS = 1.0 / 24.0  # binned_run_1h kutu genişliği
BIN_MIN_PTS = 2
BIN_SIGMA = 3.0
# Kutu fazı: kutular R'nin ilk noktasından j·BIN_DAYS/BIN_PHASES (j = 0..3) kaydırılarak dört kez
# kurulur, en uzun dizi alınır. Tek faz, kısa bir sapmayı iki kutuya bölüp kaçırabiliyor
# (2 saatlik tümsek en kötü fazda yalnız 1 tam kutu kaplar). Tek nokta her fazda tek kutudadır.
BIN_PHASES = 4
BUMP_MIN_WIDTH = 0.017  # gün; Gauss σ alt sınırı (≈ 2 × 12,1 dk kadans)
BUMP_MAX_WIDTH = 2.0  # gün
BUMP_CENTRE_RANGE = 1.0  # gün: merkez, aday merkezden en çok bu kadar kayar
BUMP_WIDTH_GRID = 8  # kaba genişlik taraması (log aralıklı)
BUMP_SUPPORT = 6.0  # tümsek, merkezden ±6σ içindeki noktalarda hesaplanır
_LN = 0.4 * np.log(10.0)


def extract(lc: MLLightCurve, fit: PSPLFit, robust: PSPLFit | None = None, *,
            version: int = FEATURE_VERSION) -> dict[str, float]:
    """Seçilen sürümün öznitelikleri (FEATURE_NAMES_BY_VERSION[version] sırasıyla). Hata
    fırlatmaz (bilinmeyen sürüm hariç: ValueError); her değer sonlu float.

    Olay yok (fit yakınsamadı, parametre sonlu değil, dof ≤ 0, t0 ± tE penceresi tek bir
    float'a çöküyor ya da Δχ² < NO_EVENT_DCHI2): NON_FIT_FEATURES dışındaki tüm alanlar 0
    (sürüm 2 alanları dahil; dayanıklı fit hiç yapılmaz).
    chi2_dof her zaman hesaplanır: kullanılabilir fitte χ²/dof (Δχ² < 50 olsa da), aksi
    halde χ²_düz/dof (dof ≤ 0 ya da sonlu değilse 0). delta_chi2_per_dof öznitelik olarak
    kalır (Δχ²/dof), ama kapı değildir.

    n_event_points = max(0, round(N_3σ − 0,00135 · N_pencere)); N_pencere [t0 − tE, t0 + tE]
    içindeki bant noktaları, N_3σ bunlardan akısı gözlenen referans tabanı (pencere dışı
    medyan; < 20 nokta varsa tüm bandın medyanı) kendi σ'sının 3 katından fazla aşanlar.

    `robust`: dayanıklı fit (fit_pspl_robust / fit_pspl_pair). Sürüm 2'de verilmezse ve olay
    varsa burada fit_pspl_robust(lc, fit) ile hesaplanır. Sürüm 1 onu hiç kullanmaz.
    """
    if version not in FEATURE_NAMES_BY_VERSION:
        raise ValueError(f"Bilinmeyen öznitelik sürümü: {version!r}")
    names = FEATURE_NAMES_BY_VERSION[version]
    m = _band_mask(lc, None)  # fit_pspl'in varsayılan bandı
    t, mag, err = lc.t[m], lc.mag[m], lc.mag_err[m]
    out = dict.fromkeys(FEATURE_NAMES, 0.0)
    out["eta_von_neumann"] = _eta(mag)
    out["skew_mag"] = _skew(mag)
    if fit.dof > 0:
        out["chi2_dof"] = (fit.chi2 if _usable(fit) else fit.chi2_flat) / fit.dof
    if _is_event(fit) and len(t) > 0:
        out.update(_fit_features(t, mag, err, fit, lc.band[m]))
        if version >= 2:
            if robust is None:
                robust = fit_pspl_robust(lc, fit)
            out.update(_v2_features(t, mag, err, fit, robust))
    return {k: _finite(out[k]) for k in names}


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


def is_event(fit: PSPLFit) -> bool:
    """Fit tabanlı alanlar (sürüm 2 dahil) hesaplanır mı: kullanılabilir fit ve Δχ² ≥ 50."""
    return _is_event(fit)


def robust_used(fit: PSPLFit, robust: PSPLFit | None) -> bool:
    """Sürüm 2 alanları dayanıklı fitten mi hesaplandı (False: olay yok ya da standart fite
    düşüldü). Meta veri; öznitelik değil."""
    return robust is not None and _is_event(fit) and _usable(robust)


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


# --------------------------------------------------------------------------- #
# Sürüm 2: dayanıklı fit artıklarından pencereli öznitelikler
# --------------------------------------------------------------------------- #

def _v2_features(t, mag, err, fit: PSPLFit, robust: PSPLFit) -> dict[str, float]:
    """Sürüm 2 alanları (fit bandında; r = (akı − model)/σ, model dayanıklı fit).

    Dayanıklı fit kullanılamıyorsa (_usable değil) yerine standart fit kullanılır ve
    robust_log_tE = log_tE, robust_at_bound = standart fitin at_bound'u,
    dchi2_std_vs_robust = 0 olur.

    Olay bölgesi R: |t − t0| ≤ max(2·tE, 1 gün) (kullanılan fitin t0/tE'si); pencereli tüm
    alanlar yalnız R içindeki noktalarla hesaplanır.

    - exc_chi2_1h / _3h / _12h: R içindeki her t_i için [t_i, t_i + W) penceresi (W = 1/24,
      3/24, 0,5 gün), yalnız ≥ 3 noktalı pencereler; değer Σr² − n (gürültü beklentisini aşan
      χ²). Öznitelik max(0, pencerelerin en büyüğü); pencere yoksa 0.
    - binned_run_1h: R'nin ilk noktasından başlayan 1 saatlik kutular; ≥ 2 noktalı kutularda
      z = ortalama(r)·√n. |z| > 3 ve aynı işaretli, kutu indisi ardışık (k, k+1, …) en uzun dizi.
      Boş ya da tek noktalı kutu diziyi keser. Kutular 0, 15, 30, 45 dk kaydırılarak dört fazda
      kurulur; en uzun dizi alınır. Tek nokta her fazda yalnız bir kutuyu etkiler.
    - bump_dchi2: modele a·exp(−(t − c)²/(2w²)) akı tümseği/çukuru eklemenin Δχ² kazancı
      (PSPL sabit; a kapalı formda, kazanç (Σ r·h)² / Σ h², h = G/σ). w ∈ [max(0,017 gün,
      2 × medyan kadans), 2 gün]; c, üç exc penceresinin en iyilerinin merkezlerinden en çok
      1 gün kayar; her aday için kaba genişlik taraması + Nelder-Mead (c, log w) cilası.
    - robust_log_tE = log10(tE_dayanıklı); robust_at_bound = dayanıklı fitin at_bound'u (0/1).
    - dchi2_std_vs_robust = (χ²_standart − χ²_dayanıklı) / N, ikisi de aynı N bant noktasında
      düz Σr² (standart fit düz χ²'yi en küçükler, bu yüzden genelde ≤ 0; büyüklüğü, kısa bir
      sapmanın standart fiti ne kadar çektiğini ölçer).
    """
    use_robust = _usable(robust)
    use = robust if use_robust else fit
    flux, sig = _flux_sigma(mag, err)
    r = _residuals(t, mag, err, use)
    half = max(REGION_TE_MULT * use.tE, REGION_MIN_DAYS)
    reg = np.abs(t - use.t0) <= half
    tr, rr, sr = t[reg], r[reg], sig[reg]

    out: dict[str, float] = {}
    centres = []
    for name, width in EXC_WINDOWS:
        val, centre = _exc_window(tr, rr, width)
        out[name] = val
        if centre is not None:
            centres.append(centre)
    out["binned_run_1h"] = _binned_run(tr, rr)
    w_min = BUMP_MIN_WIDTH
    if t.size > 1:
        w_min = max(BUMP_MIN_WIDTH, 2.0 * float(np.median(np.diff(t))))
    out["bump_dchi2"] = _bump_dchi2(tr, rr, sr, centres, w_min=w_min)
    if use_robust:
        out["robust_log_tE"] = float(np.log10(robust.tE))
        out["robust_at_bound"] = float(bool(robust.at_bound))
        out["dchi2_std_vs_robust"] = (fit.chi2 - robust.chi2) / t.size
    else:
        out["robust_log_tE"] = float(np.log10(fit.tE))
        out["robust_at_bound"] = float(bool(fit.at_bound))
        out["dchi2_std_vs_robust"] = 0.0
    return out


def _exc_window(t, r, width: float) -> tuple[float, float | None]:
    """(max(0, en büyük Σr² − n), o pencerenin merkez zamanı). [t_i, t_i + width) pencereleri,
    yalnız ≥ EXC_MIN_PTS noktalı olanlar. Pencere yoksa ya da fazlalık ≤ 0 ise (0, None)."""
    if t.size < EXC_MIN_PTS:
        return 0.0, None
    c = np.r_[0.0, np.cumsum(r * r)]
    i = np.arange(t.size)
    j = np.searchsorted(t, t + width, side="left")
    n = j - i
    ok = n >= EXC_MIN_PTS
    if not ok.any():
        return 0.0, None
    vals = np.where(ok, c[j] - c[i] - n, -np.inf)
    k = int(np.argmax(vals))
    best = float(vals[k])
    if not best > 0.0:
        return 0.0, None
    return best, 0.5 * float(t[k] + t[j[k] - 1])


def _exc_chi2(t, r, width: float) -> float:
    return _exc_window(t, r, width)[0]


def _binned_run(t, r) -> float:
    """1 saatlik kutularda |z| > BIN_SIGMA, aynı işaretli, ardışık kutu indisli en uzun dizi;
    BIN_PHASES kutu fazının en büyüğü."""
    if t.size == 0:
        return 0.0
    return max(_binned_run_phase(t, r, j * BIN_DAYS / BIN_PHASES) for j in range(BIN_PHASES))


def _binned_run_phase(t, r, offset: float) -> float:
    k = np.floor((t - t[0] + offset) / BIN_DAYS).astype(np.int64)
    kk, inv, cnt = np.unique(k, return_inverse=True, return_counts=True)
    z = np.bincount(inv, weights=r) / np.sqrt(cnt)
    sign = np.where(cnt >= BIN_MIN_PTS, (z > BIN_SIGMA).astype(int) - (z < -BIN_SIGMA).astype(int), 0)
    q = sign != 0
    if not q.any():
        return 0.0
    kq, sq = kk[q], sign[q]
    brk = np.r_[True, (np.diff(kq) != 1) | (sq[1:] != sq[:-1])]
    starts = np.flatnonzero(brk)
    return float(np.diff(np.r_[starts, kq.size]).max())


def _bump_gain(t, r, sig, c: float, w: float) -> float:
    lo, hi = np.searchsorted(t, [c - BUMP_SUPPORT * w, c + BUMP_SUPPORT * w])
    if hi <= lo:
        return 0.0
    h = np.exp(-0.5 * ((t[lo:hi] - c) / w) ** 2) / sig[lo:hi]
    hh = float(h @ h)
    if not hh > 0.0:
        return 0.0
    rh = float(r[lo:hi] @ h)
    return rh * rh / hh


def _bump_dchi2(t, r, sig, centres, w_min: float = BUMP_MIN_WIDTH) -> float:
    """Gauss tümsek/çukur eklemenin en büyük Δχ² kazancı (bkz. _v2_features). ≥ 0."""
    if t.size == 0 or len(centres) == 0:
        return 0.0
    w_max = max(BUMP_MAX_WIDTH, w_min)
    lw_lo, lw_hi = np.log10(w_min), np.log10(w_max)
    widths = np.logspace(lw_lo, lw_hi, BUMP_WIDTH_GRID)
    best = 0.0
    for c0 in centres:
        c_lo = max(c0 - BUMP_CENTRE_RANGE, float(t[0]))
        c_hi = min(c0 + BUMP_CENTRE_RANGE, float(t[-1]))
        if c_hi < c_lo:
            continue
        g0 = [(_bump_gain(t, r, sig, c0, w), w) for w in widths]
        gain0, w0 = max(g0)
        best = max(best, gain0)

        def neg(x):
            return -_bump_gain(t, r, sig, float(np.clip(x[0], c_lo, c_hi)),
                               10.0 ** float(np.clip(x[1], lw_lo, lw_hi)))

        x0 = np.array([np.clip(c0, c_lo, c_hi), np.log10(w0)])
        step = np.array([max(0.5 * w0, 1e-3), 0.15])
        simplex = np.array([x0, x0 + [step[0], 0.0], x0 + [0.0, -step[1]]])
        res = minimize(neg, x0, method="Nelder-Mead",
                       bounds=[(c_lo, c_hi), (lw_lo, lw_hi)],
                       options=dict(initial_simplex=simplex, xatol=1e-4, fatol=1e-3, maxfev=200))
        if np.isfinite(res.fun):
            best = max(best, -float(res.fun))
    return best
