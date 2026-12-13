import gc
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import warnings
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from astropy.timeseries import BoxLeastSquares
import lightkurve as lk
import emcee
import corner
from astrai.core import legacy as _legacy
from catalog_engine import get_stellar_parameters, normalize_target_name

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def limb_darkened_transit_flux(t, t0, rp_rs, duration, b=0.3, u1=0.4, u2=0.26):
    """
    Fiziksel Kuadratik Kenar Kararmalı (Quadratic Limb-Darkened) Küresel Gezegen Geçiş Modeli.
    Mandel & Agol (2002) küçük gezegen ve tam örtülme geometrisi analitik yaklaşımı.
    Parametreler:
      t        : Faz zaman dizisi (Gün)
      t0       : Geçiş merkezi zamanı (Gün)
      rp_rs    : Gezegen / Yıldız yarıçap oranı (Rp / R*)
      duration : Toplam geçiş süresi T_14 (Gün)
      b        : Etki parametresi (Impact parameter, 0 <= b < 1 + rp_rs)
      u1, u2   : Kuadratik kenar kararması katsayıları
    """
    flux = np.ones_like(t, dtype=np.float64)
    k = max(1e-4, float(rp_rs))
    b_val = np.clip(float(b), 0.0, 0.98)
    dur = max(1e-3, float(duration))

    # Merkezden normalize dikey mesafe z(t) hesabı:
    # Geçiş başlangıcı/bitişinde (dt = dur/2) z = 1 + k olur.
    half_dur = dur / 2.0
    dt = np.abs(t - t0)

    in_mask = dt < half_dur
    if not np.any(in_mask):
        return flux

    # Yatay projeksiyon x(t): dt = half_dur iken x_max = sqrt((1+k)^2 - b^2)
    x_max_sq = max(1e-6, (1.0 + k) ** 2 - b_val ** 2)
    x_norm = (dt[in_mask] / half_dur) * np.sqrt(x_max_sq)
    z = np.sqrt(b_val ** 2 + x_norm ** 2)

    # Kenar kararması (Quadratic Limb Darkening: I(mu) = 1 - u1*(1-mu) - u2*(1-mu)^2)
    # Normalizasyon faktörü: toplam yıldız akısı integrali
    norm_factor = 1.0 - (u1 / 3.0) - (u2 / 6.0)
    r_eff = np.clip(z, 0.0, 0.999)
    mu = np.sqrt(1.0 - r_eff ** 2)
    specific_intensity = (1.0 - u1 * (1.0 - mu) - u2 * ((1.0 - mu) ** 2)) / max(1e-4, norm_factor)

    # Kesişen iki dairenin (yıldız diski R=1 ve gezegen diski r=k) örtülme alanı oranı
    overlap = np.zeros_like(z)

    # 1. Tam geçiş (Gezegen diski tamamen yıldız diskinin içinde: z <= 1 - k)
    full_mask = z <= (1.0 - k)
    overlap[full_mask] = k ** 2

    # 2. Kısmi geçiş (Ingress / Egress: 1 - k < z < 1 + k)
    part_mask = (z > (1.0 - k)) & (z < (1.0 + k))
    if np.any(part_mask):
        zp = z[part_mask]
        # Dairesel kesişim alanı (Mandel & Agol denklem 2)
        kap0 = np.arccos(np.clip((k ** 2 + zp ** 2 - 1.0) / (2.0 * k * zp), -1.0, 1.0))
        kap1 = np.arccos(np.clip((1.0 - k ** 2 + zp ** 2) / (2.0 * zp), -1.0, 1.0))
        root_term = np.maximum(0.0, (4.0 * (zp ** 2) - (1.0 + zp ** 2 - k ** 2) ** 2) / 4.0)
        overlap[part_mask] = (1.0 / np.pi) * ((k ** 2) * kap0 + kap1 - np.sqrt(root_term))

    flux[in_mask] = 1.0 - overlap * specific_intensity
    return flux


def estimate_limb_darkening(teff):
    """Yıldız etkin sıcaklığına (Teff) göre yaklaşık Kepler/TESS kuadratik kenar kararması katsayıları."""
    if teff >= 6500:
        return 0.28, 0.32
    elif teff >= 5200:
        return 0.40, 0.26
    elif teff >= 4000:
        return 0.55, 0.18
    else:
        return 0.45, 0.30




SNR_THRESHOLD = 7.1  # Kepler/TESS standart tespit eşiği
PLATE_SCALE_ARCSEC = {"Kepler": 3.98, "TESS": 21.0}
CENTROID_ARCSEC_LIMIT = {"Kepler": 0.40, "TESS": 2.00}
UNTESTED = "TEST EDİLEMEDİ"
# Yapısal karar kayıtları (vetting.vetting_checks) eşikleri buradan okur; elle kopyalanmaz.
ODD_EVEN_SIGMA_LIMIT = 3.0       # tek-çift derinlik farkı anlamlılığı (Kepler DV standart kuralı)
SECONDARY_SIGMA_LIMIT = 3.0      # faz 0.5 ikincil tutulma anlamlılığı
SECONDARY_RATIO_LIMIT = 0.10     # ikincil/birincil derinlik oranı alt sınırı


def a_over_rstar(period_days, m_star, r_star):
    """Kepler 3. yasası: a/R* (dairesel yörünge, gezegen kütlesi ihmal)."""
    a_au = (max(m_star, 1e-3) * (period_days / 365.25) ** 2) ** (1.0 / 3.0)
    return a_au * 215.032 / max(r_star, 1e-3)


def t14_days(period, a_rs, k, b):
    """Toplam geçiş süresi T14 (Seager & Mallén-Ornelas 2003, dairesel yörünge)."""
    a_rs = max(float(a_rs), 1.0 + 1e-6)
    sin_i = np.sqrt(max(1e-12, 1.0 - (b / a_rs) ** 2))
    arg = np.sqrt(max(0.0, (1.0 + k) ** 2 - b ** 2)) / (a_rs * sin_i)
    return float(period / np.pi * np.arcsin(min(1.0, arg)))


def center_depth(k, b, u1, u2):
    """Geçiş ortasındaki derinlik: k² · I(μ) / <I>, μ = √(1 − b²)."""
    b = np.clip(b, 0.0, 0.999)
    mu = np.sqrt(1.0 - b ** 2)
    intensity = 1.0 - u1 * (1.0 - mu) - u2 * (1.0 - mu) ** 2
    return k ** 2 * intensity / (1.0 - u1 / 3.0 - u2 / 6.0)


def fit_transit(t, f, period, duration_guess, depth_guess, stellar, u1, u2, seed=None,
                nwalkers=32, nsteps=1500, burn=500, exposure_time=0.0):
    """Faz katlanmış veriye yıldız yoğunluğu kısıtlı MCMC uydurma.

    Parametreler θ = (t0, k=Rp/R*, b, ln a/R*). Süre bağımsız değildir: T14(P, a/R*, k, b)'den türetilir.
    a/R* için katalog yoğunluğundan Gauss önsel (katalog yoksa geniş önsel).
    exposure_time (gün): pozlama süresi. Kepler uzun kadansta (29.4 dk) model pozlama boyunca
    ortalanır (Kipping 2010 supersampling); aksi halde kısa geçişler V şeklinde görünüp sıyırma sanılır.
    """
    n_sub = 7 if exposure_time >= 0.005 else 1
    sub_offsets = ((np.arange(n_sub) + 0.5) / n_sub - 0.5) * exposure_time
    t = np.asarray(t, dtype=float)
    f = np.asarray(f, dtype=float)
    ok = np.isfinite(t) & np.isfinite(f)
    t, f = t[ok], f[ok]
    rng = np.random.default_rng(seed)

    m_star = float(stellar.get("mass_smass") or 1.0)
    r_star = float(stellar.get("radius_srad") or 1.0)
    ln_a_exp = np.log(a_over_rstar(period, m_star, r_star))
    sigma_ln_a = 0.7 if stellar.get("is_fallback") else 0.25

    out = np.abs(t) > 0.65 * duration_guess
    sigma = _robust_std(f[out]) if np.sum(out) > 10 else _robust_std(f)
    sigma = max(float(sigma) if np.isfinite(sigma) else 1e-3, 1e-6)

    # Hız için: geçiş içi noktaların hepsi + geçiş dışından örnek (en fazla 2000 nokta)
    near = np.abs(t) < 1.2 * duration_guess
    w_fit = None  # nokta başına ağırlık (kutulanmış veride kutudaki nokta sayısı)
    if np.sum(near) > 5000:
        # Kısa periyot / uzun geçiş: katlanmış veride on binlerce geçiş-içi nokta. Hepsini fazda ince
        # kutulara topla (kutu hatası σ/√n); kutu genişliği giriş süresinin ve pozlamanın çok altında
        width = max(min(duration_guess / 100.0, exposure_time / 4.0 if exposure_time > 0 else 1.0), 2e-4)
        idx = np.floor((t - t.min()) / width).astype(int)
        n = np.bincount(idx)
        keep = n > 0
        t_fit = (np.bincount(idx, weights=t)[keep] / n[keep])
        f_fit = (np.bincount(idx, weights=f)[keep] / n[keep])
        w_fit = n[keep].astype(float)
    elif t.size > 2000:
        far_idx = np.flatnonzero(~near)
        n_far = max(0, 2000 - int(np.sum(near)))
        far_keep = rng.choice(far_idx, size=min(n_far, far_idx.size), replace=False) if n_far else []
        sel = np.zeros(t.size, bool)
        sel[near] = True
        sel[far_keep] = True
        t_fit, f_fit = t[sel], f[sel]
    else:
        t_fit, f_fit = t, f
    t0_lim = max(0.02, 0.5 * duration_guess)

    # f0: geçiş dışı taban akısı (düzleştirme sonrası tam 1.0 olmayabilir); serbest parametre
    f0_guess = float(np.median(f[out])) if np.sum(out) > 10 else 1.0

    def model(theta, tt):
        t0, k, b, ln_a, f0 = theta
        dur = t14_days(period, np.exp(ln_a), k, b)
        if n_sub == 1:
            return f0 * limb_darkened_transit_flux(tt, t0, k, dur, b, u1, u2)
        sub_t = (tt[:, None] + sub_offsets[None, :]).ravel()
        flux = limb_darkened_transit_flux(sub_t, t0, k, dur, b, u1, u2)
        return f0 * flux.reshape(tt.size, n_sub).mean(axis=1)

    def log_prob(theta):
        t0, k, b, ln_a, f0 = theta
        if not (abs(t0) < t0_lim and 0.003 < k < 0.5 and 0.0 <= b < 0.98 and np.exp(ln_a) > 1.0 + k
                and abs(f0 - 1.0) < 0.02):
            return -np.inf
        resid = (f_fit - model(theta, t_fit)) / sigma
        chi2 = np.sum(resid ** 2) if w_fit is None else np.sum(w_fit * resid ** 2)
        return -0.5 * chi2 - 0.5 * ((ln_a - ln_a_exp) / sigma_ln_a) ** 2

    # Başlangıç: birkaç b değerinden en iyisi
    from scipy.optimize import minimize
    k0 = float(np.clip(np.sqrt(max(depth_guess, 1e-6)), 0.005, 0.45))
    # Katalog a/R* yörüngeyi yıldızın içine koyabilir (ör. dev yıldızda kısa periyot); başlangıç
    # noktası yine de geçerli bölgede olmalı, yoksa optimizasyon ve yürüyücü kurulumu ilerleyemez
    ln_a_start = max(ln_a_exp, float(np.log(1.5 + k0)))
    best = None
    for b0 in (0.1, 0.5, 0.8):
        x0 = np.array([0.0, k0, b0, ln_a_start, f0_guess])
        r = minimize(lambda th: -log_prob(th) if np.isfinite(log_prob(th)) else 1e25, x0, method="Nelder-Mead",
                     options={"maxiter": 4000, "xatol": 1e-7, "fatol": 1e-3})
        if best is None or r.fun < best.fun:
            best = r
    p0 = best.x
    scale = np.array([1e-3, 0.02 * p0[1], 0.02, 0.02, 0.1 * sigma / np.sqrt(max(1.0, t_fit.size if w_fit is None else float(w_fit.sum())))])
    if not np.isfinite(log_prob(p0)):
        raise ValueError("MCMC başlangıç noktası fiziksel sınırların dışında")
    pos = []
    for _ in range(500 * nwalkers):  # üst sınır: geçersiz bölgede sonsuz döngüye girmesin
        if len(pos) >= nwalkers:
            break
        trial = p0 + scale * rng.standard_normal(5)
        trial[2] = abs(trial[2])
        if np.isfinite(log_prob(trial)):
            pos.append(trial)
    if len(pos) < nwalkers:
        raise ValueError(f"MCMC yürüyücüleri başlatılamadı ({len(pos)}/{nwalkers} geçerli nokta)")

    sampler = emcee.EnsembleSampler(nwalkers, 5, log_prob)
    sampler.run_mcmc(np.array(pos), nsteps, progress=False)
    samples = sampler.get_chain(discard=burn, thin=2, flat=True)

    t0_s, k_s, b_s, a_s = samples[:, 0], samples[:, 1], samples[:, 2], np.exp(samples[:, 3])
    dur_s = np.array([t14_days(period, a, k, b) for a, k, b in zip(a_s, k_s, b_s)])
    depth_s = center_depth(k_s, b_s, u1, u2)
    q = lambda x: np.percentile(x, [16, 50, 84])
    d16, d50, d84 = q(depth_s)
    inc_s = np.degrees(np.arccos(np.clip(b_s / a_s, 0, 1)))
    b16, b50, b84 = q(b_s)
    k16, k50, k84 = q(k_s)
    a16, a50, a84 = q(a_s)
    u16, u50, u84 = q(dur_s)
    i16, i50, i84 = q(inc_s)
    med = {name: float(np.median(x)) for name, x in
           (("t0", t0_s), ("rp_rs", k_s), ("b", b_s), ("a_rs", a_s), ("duration", dur_s))}
    return {
        **med,
        "rp_rs_err_plus": float(k84 - k50),
        "rp_rs_err_minus": float(k50 - k16),
        "a_rs_err_plus": float(a84 - a50),
        "a_rs_err_minus": float(a50 - a16),
        "duration_err_plus": float(u84 - u50),  # gün
        "duration_err_minus": float(u50 - u16),
        "depth": float(d50),
        "depth_err_plus": float(d84 - d50),
        "depth_err_minus": float(d50 - d16),
        "inclination_deg": float(i50),  # hata çubuklarının merkezi (arccos(medyan b / medyan a) değil)
        "b_err_plus": float(b84 - b50),
        "b_err_minus": float(b50 - b16),
        "inclination_err_plus": float(i84 - i50),
        "inclination_err_minus": float(i50 - i16),
        "a_rs_prior": float(np.exp(ln_a_exp)),
        "f0": float(np.median(samples[:, 4])),
        "sigma_point": sigma,
        "corner_samples": np.column_stack([t0_s, k_s, dur_s, b_s]),
        "acceptance": float(np.mean(sampler.acceptance_fraction)),
    }


