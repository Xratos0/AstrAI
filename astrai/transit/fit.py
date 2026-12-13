"""Geçiş modeli ve uydurma: kenar kararmalı akı, geometri yardımcıları, yoğunluk önselli MCMC.

transit_analyzer.py'den mantık değişmeden taşındı; adlar transit_analyzer üzerinden de erişilebilir.
"""
import numpy as np
import emcee


def _robust_std(x):
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    if x.size < 2:
        return np.nan
    return float(1.4826 * np.median(np.abs(x - np.median(x))))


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