_DOWNLOAD_LOCK = threading.Lock()


def _restore(stream, fallback):
    return stream if not getattr(stream, "closed", False) else fallback


class _NullWriter:
    """Hiç kapanmayan, iş parçacıkları arasında paylaşılan boş çıktı akışı."""
    encoding = "utf-8"
    closed = False

    def write(self, s):
        return len(s)

    def flush(self):
        pass

    def isatty(self):
        return False


_NULL_OUT = _NullWriter()


def _download_unsuppressed(row, **kwargs):
    """lightkurve'ün @suppress_stdout dekoratörünü atlayarak indirir.

    Dekoratör her çağrıda kendi devnull'unu açıp sys.stdout'a atar ve kapatır; iş parçacıklarında iç içe
    geçince bir iş parçacığı diğerinin kapattığı akışa yazar ("I/O operation on closed file") ve indirme
    başarısız sayılır. Paralel bölümde sys.stdout zaten _NULL_OUT olduğundan susturma gereksizdir."""
    inner = getattr(type(row).download, "__wrapped__", None)
    return inner(row, **kwargs) if inner is not None else row.download(**kwargs)


def _say(msg):
    """Güvenli yazdırma: lightkurve sys.stdout'u kapatmış ya da cp1252'ye çevirmiş olabilir."""
    try:
        print(msg)
    except (ValueError, UnicodeError):
        pass


def _segment_start(lc):
    t = np.asarray(lc.time.value, dtype=float)
    return float(np.nanmin(t)) if t.size and np.any(np.isfinite(t)) else float("inf")


def fetch_light_curves(target, download_dir=None):
    """NASA MAST'tan ışık eğrisi segmentlerini (çeyrek/sektör) indirir. (segmentler, misyon) döndürür."""
    max_segments = int(os.getenv("ASTRAI_MAX_SEGMENTS", "20"))
    # Kepler: yalnızca 30 dk uzun kadans (kısa kadans aynı çeyreği tekrarlar ve çok büyüktür)
    search_lc = lk.search_lightcurve(target, mission="Kepler", author="Kepler", exptime="long")
    mission = "Kepler"
    if len(search_lc) == 0:
        search_lc = lk.search_lightcurve(target, mission="TESS", author="SPOC", exptime=120)
        if len(search_lc) == 0:
            search_lc = lk.search_lightcurve(target, mission="TESS")
        mission = "TESS"
    if len(search_lc) == 0:
        raise ValueError(f"HATA: '{target}' için arşivde uygun ışık eğrisi bulunamadı.")
    fetch_count = min(max_segments, len(search_lc))
    rows = [search_lc[i] for i in range(fetch_count)]

    def _download(i):
        # İş parçacığında print yok: sys.stdout yarış nedeniyle kapalı/farklı kodlamalı olabilir
        try:
            if download_dir is None:
                return rows[i].download(download_dir=None), None
            # Aynı yıldızın çeyrekleri aynı astroquery dizin adını paylaşır; segment başına alt dizin
            return _download_unsuppressed(rows[i], download_dir=os.path.join(download_dir, f"seg{i:02d}")), None
        except Exception as err:
            return None, repr(err)

    # lightkurve'ün suppress_stdout dekoratörü sys.stdout'u iş parçacığı güvenli olmayan şekilde değiştirir.
    # Tek seferde tek indirme bölümü + akış geri yükleme. download_dir yoksa (paylaşılan lightkurve önbelleği)
    # sıralı, varsa 4 iş parçacığıyla paralel indirilir.
    with _DOWNLOAD_LOCK:
        saved_out, saved_err = sys.stdout, sys.stderr
        try:
            if download_dir is None:
                results = [_download(i) for i in range(fetch_count)]
            else:
                sys.stdout = _NULL_OUT  # tüm iş parçacıkları için tek, kapanmayan susturucu
                with ThreadPoolExecutor(max_workers=4) as pool:
                    results = list(pool.map(_download, range(fetch_count)))
        finally:
            sys.stdout = _restore(saved_out, sys.__stdout__)
            sys.stderr = _restore(saved_err, sys.__stderr__)
        downloaded = [r[0] for r in results]
        # Başarısız segmentler bir kez, sıralı olarak yeniden denenir (kısmi veri döndürülmez)
        failed = []
        for i, (lc, err) in enumerate(results):
            if lc is None:
                _say(f"[!] Segment {i} indirilemedi ({err}); yeniden deneniyor.")
                if download_dir is not None:  # yarım/bozuk dosya yeniden okunmasın
                    shutil.rmtree(os.path.join(download_dir, f"seg{i:02d}"), ignore_errors=True)
                lc, err = _download(i)
                downloaded[i] = lc
                if lc is None:
                    failed.append((i, err))
                sys.stdout = _restore(sys.stdout, sys.__stdout__)
                sys.stderr = _restore(sys.stderr, sys.__stderr__)
    if failed:
        detay = "; ".join(f"#{i}: {e}" for i, e in failed)
        raise RuntimeError(f"HATA: '{target}' için {len(failed)}/{fetch_count} segment indirilemedi ({detay}).")
    segments = downloaded
    _say(f"-> {mission}: {fetch_count}/{len(search_lc)} veri segmenti indirildi.")
    segments.sort(key=_segment_start)
    return segments, mission


def fetch_tpf(target, mission):
    try:
        search_tpf = lk.search_targetpixelfile(target, mission=mission)
        if len(search_tpf) > 0:
            return search_tpf[0].download()
    except Exception as tpf_err:
        print(f"[!] TPF indirme uyarısı ({tpf_err}). 2D görsel atlanıyor.")
    return None


def _stitch(segments):
    if len(segments) == 1:
        return segments[0].normalize() if np.nanmedian(segments[0].flux.value) > 10 else segments[0]
    return lk.LightCurveCollection(segments).stitch()


def _clean(lc):
    # Sadece yukarı yönlü (flare/kozmik ışın) aykırı değerleri sil; aşağı yönlü derin geçişleri koru
    return lc.remove_nans().remove_outliers(sigma_upper=4.0, sigma_lower=25.0)


def _window_length(time_vals):
    n_pts = len(time_vals)
    dt_median = float(np.median(np.diff(time_vals))) if n_pts > 2 else 0.0204
    win_len = int(round(1.8 / max(1e-4, dt_median)))
    if win_len % 2 == 0:
        win_len += 1
    return int(np.clip(win_len, 31, max(33, (n_pts // 3) * 2 - 1)))


def _flatten(clean_lc, mask=None):
    win_len = _window_length(clean_lc.time.value)
    if mask is None:
        return clean_lc.flatten(window_length=win_len, polyorder=2)
    return clean_lc.flatten(window_length=win_len, polyorder=2, mask=mask)


def prepare_light_curve(lc):
    """Temizlenmiş ve düzleştirilmiş ışık eğrisi."""
    return _flatten(_clean(lc))


def _phase(time_vals, period, t0):
    return ((time_vals - t0 + 0.5 * period) % period) - 0.5 * period


def _robust_std(x):
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    if x.size < 2:
        return np.nan
    return float(1.4826 * np.median(np.abs(x - np.median(x))))


# Periyot araması bantları
SHORT_BAND_MAX_PERIOD = 20.0      # gün; kısa periyotlar en fazla 400 günlük veride aranır
SHORT_BAND_MAX_BASELINE = 400.0
LONG_BAND_BIN_DAYS = 2.0 / 24.0   # uzun periyot bandı 2 saatlik bloklara indirgenir
SHORT_DURATIONS = np.geomspace(0.02, 0.30, 8)
LONG_DURATIONS = np.geomspace(0.08, 0.80, 8)
MIN_TRANSITS_SHORT = 2
MIN_TRANSITS_LONG = 3              # Kepler TPS standardı: uzun periyotta en az 3 geçiş


def _period_grid(pmin, pmax, baseline, oversample=1.0):
    """Ofir (2014) tipi ızgara: P^(-1/3) eşit aralıklı.

    Faz uyumu koşulu dlnP = T_min(P) / baseline, T_min(P) = 0.18 gün·(P/365)^(1/3)
    (Güneş benzeri yıldızda merkezi geçiş süresinin ~1/3'ü) -> x = P^(-1/3) adımı sabittir.
    """
    if pmax <= pmin:
        return np.array([])
    c = 0.18 / 365.0 ** (1.0 / 3.0)
    step = c / (3.0 * baseline * oversample)
    x = np.arange(pmax ** (-1.0 / 3.0), pmin ** (-1.0 / 3.0), step)
    return np.sort(x ** -3.0)


def _arrays(flat_lc):
    t = np.asarray(flat_lc.time.value, dtype=float)
    f = np.asarray(flat_lc.flux.value, dtype=float)
    dy = None
    if getattr(flat_lc, "flux_err", None) is not None:
        dy = np.asarray(flat_lc.flux_err.value, dtype=float)
    ok = np.isfinite(t) & np.isfinite(f)
    t, f = t[ok], f[ok]
    sigma = _robust_std(f)
    if dy is None or not np.all(np.isfinite(dy[ok])) or np.any(dy[ok] <= 0):
        dy = np.full_like(f, sigma if np.isfinite(sigma) and sigma > 0 else 1e-3)
    else:
        dy = dy[ok]
    order = np.argsort(t)
    return t[order], f[order], dy[order]


def _bin(t, f, dy, width):
    idx = np.floor((t - t[0]) / width).astype(int)
    counts = np.bincount(idx)
    keep = counts > 0
    tb = (np.bincount(idx, weights=t)[keep]) / counts[keep]
    fb = (np.bincount(idx, weights=f)[keep]) / counts[keep]
    sigma = float(np.median(dy))
    return tb, fb, sigma / np.sqrt(counts[keep])


_BLS_WORKERS = max(1, min(8, os.cpu_count() or 1))
_BLS_POOL = None
_BLS_POOL_LOCK = threading.Lock()
_BLS_MIN_CHUNK = 64
_BLS_FIELDS = ("period", "power", "duration", "transit_time", "depth", "depth_snr")


def _bls_power(t, f, dy, periods, durations, oversample=10):
    """BoxLeastSquares.power; periyot ızgarasını parçalara bölüp iş parçacıklarında hesaplar.

    astropy'nin hızlı BLS çekirdeği GIL'i bırakır ve her periyot bağımsız hesaplanır;
    sonuç tek parçalı çağrıyla birebir aynıdır.
    """
    periods = np.asarray(periods, dtype=float)
    model = BoxLeastSquares(t, f, dy)
    n_chunks = min(_BLS_WORKERS, len(periods) // _BLS_MIN_CHUNK)
    if n_chunks < 2:
        return model.power(periods, durations, oversample=oversample)
    chunks = np.array_split(periods, n_chunks)
    global _BLS_POOL
    with _BLS_POOL_LOCK:
        if _BLS_POOL is None:
            _BLS_POOL = ThreadPoolExecutor(max_workers=_BLS_WORKERS, thread_name_prefix="bls")
    parts = list(_BLS_POOL.map(lambda c: model.power(c, durations, oversample=oversample), chunks))
    return SimpleNamespace(**{k: np.concatenate([np.asarray(getattr(r, k)) for r in parts])
                              for k in _BLS_FIELDS})


PEAKS_PER_BAND = 5          # en güçlü tepe tekil olaylardan oluşuyorsa sıradakilere bakılır
MAX_SES_TO_MES = 0.8        # tek bir geçiş toplam sinyalin bu oranından fazlasını taşıyamaz


def _top_peaks(t, f, dy, periods, durations, k=PEAKS_PER_BAND):
    """Periyodogramdaki birbirinden farklı (%1'den uzak) en güçlü k tepe."""
    if periods.size == 0:
        return []
    durations = durations[durations < 0.5 * periods.min()]
    if durations.size == 0:
        return []
    # oversample=3: faz binlemesi en kısa sürenin 1/3'ü; varsayılan 10'a göre aynı tepe, ~3 kat hızlı
    res = _bls_power(t, f, dy, periods, durations, oversample=3)
    power = np.nan_to_num(np.asarray(res.power), nan=-np.inf)
    chosen = []
    for i in np.argsort(power)[::-1][:5000]:
        p = float(res.period[i])
        if all(abs(p - q) / q > 0.01 for q, _ in chosen):
            chosen.append((p, float(res.duration[i])))
            if len(chosen) >= k:
                break
    return chosen


SINGLE_EVENT_VETO_ROUNDS = 10  # ilk arama + en fazla 9 tekil olay maskesi (kısa, derin sistematikleri tüketmek için)


def _strongest_event_time(t, f, period, t0, duration):
    in_tr = transit_mask(t, period, t0, duration)
    epochs = np.round((t[in_tr] - t0) / period).astype(int)
    depth = 1.0 - f[in_tr]
    best_e = max(np.unique(epochs), key=lambda e: np.sum(depth[epochs == e]) / np.sqrt(np.sum(epochs == e)))
    return float(t0 + best_e * period)


def _single_event_ratio(t, f, period, t0, duration, sigma):
    """max(tekil olay SNR'ı) / toplam SNR. Gerçek periyodik sinyalde ≈ 1/√N; tekil olay baskınsa ~1."""
    in_tr = transit_mask(t, period, t0, duration)
    if not np.any(in_tr):
        return np.inf
    epochs = np.round((t[in_tr] - t0) / period).astype(int)
    depth = 1.0 - f[in_tr]
    ses = []
    for e in np.unique(epochs):
        d = depth[epochs == e]
        ses.append(np.mean(d) / sigma * np.sqrt(d.size))
    mes = np.sum(depth) / sigma / np.sqrt(depth.size)
    return float(np.max(ses) / mes) if mes > 0 else np.inf


def _refine(t, f, dy, period, duration, baseline):
    """En iyi adayı tüm veri üzerinde ince ızgarayla hassaslaştırır."""
    half_width = 4.0 * max(duration, 0.02) / max(baseline, 1.0)  # bağıl periyot penceresi
    periods = np.linspace(period * (1 - half_width), period * (1 + half_width), 400)
    durations = np.geomspace(max(0.01, duration / 2.0), duration * 2.0, 12)
    durations = durations[durations < 0.5 * periods.min()]
    res = _bls_power(t, f, dy, periods, durations)
    i = int(np.nanargmax(res.power))
    return {
        "period": float(res.period[i]), "t0": float(res.transit_time[i]),
        "duration": float(res.duration[i]), "depth": float(res.depth[i]),
        "snr": float(res.depth_snr[i]),
    }


def transit_mask(time_vals, period, t0, duration):
    return np.abs(_phase(np.asarray(time_vals, dtype=float), period, t0)) < duration / 2.0


LONG_EVENT_SNR = 7.0          # bu anlamlılığın altındaki geniş düşüşler maskelenmez
LONG_EVENT_DURATION_MARGIN = 1.5  # merkezi geçiş süresine pay: eksantriklik ve yıldız yarıçapı belirsizliği


def max_event_duration(stellar, max_period):
    """Bu yıldızda aranan en uzun periyottaki merkezi geçişin süresi × pay (gün).

    Yıldız parametresi yoksa ya da Güneş varsayımıysa None (sınır uygulanmaz: dev bir yıldızın uzun
    geçişini yanlışlıkla maskelemek, sistematiği kaçırmaktan daha kötü)."""
    if not stellar or stellar.get("is_fallback"):
        return None
    m, r = stellar.get("mass_smass"), stellar.get("radius_srad")
    if not m or not r or not np.isfinite(m) or not np.isfinite(r) or max_period <= 0:
        return None
    a_rs = a_over_rstar(max_period, float(m), float(r))
    return LONG_EVENT_DURATION_MARGIN * t14_days(max_period, a_rs, 0.1, 0.0)


def long_event_mask(t, f, max_duration, snr_min=LONG_EVENT_SNR, step=0.05, bin_width=1.0 / 24.0):
    """Fiziksel olarak hiçbir aranan periyotta geçiş olamayacak kadar uzun tekil düşüşleri işaretler.

    Saatlik bloklarda her merkez ve kutu süresi için düşüş anlamlılığı hesaplanır; en anlamlıdan başlayarak
    çakışmayan olaylar seçilir. Bir olaya en iyi uyan kutu max_duration'dan uzunsa olay sistematik sayılır
    (Kepler-22: 1-3 günlük ısıl/odak düşüşleri). Gerçek bir geçişe en iyi kendi süresindeki kutu uyar.
    """
    t = np.asarray(t, dtype=float)
    f = np.asarray(f, dtype=float)
    mask = np.zeros(t.size, dtype=bool)
    ok = np.isfinite(t) & np.isfinite(f)
    if max_duration is None or ok.sum() < 10:
        return mask
    order = np.argsort(t[ok])
    tt, ff = t[ok][order], f[ok][order]
    sigma = _robust_std(ff)
    if not np.isfinite(sigma) or sigma <= 0:
        return mask
    idx = np.floor((tt - tt[0]) / bin_width).astype(int)
    n = np.bincount(idx)
    keep = n > 0
    tb = (np.bincount(idx, weights=tt)[keep]) / n[keep]
    dsum = np.bincount(idx, weights=1.0 - ff)[keep]
    nb = n[keep].astype(float)
    cum_n = np.concatenate([[0.0], np.cumsum(nb)])
    cum_d = np.concatenate([[0.0], np.cumsum(dsum)])
    centers = np.arange(tb[0], tb[-1], step)
    durations = np.geomspace(2.0 / 24.0, 3.0 * max_duration, 14)
    events = []
    for w in durations:
        lo = np.searchsorted(tb, centers - w / 2.0, side="left")
        hi = np.searchsorted(tb, centers + w / 2.0, side="right")
        cnt = cum_n[hi] - cum_n[lo]
        with np.errstate(invalid="ignore", divide="ignore"):
            snr = (cum_d[hi] - cum_d[lo]) / cnt / (sigma / np.sqrt(cnt))
        good = (cnt >= 3) & (snr >= snr_min)
        events += [(float(s), float(c), float(w)) for s, c in zip(snr[good], centers[good])]
    events.sort(reverse=True)
    picked = []
    for s, c, w in events[:50000]:
        if all(abs(c - c2) > (w + w2) / 2.0 for _, c2, w2 in picked):
            picked.append((s, c, w))
    for _, c, w in picked:
        if w > max_duration:
            mask |= np.abs(t - c) < w / 2.0
    return mask


def search_transit(flat_lc, min_period=0.4, max_period=None, exclude_mask=None, stellar=None,
                   full_baseline_fallback=True):
    """İki bantlı BLS periyot taraması + tespit kararı.

    Tespit: BLS derinlik SNR >= 7.1 ve yeterli sayıda (kısa: 2, uzun: 3) ayrı geçiş.
    exclude_mask: aramadan çıkarılacak noktalar (örn. daha önce bulunmuş gezegenin geçişleri).
    stellar: verilirse (Güneş varsayımı değilse) bu yıldızda hiçbir aranan periyotta geçiş olamayacak kadar
    uzun tekil düşüşler aramadan önce maskelenir (long_event_mask).
    full_baseline_fallback: hiçbir şey bulunamazsa kısa periyotları tüm veride yeniden ara (ana arama için;
    ek sinyal araması her yıldızda boş biter, orada kapalıdır).
    """
    t, f, dy = _arrays(flat_lc)
    if exclude_mask is not None:
        keep = ~np.asarray(exclude_mask, dtype=bool)[: len(t)] if len(exclude_mask) == len(t) else np.ones_like(t, bool)
        t, f, dy = t[keep], f[keep], dy[keep]
    if t.size > 2 and np.median(np.diff(t)) < 0.006:  # TESS 2 dk / 20 sn: arama için 10 dk bloklar
        t, f, dy = _bin(t, f, dy, 10.0 / 1440.0)
    baseline = float(t[-1] - t[0]) if t.size > 1 else 30.0
    if max_period is None:
        max_period = baseline / 2.0
    long_mask = long_event_mask(t, f, max_event_duration(stellar, max_period))
    if long_mask.any():
        t, f, dy = t[~long_mask], f[~long_mask], dy[~long_mask]
        print(f"-> Fiziksel geçiş süresinden uzun tekil düşüşler aramadan çıkarıldı "
              f"({int(long_mask.sum())} nokta, sınır {max_event_duration(stellar, max_period) * 24:.1f} sa).")
    sigma = _robust_std(f)

    def _search_rounds(short_baseline, include_long):
        best = None
        vetoed = np.zeros_like(t, dtype=bool)  # tekil olay baskın adaylardan maskelenen olaylar
        for _round in range(SINGLE_EVENT_VETO_ROUNDS):
            tk, fk, dyk = t[~vetoed], f[~vetoed], dy[~vetoed]
            peaks = []
            short_max = min(SHORT_BAND_MAX_PERIOD, max_period)
            if short_max > min_period:
                sel = tk <= tk[0] + short_baseline
                base_a = float(tk[sel][-1] - tk[sel][0])
                grid = _period_grid(min_period, min(short_max, base_a / 2.0), base_a)
                peaks += _top_peaks(tk[sel], fk[sel], dyk[sel], grid, SHORT_DURATIONS)
            if include_long and max_period > SHORT_BAND_MAX_PERIOD:
                tb, fb, dyb = _bin(tk, fk, dyk, LONG_BAND_BIN_DAYS)
                grid = _period_grid(SHORT_BAND_MAX_PERIOD, max_period, baseline)
                peaks += _top_peaks(tb, fb, dyb, grid, LONG_DURATIONS)

            round_best, dominated = None, []
            for period, duration in peaks:
                cand = _refine(tk, fk, dyk, period, duration, baseline)
                in_tr = transit_mask(tk, cand["period"], cand["t0"], cand["duration"])
                cand["n_transits"] = int(np.unique(np.round((tk[in_tr] - cand["t0"]) / cand["period"])).size)
                cand["ses_mes"] = _single_event_ratio(tk, fk, cand["period"], cand["t0"], cand["duration"], sigma)
                min_tr = MIN_TRANSITS_LONG if cand["period"] > SHORT_BAND_MAX_PERIOD else MIN_TRANSITS_SHORT
                cand["detected"] = bool(cand["snr"] >= SNR_THRESHOLD and cand["n_transits"] >= min_tr
                                        and cand["depth"] > 0 and cand["ses_mes"] <= MAX_SES_TO_MES)
                if cand["snr"] >= SNR_THRESHOLD and cand["ses_mes"] > MAX_SES_TO_MES:
                    dominated.append(cand)
                if round_best is None or (cand["detected"], cand["snr"]) > (round_best["detected"], round_best["snr"]):
                    round_best = cand
            if best is None or (round_best and (round_best["detected"], round_best["snr"]) > (best["detected"], best["snr"])):
                best = round_best
            if (best and best["detected"]) or not dominated:
                break
            # En güçlü tekil-olay-baskın adayın baskın olayını maskele ve aramayı tekrarla
            worst = max(dominated, key=lambda c: c["snr"])
            center = _strongest_event_time(tk, fk, worst["period"], worst["t0"], worst["duration"])
            vetoed |= np.abs(t - center) < worst["duration"]
            print(f"-> P={worst['period']:.3f} gün adayı tekil olaya dayanıyor (SES/MES={worst['ses_mes']:.2f}); "
                  f"t={center:.2f} olayı maskelenip arama tekrarlanıyor.")
        return best

    best = _search_rounds(SHORT_BAND_MAX_BASELINE, include_long=True)
    # Yedek: hiçbir şey bulunamadıysa kısa periyotlar verinin tamamında yeniden aranır (hız için ilk geçişte
    # yalnız ilk 400 gün kullanılır; tespit sınırındaki zayıf kısa periyotlu gezegen ancak tüm veride eşiği aşar)
    if (full_baseline_fallback and (best is None or not best["detected"])
            and baseline > SHORT_BAND_MAX_BASELINE and min(SHORT_BAND_MAX_PERIOD, max_period) > min_period):
        print("-> Sinyal bulunamadı; kısa periyotlar verinin tamamında yeniden aranıyor.")
        full = _search_rounds(np.inf, include_long=False)
        if full is not None and full["detected"]:
            best = full

    if best is None:
        return {"period": float("nan"), "t0": float("nan"), "duration": float("nan"), "depth": 0.0,
                "snr": 0.0, "n_transits": 0, "detected": False}
    return best


def find_additional_signals(flat_lc, known, max_signals=2, stellar=None):
    """Bilinen geçişleri (period, t0, duration) maskeleyip kalan veride yeni periyodik sinyal arar."""
    t, f_all, _ = _arrays(flat_lc)
    mask = np.zeros_like(t, dtype=bool)
    for period, t0, duration in known:
        mask |= transit_mask(t, period, t0, duration * 1.5)
    known_periods = [p for p, _, _ in known]
    signals = []
    for _ in range(max_signals + 2):  # ilişkili (ikincil/alias) sinyaller için ek deneme hakkı
        if len(signals) >= max_signals:
            break
        res = search_transit(flat_lc, exclude_mask=mask, stellar=stellar, full_baseline_fallback=False)
        if not res["detected"]:
            break
        keep = ~mask  # aramayla aynı maske: birincil gezegenin geçişleri testleri kirletmesin
        mask |= transit_mask(t, res["period"], res["t0"], res["duration"] * 1.5)
        if _is_harmonic(res["period"], known_periods):
            # Aynı periyot ya da tam katı/yarısı: ikincil tutulma veya alias, yeni gezegen değil
            print(f"-> P = {res['period']:.4f} gün sinyali bilinen periyodun harmoniği; ek gezegen sayılmadı.")
            continue
        sig = {k: res[k] for k in ("period", "t0", "duration", "depth", "snr", "n_transits")}
        tk, fk = t[keep], f_all[keep]
        oe = odd_even_test(tk, fk, res["period"], res["t0"], res["duration"])
        sec = secondary_eclipse_test(tk, fk, res["period"], res["t0"], res["duration"])
        sig["odd_even_verdict"] = oe["verdict"]
        sig["secondary_verdict"] = sec["verdict"]
        sig["ses_mes"] = float(res.get("ses_mes", float("nan")))
        fp = oe["verdict"] == "EB" or sec["verdict"] == "SECONDARY"
        sig["status"] = "TCE (SAHTE POZİTİF)" if fp else "TCE"
        signals.append(sig)
        known_periods.append(res["period"])
    return signals


def _is_harmonic(period, known_periods, tol=0.003):
    for p in known_periods:
        for ratio in (period / p, p / period):
            if ratio >= 0.99 and abs(ratio - round(ratio)) < tol * ratio and round(ratio) <= 3:
                return True
    return False


def _finite_series(lc):
    """Işık eğrisinin sonlu (zaman, akı) çiftlerini float dizileri olarak döndürür."""
    t = np.asarray(lc.time.value, dtype=float)
    f = np.asarray(lc.flux.value, dtype=float)
    ok = np.isfinite(t) & np.isfinite(f)
    return t[ok], f[ok]


def secondary_eclipse_test(time_vals, flux_vals, period, t0, duration):
    """Faz 0.5'te ikincil tutulma arar. Gezegen okültasyonları birincil derinliğin %10'undan çok küçüktür."""
    t = np.asarray(time_vals, dtype=float)
    f = np.asarray(flux_vals, dtype=float)
    ok = np.isfinite(t) & np.isfinite(f)
    t, f = t[ok], f[ok]
    phase = _phase(t, period, t0)
    sec_phase = _phase(t, period, t0 + 0.5 * period)
    primary = np.abs(phase) < duration * 0.30
    secondary = np.abs(sec_phase) < duration * 0.30
    out = (np.abs(phase) > duration * 0.75) & (np.abs(sec_phase) > duration * 0.75)
    sigma_pt = _robust_std(f[out])
    if np.sum(primary) < 4 or np.sum(secondary) < 4 or not np.isfinite(sigma_pt):
        return {"verdict": "UNTESTED", "sigma": None, "depth": None,
                "status": f"{UNTESTED} (Faz 0.5 civarında yeterli veri yok)"}
    base = float(np.median(f[out]))
    prim_depth = base - float(np.median(f[primary]))
    sec_depth = base - float(np.median(f[secondary]))
    sec_err = 1.253 * sigma_pt / np.sqrt(np.sum(secondary))
    sigma = float(sec_depth / sec_err)
    ratio = sec_depth / max(1e-12, prim_depth)
    res = {"sigma": round(sigma, 2), "depth": sec_depth, "primary_depth": prim_depth, "ratio": ratio}
    if sigma >= SECONDARY_SIGMA_LIMIT and ratio >= SECONDARY_RATIO_LIMIT:
        res.update(verdict="SECONDARY",
                   status=(f"ŞÜPHELİ (Faz 0.5'te ikincil tutulma: {sec_depth * 1e6:.0f} ppm, {sigma:.1f}σ, "
                           f"birincilin %{ratio * 100:.0f}'i - Olası Örten Çift Yıldız)"))
    else:
        res.update(verdict="OK",
                   status=f"TEMİZ (Faz 0.5'te anlamlı ikincil tutulma yok: {sigma:.1f}σ)")
    return res


def resolve_period_alias(time_vals, flux_vals, period, t0, duration, min_period=0.4):
    """BLS'in sık yaptığı P/2 ve 2P hatalarını düzeltir.

    - Tek/çift geçişlerin yarısı boşsa gerçek periyot 2P'dir (DOUBLED).
    - Faz 0.5'te birincille aynı derinlikte ikinci geçiş varsa gerçek periyot P/2'dir (HALVED).
    """
    oe = odd_even_test(time_vals, flux_vals, period, t0, duration)
    if oe["verdict"] == "HALF_PERIOD":
        new_t0 = t0 + period if (oe["odd_depth"] or 0) > (oe["even_depth"] or 0) else t0
        new_p = 2.0 * period
        t_arr = np.asarray(time_vals, dtype=float)
        in_tr = transit_mask(t_arr, new_p, new_t0, duration)
        n_tr = np.unique(np.round((t_arr[in_tr] - new_t0) / new_p)).size
        min_tr = MIN_TRANSITS_LONG if new_p > SHORT_BAND_MAX_PERIOD else MIN_TRANSITS_SHORT
        if n_tr >= min_tr:
            return {"period": new_p, "t0": new_t0, "action": "DOUBLED"}
        # 2P'de yeterli geçiş kalmıyor: sinyal periyodik değil, periyot değiştirilmez

    if period / 2.0 >= min_period:
        sec = secondary_eclipse_test(time_vals, flux_vals, period, t0, duration)
        if sec["verdict"] == "SECONDARY":
            t = np.asarray(time_vals, dtype=float)
            f = np.asarray(flux_vals, dtype=float)
            phase = _phase(t, period, t0)
            out = (np.abs(phase) > duration * 0.75) & (np.abs(_phase(t, period, t0 + period / 2)) > duration * 0.75)
            sigma_pt = _robust_std(f[out])
            n_p = np.sum(np.abs(phase) < duration * 0.30)
            n_s = np.sum(np.abs(_phase(t, period, t0 + period / 2)) < duration * 0.30)
            err = 1.253 * sigma_pt * np.sqrt(1.0 / n_p + 1.0 / n_s)
            if abs(sec["primary_depth"] - sec["depth"]) < 3.0 * err:
                return {"period": period / 2.0, "t0": t0, "action": "HALVED"}
    return {"period": period, "t0": t0, "action": "KEPT"}


def odd_even_test(time_vals, flux_vals, period, t0, duration):
    """Tek ve çift numaralı geçişlerin derinliklerini karşılaştırır.

    verdict: OK | EB (örten çift) | HALF_PERIOD (gerçek periyot muhtemelen 2×P) | UNTESTED
    """
    time_vals = np.asarray(time_vals, dtype=float)
    flux_vals = np.asarray(flux_vals, dtype=float)
    ok = np.isfinite(time_vals) & np.isfinite(flux_vals)
    time_vals, flux_vals = time_vals[ok], flux_vals[ok]

    phase = _phase(time_vals, period, t0)
    epochs = np.round((time_vals - t0) / period).astype(int)
    core = np.abs(phase) < duration * 0.30  # geçiş tabanının merkez %60'ı
    odd = core & (epochs % 2 != 0)
    even = core & (epochs % 2 == 0)
    sigma_pt = _robust_std(flux_vals[np.abs(phase) > duration * 0.75])

    result = {"verdict": "UNTESTED", "sigma": 0.0, "odd_depth": None, "even_depth": None}
    if np.sum(odd) < 4 or np.sum(even) < 4 or not np.isfinite(sigma_pt):
        result["status"] = f"{UNTESTED} (Tek ve çift geçişlerin ikisinde de yeterli veri yok)"
        return result

    odd_depth = float(1.0 - np.median(flux_vals[odd]))
    even_depth = float(1.0 - np.median(flux_vals[even]))
    odd_err = 1.253 * sigma_pt / np.sqrt(np.sum(odd))
    even_err = 1.253 * sigma_pt / np.sqrt(np.sum(even))

    # Geçiş başına derinlik saçılmasından ampirik hata tabanı (leke/TTV/kırmızı gürültü)
    def _epoch_depths(mask):
        out = []
        for e in np.unique(epochs[mask]):
            m = mask & (epochs == e)
            if np.sum(m) >= 3:
                out.append(1.0 - float(np.median(flux_vals[m])))
        return np.asarray(out)

    d_odd, d_even = _epoch_depths(odd), _epoch_depths(even)
    s_odd, s_even, error_model = odd_err, even_err, "white"
    if d_odd.size >= 3 and d_even.size >= 3:
        s_odd = max(odd_err, float(np.std(d_odd, ddof=1) / np.sqrt(d_odd.size)))
        s_even = max(even_err, float(np.std(d_even, ddof=1) / np.sqrt(d_even.size)))
        error_model = "per_transit"

    diff = abs(odd_depth - even_depth)
    sigma = float(diff / max(1e-12, np.hypot(s_odd, s_even)))
    rel_diff = diff / max(1e-12, max(odd_depth, even_depth))
    snr_odd, snr_even = odd_depth / odd_err, even_depth / even_err  # HALF_PERIOD: beyaz hata
    result.update(sigma=sigma, odd_depth=odd_depth, even_depth=even_depth, error_model=error_model,
                  n_odd_epochs=int(d_odd.size), n_even_epochs=int(d_even.size))

    if max(snr_odd, snr_even) >= 7.0 and min(snr_odd, snr_even) < 3.0:
        result["verdict"] = "HALF_PERIOD"
        result["status"] = (f"ŞÜPHELİ (Yarım periyot: geçişlerin yarısında sinyal yok "
                            f"[{sigma:.1f}σ] - gerçek periyot muhtemelen 2×P)")
    elif sigma >= ODD_EVEN_SIGMA_LIMIT:  # standart kural: yalnızca anlamlılık (Kepler DV)
        result["verdict"] = "EB"
        result["status"] = (f"ŞÜPHELİ (Tek-Çift Farkı: {sigma:.2f}σ ≥ 3.0, göreli fark %{rel_diff * 100:.1f} "
                            f"- Olası Örten Çift Yıldız)")
    else:
        result["verdict"] = "OK"
        result["status"] = f"TEMİZ (Tek-Çift Farkı: {sigma:.2f}σ < 3.0 - Gezegensel Simetri)"
    return result


def centroid_test(segments, period, t0, duration, mission):
    """Geçiş sırasındaki piksel ağırlık merkezi kaymasını segment (çeyrek/sektör) bazında ölçer.

    Her segmentin kendi piksel koordinat sistemi olduğu için kayma önce segment içinde
    hesaplanır, sonra ters-varyans ağırlıklı ortalamayla birleştirilir.
    """
    plate_scale = PLATE_SCALE_ARCSEC.get(mission, 21.0)
    arcsec_limit = CENTROID_ARCSEC_LIMIT.get(mission, 2.0)
    d_cols, d_rows, w_cols, w_rows = [], [], [], []

    for seg in segments:
        names = getattr(seg, "colnames", [])
        if "centroid_col" not in names or "centroid_row" not in names:
            continue
        t = np.asarray(seg.time.value, dtype=float)
        col = np.asarray(seg["centroid_col"].value if hasattr(seg["centroid_col"], "value") else seg["centroid_col"], dtype=float)
        row = np.asarray(seg["centroid_row"].value if hasattr(seg["centroid_row"], "value") else seg["centroid_row"], dtype=float)
        valid = np.isfinite(t) & np.isfinite(col) & np.isfinite(row)
        phase = _phase(t, period, t0)
        in_tr = valid & (np.abs(phase) < duration * 0.5)
        out_tr = valid & (np.abs(phase) > duration * 0.7) & (np.abs(phase) < duration * 2.5)
        if np.sum(in_tr) < 6 or np.sum(out_tr) < 11:
            continue
        for arr, d_list, w_list in ((col, d_cols, w_cols), (row, d_rows, w_rows)):
            d = np.median(arr[in_tr]) - np.median(arr[out_tr])
            err = np.sqrt(np.var(arr[in_tr]) / np.sum(in_tr) + np.var(arr[out_tr]) / np.sum(out_tr))
            d_list.append(d)
            w_list.append(1.0 / max(1e-12, err) ** 2)

    if not d_cols:
        return {"status": f"{UNTESTED} (Centroid verisi yok ya da yerel referans noktası yetersiz)",
                "shift_arcsec": None, "sigma": None, "segments_used": 0, "verdict": "UNTESTED"}

    w_c, w_r = np.asarray(w_cols), np.asarray(w_rows)
    d_col = float(np.sum(w_c * np.asarray(d_cols)) / np.sum(w_c))
    d_row = float(np.sum(w_r * np.asarray(d_rows)) / np.sum(w_r))
    err = float(np.hypot(1.0 / np.sqrt(np.sum(w_c)), 1.0 / np.sqrt(np.sum(w_r))))
    delta_pix = float(np.hypot(d_col, d_row))
    delta_arcsec = delta_pix * plate_scale
    sigma = delta_pix / max(1e-12, err)

    label = (f"Kayma: {delta_arcsec:.3f}\" [{delta_pix:.4f} px, {sigma:.1f}σ, {len(d_cols)} segment]")
    if sigma >= 3.0 and delta_arcsec >= arcsec_limit:
        status = f"ŞÜPHELİ ({label} - Arka Plan Çift Yıldız Riski)"
        verdict = "SHIFT"
    else:
        status = f"TEMİZ ({label} - Hedef Yıldız Üzerinde)"
        verdict = "OK"
    return {"status": status, "shift_arcsec": round(delta_arcsec, 4), "sigma": round(sigma, 2),
            "segments_used": len(d_cols), "verdict": verdict}


# Fark görüntüsü (difference image) centroid testi — Kepler DV yöntemi (Bryson ve ark. 2013):
# fark görüntüsünün ağırlık merkezi, aynı penceredeki geçiş dışı görüntünün ağırlık merkezine göre ölçülür.
# Eşikler tur 1 düzeltmesinde dev bölümünün fark görüntüleri üzerinde çevrimdışı kalibre edildi.
PSF_ARCSEC = {"Kepler": 4.0, "TESS": 21.0}
DIFF_IMAGE_OFFSET_LIMIT = {"Kepler": 1.5, "TESS": 1.5 * 21.0 / 3.98}
DIFF_IMAGE_WINDOW_HALF = 2       # 5×5 pencere
DIFF_IMAGE_MIN_SNR = 5.0         # pencere SNR kapısı
DIFF_IMAGE_Z_LIMIT = 5.0


def _window_sum(a, h):
    """Her piksel etrafındaki (2h+1)×(2h+1) pencerenin toplamı (kenarda kırpılır); integral görüntü ile."""
    ny, nx = a.shape
    c = np.zeros((ny + 1, nx + 1))
    c[1:, 1:] = np.cumsum(np.cumsum(a, axis=0), axis=1)
    y0, y1 = np.clip(np.arange(ny) - h, 0, ny), np.clip(np.arange(ny) + h + 1, 0, ny)
    x0, x1 = np.clip(np.arange(nx) - h, 0, nx), np.clip(np.arange(nx) + h + 1, 0, nx)
    return c[np.ix_(y1, x1)] - c[np.ix_(y0, x1)] - c[np.ix_(y1, x0)] + c[np.ix_(y0, x0)]


def _window_centroid(img, ys, xs):
    """Pencere içinde clip(img, 0) ağırlıklı ağırlık merkezi (NaN -> 0); ağırlık yoksa None."""
    w = np.clip(np.nan_to_num(img[ys, xs], nan=0.0, posinf=0.0, neginf=0.0), 0.0, None)
    total = float(w.sum())
    if total <= 0:
        return None
    yy, xx = np.mgrid[ys, xs]
    return float(np.sum(w * xx) / total), float(np.sum(w * yy) / total)


def _diff_image_decision(offset_arcsec, z, quarters_used, mission):
    """Fark görüntüsü kararı: (token, statü metni). Token metni üreten dalda atanır."""
    if not quarters_used or offset_arcsec is None or z is None:
        return "UNTESTED", f"{UNTESTED} (Fark görüntüsü: pencere SNR ≥ {DIFF_IMAGE_MIN_SNR:.0f} olan çeyrek/sektör yok)"
    limit = DIFF_IMAGE_OFFSET_LIMIT.get(mission, DIFF_IMAGE_OFFSET_LIMIT["TESS"])
    label = f"Fark görüntüsü ofseti: {offset_arcsec:.2f}\" [{z:.1f}σ, {quarters_used} çeyrek/sektör]"
    if offset_arcsec > limit and z > DIFF_IMAGE_Z_LIMIT:
        return "SHIFT", f"ŞÜPHELİ ({label} - Kaynak hedef yıldız değil, arka plan örten çift riski)"
    return "OK", f"TEMİZ ({label} - Hedef Yıldız Üzerinde)"


def diff_image_verdict(offset_arcsec, z, quarters_used, mission):
    """Fark görüntüsü kararı (saf fonksiyon): TEST EDİLEMEDİ | ŞÜPHELİ | TEMİZ."""
    return _diff_image_decision(offset_arcsec, z, quarters_used, mission)[1]


def difference_image_test(cubes, period, t0, duration, mission):
    """Geçiş dışı − geçiş içi fark görüntüsünün ağırlık merkezini geçiş dışı görüntününkiyle karşılaştırır.

    cubes: [{"time": (n,), "flux": (n, ny, nx), "target_xy": (x, y)}] (çeyrek/sektör başına bir küp;
    target_xy karar için kullanılmaz). Her küpte en yüksek pencere-SNR'lı 5×5 bölge seçilir; ofset o pencerede
    fark ve geçiş dışı ağırlık merkezleri arasındadır. Küp ofsetlerinin büyüklükleri snr² ağırlığıyla birleştirilir
    (piksel eksenleri çeyrekten çeyreğe döndüğü için işaretli ortalama alınmaz).
    """
    plate_scale = PLATE_SCALE_ARCSEC.get(mission, 21.0)
    psf_arcsec = PSF_ARCSEC.get(mission, 21.0)
    h = DIFF_IMAGE_WINDOW_HALF
    offsets, weights = [], []
    for cube in cubes or []:
        t = np.asarray(cube["time"], dtype=float)
        flux = np.asarray(cube["flux"], dtype=float)
        ph = ((t - t0 + period / 2.0) % period) - period / 2.0
        i_in = np.abs(ph) < 0.4 * duration
        i_out = (np.abs(ph) > 0.75 * duration) & (np.abs(ph) < 2.0 * duration)
        n_in, n_out = int(i_in.sum()), int(i_out.sum())
        if n_in < 3 or n_out < 6:
            continue
        with warnings.catch_warnings(), np.errstate(invalid="ignore", divide="ignore"):
            warnings.simplefilter("ignore", RuntimeWarning)  # tamamı NaN pikseller
            oot = np.nanmedian(flux[i_out], axis=0)
            diff = oot - np.nanmedian(flux[i_in], axis=0)
            noise = np.nanstd(flux[i_out], axis=0) * np.sqrt(1.0 / n_in + 1.0 / n_out)
        ok = np.isfinite(noise)
        num = _window_sum(np.where(ok, np.nan_to_num(diff, nan=0.0, posinf=0.0, neginf=0.0), 0.0), h)
        den = np.sqrt(_window_sum(np.where(ok, noise, 0.0) ** 2, h))
        snr = np.full(num.shape, -np.inf)
        np.divide(num, den, out=snr, where=den > 0)
        py, px = np.unravel_index(int(np.argmax(snr)), snr.shape)
        snr_q = float(snr[py, px])
        if not np.isfinite(snr_q) or snr_q < DIFF_IMAGE_MIN_SNR:
            continue  # ölçülemedi
        ys = slice(max(0, py - h), min(diff.shape[0], py + h + 1))
        xs = slice(max(0, px - h), min(diff.shape[1], px + h + 1))
        c_diff, c_oot = _window_centroid(diff, ys, xs), _window_centroid(oot, ys, xs)
        if c_diff is None or c_oot is None:
            continue
        offsets.append(float(np.hypot(c_diff[0] - c_oot[0], c_diff[1] - c_oot[1])) * plate_scale)
        weights.append(snr_q ** 2)

    if not offsets:
        verdict, status = _diff_image_decision(None, None, 0, mission)
        return {"status": status, "verdict": verdict, "offset_arcsec": None, "z": None,
                "quarters_used": 0, "method": "difference_image"}
    w = np.asarray(weights)
    off_raw = float(np.sum(w * np.asarray(offsets)) / np.sum(w))
    off, z = round(off_raw, 3), round(off_raw / (psf_arcsec / float(np.sqrt(np.sum(w)))), 2)
    verdict, status = _diff_image_decision(off, z, len(offsets), mission)
    return {"status": status, "verdict": verdict, "offset_arcsec": off, "z": z,
            "quarters_used": len(offsets), "method": "difference_image"}


def _plain_array(x, dtype):
    """Quantity/Masked/maskeli diziyi düz kopyaya çevirir (FITS memmap'ten kopar); maskeliler NaN."""
    mask = getattr(x, "mask", None)
    x = getattr(x, "unmasked", x)
    out = np.array(getattr(x, "value", x), dtype=dtype)
    if mask is not None and np.any(mask):
        out[np.broadcast_to(np.asarray(mask), out.shape)] = np.nan
    return out


def remove_dir(path, retries=5, wait=0.2):
    """Geçici indirme klasörünü siler; Windows'ta açık tutamaçlar için yeniden dener, olmazsa uyarır (çökmez).

    Paylaşılan yardımcı: benchmark.lc_store ve benchmark.runner da bunu kullanır."""
    err = None
    for _ in range(retries):
        try:
            shutil.rmtree(path)
            return
        except FileNotFoundError:
            return
        except OSError as e:
            err = e
            gc.collect()
            time.sleep(wait)
    warnings.warn(f"Geçici indirme klasörü silinemedi, elle silin: {path} ({err})")


def _sequence_numbers(search):
    """Arama sonucundaki her satırın çeyrek (Kepler) / sektör (TESS) numarası.

    Kepler satırlarında sequence_number maskeli gelir; o zaman "Kepler Quarter 05" adından okunur."""
    n = len(search)

    def column(name):
        try:
            return list(search.table[name])
        except (KeyError, ValueError):
            return [None] * n

    out = []
    for seq, name in zip(column("sequence_number"), column("mission")):
        try:
            out.append(int(seq))
        except (TypeError, ValueError, np.ma.MaskError):
            m = re.search(r"(\d+)\s*$", str(name))
            out.append(int(m.group(1)) if m else -1)
    return out


def _tpf_to_cube(tpf):
    time_vals = _plain_array(tpf.time.value, np.float64)
    flux = _plain_array(tpf.flux, np.float32)
    xy = np.asarray(tpf.wcs.all_world2pix([[float(tpf.ra), float(tpf.dec)]], 0), dtype=float)[0]
    return {"time": time_vals, "flux": flux, "target_xy": (float(xy[0]), float(xy[1]))}


def load_tpf_cubes(target, mission, download_dir=None, max_seasons=4):
    """Fark görüntüsü testi için hedef piksel dosyalarını (TPF) indirip küplere çevirir.

    Kepler: Q2–Q17 arasında her yönelim mevsiminden (çeyrek % 4) bir çeyrek; TESS: ilk max_seasons sektör.
    Her dosya küpe çevrildikten hemen sonra silinir; kalıcı diske hiçbir şey yazılmaz.
    İndirmeler çağıran iş parçacığında, sıralı ve indirme kilidi altında yapılır.
    """
    if mission == "Kepler":
        search = lk.search_targetpixelfile(target, mission="Kepler", author="Kepler", cadence="long")
        chosen, seasons = [], set()
        for i, q in sorted(enumerate(_sequence_numbers(search)), key=lambda iq: iq[1]):
            if 2 <= q <= 17 and q % 4 not in seasons:
                seasons.add(q % 4)
                chosen.append((q, i))
    else:
        search = lk.search_targetpixelfile(target, mission="TESS", author="SPOC", exptime=120)
        if len(search) == 0:
            search = lk.search_targetpixelfile(target, mission="TESS")
        chosen, seen = [], set()
        for i, s in sorted(enumerate(_sequence_numbers(search)), key=lambda iq: iq[1]):
            if s not in seen:
                seen.add(s)
                chosen.append((s, i))
    chosen = chosen[:max_seasons]
    if not chosen:
        return []

    own_dir = download_dir is None
    root = tempfile.mkdtemp(prefix="astrai_tpf_") if own_dir else download_dir
    cubes = []
    try:
        with _DOWNLOAD_LOCK:
            saved_out, saved_err = sys.stdout, sys.stderr
            for seq, i in chosen:
                sub = os.path.join(root, f"tpf{seq:02d}")
                tpf, err = None, None
                for _attempt in range(2):  # bir kez yeniden dene
                    try:
                        tpf = search[i].download(quality_bitmask="default", download_dir=sub)
                        err = None if tpf is not None else "boş indirme"
                    except Exception as e:
                        tpf, err = None, repr(e)
                    finally:
                        sys.stdout = _restore(saved_out, sys.__stdout__)
                        sys.stderr = _restore(saved_err, sys.__stderr__)
                    if tpf is not None:
                        break
                    remove_dir(sub)  # yarım/bozuk dosya yeniden okunmasın
                if tpf is None:
                    raise RuntimeError(f"HATA: '{target}' piksel dosyası #{seq} indirilemedi ({err}).")
                try:
                    cubes.append(_tpf_to_cube(tpf))
                finally:
                    hdu = getattr(tpf, "hdu", None)
                    if hdu is not None and hasattr(hdu, "close"):
                        hdu.close()
                    del tpf, hdu
                    remove_dir(sub)
    finally:
        if own_dir:
            remove_dir(root)
    _say(f"-> {mission}: fark görüntüsü için {len(cubes)} piksel küpü hazırlandı.")
    return cubes


def _plot_light_curve_only(flat_lc, target, mission, plot_filename, note):
    fig, ax = plt.subplots(figsize=(12, 4))
    flat_lc.scatter(ax=ax, s=1, color="navy", alpha=0.5)
    ax.set_title(f"{target} ({mission}) - {note}")
    ax.set_ylabel("Normalize Akı")
    plt.tight_layout()
    plt.savefig(plot_filename, dpi=130)
    plt.close(fig)


def _safe_progress(progress):
    """Bildirim geri çağrısını sarar: içindeki hata analizi hiçbir zaman bozmaz."""
    def emit(code, state):
        if progress is None:
            return
        try:
            progress(code, state)
        except Exception:
            pass
    return emit


def analyze_target(target_name="Kepler-7", stellar_data=None, fast=False, progress=None):
    emit = _safe_progress(progress)
    clean_target = normalize_target_name(target_name)
    print("=" * 65)
    print(f"AstrAI Bilimsel Analiz: {clean_target} (Limb-Darkened Bayesian MCMC)")
    print("=" * 65)
    if stellar_data is None:
        stellar_data = get_stellar_parameters(clean_target)
    print(f"[1/8] NASA MAST Arşivi taranıyor: {clean_target}...")
    emit("download", "start")
    segments, mission_name = fetch_light_curves(clean_target)
    emit("download", "done")
    # TPF tembel: yalnızca sinyal bulunup grafik çizileceğinde indirilir (sinyalsiz hedefte boşa indirme yok)
    loader = None if fast else (lambda: fetch_tpf(clean_target, mission_name))
    # Fark görüntüsü centroid testi: piksel küpleri yalnızca sinyal bulunursa indirilir; hızlı modda yok
    # Eşikler yalnız Kepler için kalibre (benchmark); TESS ışık eğrisi centroid'inde kalır
    provider = None if (fast or mission_name != "Kepler") else (
        lambda P, t0, d: difference_image_test(load_tpf_cubes(clean_target, mission_name), P, t0, d, mission_name))
    return analyze_segments(segments, mission_name, clean_target, stellar_data, fast=fast,
                            output_dir=Path("observations") / clean_target, tpf_loader=loader,
                            centroid_provider=provider, progress=progress)


def analyze_segments(segments, mission, target, stellar_data, fast=False, output_dir=None, tpf=None,
                     tpf_loader=None, centroid_provider=None, progress=None):
    """İndirilmiş segmentleri analiz eder. fast=True: dosya üretmez, kısa MCMC.

    tpf_loader: argümansız çağrılabilir; yalnızca sinyal bulunduysa ve tpf verilmemişse çağrılır.
    centroid_provider: callable(period, t0, duration) -> difference_image_test sonucu; yalnızca sinyal
    bulunduysa çağrılır. Sonucu TEST EDİLEMEDİ değilse ışık eğrisi centroid sonucunun yerine geçer.
    progress: callable(kod, durum) ya da None; durum start/done/skipped. İçindeki hata analizi bozmaz."""
    emit = _safe_progress(progress)
    clean_target, mission_name = target, mission
    output_dir = Path(output_dir) if output_dir is not None else Path("observations") / target
    if fast:
        plot_filename = corner_filename = None
    else:
        output_dir.mkdir(parents=True, exist_ok=True)
        plot_filename = str(output_dir / "transit_plot.png")
        corner_filename = str(output_dir / "corner_plot.png")

    r_star = float(stellar_data.get("radius_srad") or 1.0)
    teff = float(stellar_data.get("teff_k") or 5778.0)
    logg = float(stellar_data.get("logg") or 4.44)
    m_star = float(stellar_data.get("mass_smass") or np.clip((10.0 ** (logg - 4.437)) * (r_star ** 2), 0.08, 10.0))
    u1, u2 = estimate_limb_darkening(teff)

    # Uzun-olay sınırı için yıldız: yarıçap katalogdan gelmeliyse (yoksa sınır yok); kütle yoksa log g'den
    star_for_search = ({"radius_srad": r_star, "mass_smass": m_star, "is_fallback": stellar_data.get("is_fallback")}
                       if stellar_data.get("radius_srad") else None)
    lc = _stitch(segments)

    # 2. İki Aşamalı (Transit Maskeli) Temizleme ve BLS Periyodogram
    emit("search", "start")
    print("[2/8] Sinyal düzleştiriliyor (Transit-Koruyucu Filtre) ve BLS taraması yapılıyor...")
    clean_lc = _clean(lc)
    flat_lc_init = _flatten(clean_lc)
    search = search_transit(flat_lc_init, stellar=star_for_search)
    best_period = search["period"]
    transit_time = search["t0"]
    transit_duration = search["duration"]
    transit_depth = search["depth"]

    if not search["detected"]:
        emit("search", "done")
        for _code in ("checks", "difference_image", "fit"):
            emit(_code, "skipped")
        reason = (f"en güçlü aday SNR {search['snr']:.1f} < {SNR_THRESHOLD}"
                  if search["snr"] < SNR_THRESHOLD else f"yalnızca {search['n_transits']} geçiş gözlendi")
        print(f"-> SİNYAL YOK: {reason}. Model uydurma ve doğrulama adımları atlanıyor.")
        if not fast:
            _plot_light_curve_only(flat_lc_init, clean_target, mission_name, plot_filename,
                                   f"Anlamlı periyodik geçiş bulunamadı ({reason})")
        return {
            "target": clean_target,
            "mission": mission_name,
            "detected": False,
            "detection_status": f"SİNYAL YOK ({reason})",
            "period_correction_info": None,
            "best_candidate_period_days": round(best_period, 5) if np.isfinite(best_period) else None,
            "snr": round(search["snr"], 1),
            "n_transits": search["n_transits"],
            "lc_t": _finite_series(flat_lc_init)[0],
            "lc_f": _finite_series(flat_lc_init)[1],
            "plot_path": plot_filename,
            "output_dir": str(output_dir),
        }

    # İkinci Aşama: Bulunan geçişi maskeleyerek yeniden flatten yap (Derinlik kaybını sıfırlar)
    def _reflatten(period, t0, duration):
        try:
            mask = transit_mask(clean_lc.time.value, period, t0, duration * 1.3)
            return _flatten(clean_lc, mask=mask)
        except Exception:
            return flat_lc_init

    flat_lc = _reflatten(best_period, transit_time, transit_duration)

    # Periyot katı/yarısı (alias) kontrolü: Kepler-7 tipi P/2 hatalarını düzeltir
    alias = resolve_period_alias(flat_lc.time.value, flat_lc.flux.value, best_period, transit_time, transit_duration)
    period_note = ""
    period_info = None
    if alias["action"] != "KEPT":
        period_info = {"from_days": float(best_period), "to_days": float(alias["period"]),
                       "action": "doubled" if alias["action"] == "DOUBLED" else "halved"}
        period_note = (f"BLS periyodu {best_period:.5f} gün -> {alias['period']:.5f} gün "
                       f"({'2×P' if alias['action'] == 'DOUBLED' else 'P/2'} düzeltmesi)")
        print(f"-> {period_note}")
        best_period, transit_time = alias["period"], alias["t0"]
        flat_lc = _reflatten(best_period, transit_time, transit_duration)
    time_vals = flat_lc.time.value

    # Ek gezegen araması (birincil geçişler maskelenerek)
    print("[2b/8] Ek periyodik sinyaller aranıyor (birincil geçiş maskeli)...")
    additional = find_additional_signals(flat_lc, [(best_period, transit_time, transit_duration)], stellar=star_for_search)
    for s in additional:
        print(f"-> Doğrulanmamış ek sinyal (TCE): P = {s['period']:.4f} gün, derinlik = {s['depth'] * 1e6:.0f} ppm, SNR = {s['snr']:.1f}")
    emit("search", "done")

    # 4. Centroid (segment bazlı)
    emit("checks", "start")
    print("[4/8] 2D Piksel Ağırlık Merkezi (Centroid) astrometrik kayma analizi...")
    centroid = centroid_test(segments, best_period, transit_time, transit_duration, mission_name)
    centroid_status = centroid["status"]
    centroid_verdict = centroid["verdict"]
    centroid_method, centroid_offset, centroid_z, centroid_error = "light_curve", None, None, None
    if centroid_provider is None:
        emit("difference_image", "start")
        emit("difference_image", "skipped")
    else:
        emit("difference_image", "start")
        print("[4b/8] Fark görüntüsü (difference image) centroid testi...")
        try:
            diff_img = centroid_provider(best_period, transit_time, transit_duration) or {}
        except Exception as err:
            centroid_error = f"{type(err).__name__}: {err}"[:300]
            _say(f"[!] Fark görüntüsü testi yapılamadı ({centroid_error}); ışık eğrisi centroid sonucu kullanılıyor.")
            diff_img = {}
        di_status = diff_img.get("status")
        # Dış sağlayıcılar token vermeyebilir: o zaman tek legacy ayrıştırıcıya düşülür.
        di_verdict = diff_img.get("verdict") or _legacy.check_verdict_from_status(di_status)
        if di_status and di_verdict != "UNTESTED":
            centroid_status = str(di_status)
            try:
                centroid_verdict = diff_img.get("verdict") or _legacy.centroid_verdict_from_status(centroid_status)
            except ValueError:  # tanınmayan dış sağlayıcı metni: eskisi gibi kullanılır, token yok
                centroid_verdict = None
            centroid_method = diff_img.get("method", "difference_image")
            centroid_offset, centroid_z = diff_img.get("offset_arcsec"), diff_img.get("z")
            _say(f"-> {centroid_status}")
        elif centroid_error is None:
            # TEST EDİLEMEDİ (ya da durumsuz sonuç) ışık eğrisi sonucunu ezmez:
            # vetting'in ADAY kısıtı boşuna tetiklenmesin
            _say(f"-> {di_status or UNTESTED}; ışık eğrisi centroid sonucu korunuyor.")
        emit("difference_image", "done")

    # 5. Tek-Çift Derinlik Testi
    print("[5/8] NASA Standardı: Tek-Çift Transit Derinlik Testi (Odd-Even Test)...")
    odd_even = odd_even_test(time_vals, flat_lc.flux.value, best_period, transit_time, transit_duration)
    odd_even_status = odd_even["status"]
    odd_even_sigma = odd_even["sigma"]
    secondary = secondary_eclipse_test(time_vals, flat_lc.flux.value, best_period, transit_time, transit_duration)
    emit("checks", "done")

    # 6. Analitik Limb-Darkened Ön Fit & SNR Hesabı
    emit("fit", "start")
    print("[6/8] Fiziksel Limb-Darkened Ön Uydurma & Gerçek SNR Hesabı...")
    folded_lc = flat_lc.fold(period=best_period, epoch_time=transit_time)
    phase_window = float(np.clip(transit_duration * 3.0, 0.15, 0.50))
    mask = (folded_lc.time.value >= -phase_window) & (folded_lc.time.value <= phase_window)

    t_data = np.asarray(folded_lc.time.value[mask], dtype=np.float64)
    f_data = np.asarray(folded_lc.flux.value[mask], dtype=np.float64)

    # 7. Yıldız yoğunluğu kısıtlı Bayesian MCMC (θ = t0, Rp/R*, b, a/R*; T14 türetilir)
    print("[7/8] MCMC (32 yürüyücü, 1500 adım; a/R* için yıldız yoğunluğu önseli) çalıştırılıyor...")
    cadence = float(np.median(np.diff(np.sort(clean_lc.time.value)))) if len(clean_lc) > 2 else 0.0
    mcmc_kwargs = dict(nwalkers=24, nsteps=600, burn=200) if fast else {}
    fit = fit_transit(t_data, f_data, period=best_period, duration_guess=transit_duration,
                      depth_guess=transit_depth, stellar=stellar_data, u1=u1, u2=u2, exposure_time=cadence,
                      **mcmc_kwargs)
    flat_samples = fit["corner_samples"]
    fit_t0, fit_rp_rs, fit_dur, fit_b = fit["t0"], fit["rp_rs"], fit["duration"], fit["b"]
    fit_depth = max(1e-6, fit["depth"])
    fit_depth_err_plus, fit_depth_err_minus = fit["depth_err_plus"], fit["depth_err_minus"]

    # SNR: tüm geçişlerdeki tüm geçiş-içi noktalar üzerinden (alt örnekleme yok)
    full_phase = _phase(time_vals, best_period, transit_time + fit_t0)
    flux_all = np.asarray(flat_lc.flux.value, dtype=float)
    in_all = np.abs(full_phase) < fit_dur / 2.0
    sigma_all = _robust_std(flux_all[np.abs(full_phase) > 0.75 * fit_dur])
    n_in_transit = int(np.sum(in_all & np.isfinite(flux_all)))
    calculated_snr = float(fit_depth / max(1e-9, sigma_all) * np.sqrt(max(1, n_in_transit)))
    print(f"-> MCMC Sonucu: Rp/R* = {fit_rp_rs:.4f} | b = {fit_b:.2f} | T14 = {fit_dur * 24:.2f} sa | "
          f"a/R* = {fit['a_rs']:.2f} (önsel {fit['a_rs_prior']:.2f}) | SNR = {calculated_snr:.1f}")

    if not fast:
        print(f"-> Corner Plot üretiliyor: {corner_filename}")
        try:
            fig_corner = corner.corner(
                flat_samples,
                labels=[r"$t_0$ (Gün)", r"$R_p / R_\star$", r"$T_{14}$ (Gün)", r"Etki Param. ($b$)"],
                quantiles=[0.16, 0.5, 0.84],
                show_titles=True,
                title_fmt=".4f",
                color="darkblue"
            )
            fig_corner.savefig(corner_filename, dpi=120)
            plt.close(fig_corner)
        except Exception as corner_err:
            # Bir parametre sınıra yapıştıysa (dinamik aralık yok) grafik çizilemez; analiz sürmeli
            print(f"[!] Corner grafiği çizilemedi ({corner_err}).")
            corner_filename = None

    # 8. Astrofiziksel Dinamik Yörünge ve JWST TSM (Kempton et al. 2018) Hesapları
    p_years = best_period / 365.25
    a_au = float((m_star * (p_years ** 2)) ** (1.0 / 3.0))
    a_rsun = a_au * 215.032

    inclination_deg = round(fit["inclination_deg"], 2)

    r_earth = float(fit_rp_rs * (r_star * 109.076))
    t_eq = float(teff * np.sqrt((r_star * 0.00465047) / (2.0 * a_au)))

    # Chen & Kipping (2017) parçalı ampirik Kütle-Yarıçap bağıntısı ve ortalama molekül ağırlığı (mu)
    if r_earth < 1.23:
        m_est = r_earth ** 3.58
        mu_amu = 4.5  # İkincil/ağır atmosfer olasılığı
    elif r_earth < 4.0:
        m_est = 2.69 * (r_earth ** 1.30)
        mu_amu = 2.6  # Sub-Neptün / H2-He + su buharı karışımı
    elif r_earth < 14.26:
        m_est = 1.33 * (r_earth ** 1.70)
        mu_amu = 2.3  # Gaz devi (H2/He baskın)
    else:
        m_est = float(np.clip(r_earth ** 2.06, 50.0, 600.0))
        mu_amu = 2.3

    g_surf = float((m_est / max(0.1, r_earth ** 2)) * 9.80665)
    # Atmosferik ölçek yüksekliği: H = (k_B * T_eq) / (mu * m_u * g)
    scale_height_km = float((1.380649e-23 * t_eq) / (mu_amu * 1.660539e-27 * max(0.5, g_surf)) / 1000.0)
    # 1 ölçek yüksekliği başına transmisyon sinyali (ppm): 2 * Rp * H / R*^2
    atm_signal_ppm = float((2.0 * r_earth * (scale_height_km / 6371.0) / ((r_star * 109.076) ** 2)) * 1e6)
    jwst_status = "UYGUN (Yüksek Atmosferik Sinyal)" if atm_signal_ppm > 15.0 else "ZAYIF (Zorlu Hedef)"

    t_model = np.linspace(-phase_window, phase_window, 1000)
    f_model = fit["f0"] * limb_darkened_transit_flux(t_model, fit_t0, fit_rp_rs, fit_dur, fit_b, u1, u2)
    # Statik Matplotlib Çizimi
    if not fast:
        print(f"[8/8] Grafikler birleştiriliyor -> {plot_filename}")
        fig = plt.figure(figsize=(12, 10))

        ax1 = fig.add_subplot(3, 1, 1)
        flat_lc.scatter(ax=ax1, s=1, color="navy", alpha=0.5)
        ax1.set_title(f"{clean_target} ({mission_name}) Uzay Teleskobu Işık Eğrisi (Düzleştirilmiş Zaman Serisi)")
        ax1.set_ylabel("Normalize Akı")

        ax2 = fig.add_subplot(3, 1, 2)
        folded_lc.scatter(ax=ax2, s=2, color="crimson", alpha=0.55, label="Teleskop Verisi")
        ax2.plot(t_model, f_model, color="cyan", linewidth=2.5, label="Limb-Darkened Bayesian MCMC")
        ax2.set_title(
            f"MCMC En İyi Uydurma (Eğim: {inclination_deg}°, b: {fit_b:.2f}, "
            f"Derinlik: %{fit_depth * 100:.4f}, SNR: {calculated_snr:.1f})"
        )
        ax2.set_xlim(-phase_window, phase_window)
        ax2.set_xlabel("Yörünge Fazı (Gün)")
        ax2.set_ylabel("Normalize Akı")
        ax2.legend(loc="lower right")

        ax3 = fig.add_subplot(3, 1, 3)
        if tpf is None and tpf_loader is not None:
            tpf = tpf_loader()
        if tpf is not None:
            tpf.plot(ax=ax3, frame=min(100, len(tpf) - 1), aperture_mask=tpf.pipeline_mask, show_colorbar=False)
            ax3.set_title(f"{clean_target} {mission_name} 2D CCD Piksel Isı Haritası & Fotometrik Diyafram")
        else:
            ax3.text(0.5, 0.5, "2D Piksel Verisi Mevcut Değil", ha="center", va="center")

        plt.tight_layout()
        plt.savefig(plot_filename, dpi=150)
        plt.close()
    emit("fit", "done")

    return {
        "target": clean_target,
        "mission": mission_name,
        "detected": True,
        "detection_status": f"SİNYAL TESPİT EDİLDİ (BLS SNR {search['snr']:.1f}, {search['n_transits']} geçiş)",
        "n_transits": search["n_transits"],
        "odd_even_verdict": odd_even["verdict"],
        "secondary_status": secondary["status"],
        "secondary_verdict": secondary["verdict"],
        "period_correction": period_note or None,
        "period_correction_info": period_info,
        "additional_signals": [
            {"period_days": round(s["period"], 5), "depth_ppm": round(s["depth"] * 1e6, 1),
             "duration_hours": round(s["duration"] * 24, 2), "snr": round(s["snr"], 1),
             "n_transits": s["n_transits"], "odd_even_verdict": s["odd_even_verdict"],
             "secondary_verdict": s["secondary_verdict"], "ses_mes": round(s["ses_mes"], 3),
             "status": s["status"]}
            for s in additional
        ],
        "centroid_shift_arcsec": centroid["shift_arcsec"],
        "centroid_sigma": centroid["sigma"],
        "centroid_offset_arcsec": centroid_offset,
        "centroid_z": centroid_z,
        "centroid_method": centroid_method,
        "centroid_error": centroid_error,
        "rp_rs_err": [round(fit["rp_rs_err_minus"], 4), round(fit["rp_rs_err_plus"], 4)],
        "a_rs_err": [round(fit["a_rs_err_minus"], 3), round(fit["a_rs_err_plus"], 3)],
        "duration_hours_err": [round(fit["duration_err_minus"] * 24, 2), round(fit["duration_err_plus"] * 24, 2)],
        "secondary_sigma": secondary.get("sigma"),
        "secondary_depth_ppm": (float(secondary["depth"]) * 1e6) if secondary.get("depth") is not None else None,
        "lc_t": _finite_series(flat_lc)[0],
        "lc_f": _finite_series(flat_lc)[1],
        "transit_duration_days": float(fit_dur),
        "t0": round(float(transit_time + fit_t0), 5),
        "a_rs": round(float(fit["a_rs"]), 3) if fit.get("a_rs") is not None else None,
        "a_rs_prior": round(float(fit["a_rs_prior"]), 3) if fit.get("a_rs_prior") is not None else None,
        "ses_mes": round(float(search["ses_mes"]), 4) if search.get("ses_mes") is not None else None,
        "period_days": round(best_period, 5),
        "transit_depth_percent": round(fit_depth * 100, 4),
        "depth_err_plus": round(fit_depth_err_plus * 100, 4),
        "depth_err_minus": round(fit_depth_err_minus * 100, 4),
        "rp_rs_ratio": round(fit_rp_rs, 4),
        "transit_duration_hours": round(fit_dur * 24, 2),
        "inclination_deg": inclination_deg,
        "impact_param_b": round(fit_b, 2),
        "impact_param_b_err": [round(fit["b_err_minus"], 2), round(fit["b_err_plus"], 2)],
        "inclination_deg_err": [round(fit["inclination_err_minus"], 2), round(fit["inclination_err_plus"], 2)],
        "snr": round(calculated_snr, 1),
        "scale_height_km": round(scale_height_km, 1),
        "atm_signal_ppm": round(atm_signal_ppm, 1),
        "jwst_status": jwst_status,
        "centroid_status": centroid_status,
        "centroid_verdict": centroid_verdict,
        "odd_even_status": odd_even_status,
        "odd_even_sigma": round(odd_even_sigma, 2),
        "semi_major_axis_au": round(a_au, 4),
        "plot_path": plot_filename,
        "corner_path": corner_filename,
        "output_dir": str(output_dir),
        "folded_t": t_data,
        "folded_f": f_data,
        "model_t": t_model,
        "model_f": f_model
    }


if __name__ == "__main__":
    print(analyze_target("Kepler-7"))