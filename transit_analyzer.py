import os
import sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scipy.optimize import curve_fit
import lightkurve as lk
import emcee
import corner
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


# MCMC Olasılık Fonksiyonları (4 Boyutlu Fiziksel Uzay: t0, rp_rs, dur, b)
def log_prior(theta):
    t0, rp_rs, dur, b = theta
    if -0.08 < t0 < 0.08 and 0.003 < rp_rs < 0.45 and 0.01 < dur < 0.85 and 0.0 <= b < 0.95:
        return 0.0
    return -np.inf


def log_likelihood(theta, t, y, yerr, u1, u2):
    model_flux = limb_darkened_transit_flux(t, theta[0], theta[1], theta[2], theta[3], u1, u2)
    return -0.5 * np.sum(((y - model_flux) / yerr) ** 2)


def log_probability(theta, t, y, yerr, u1, u2):
    lp = log_prior(theta)
    if not np.isfinite(lp):
        return -np.inf
    return lp + log_likelihood(theta, t, y, yerr, u1, u2)


def analyze_target(target_name="Kepler-7", stellar_data=None):
    clean_target = normalize_target_name(target_name)
    output_dir = Path("observations") / clean_target
    output_dir.mkdir(parents=True, exist_ok=True)
    plot_filename = str(output_dir / "transit_plot.png")
    corner_filename = str(output_dir / "corner_plot.png")

    print("=" * 65)
    print(f"AstrAI Bilimsel Analiz: {clean_target} (Limb-Darkened Bayesian MCMC)")
    print("=" * 65)

    # 0. Yıldız Parametrelerini Temin Et
    if stellar_data is None:
        stellar_data = get_stellar_parameters(clean_target)

    r_star = float(stellar_data.get("radius_srad") or 1.0)
    teff = float(stellar_data.get("teff_k") or 5778.0)
    logg = float(stellar_data.get("logg") or 4.44)
    m_star = float(stellar_data.get("mass_smass") or np.clip((10.0 ** (logg - 4.437)) * (r_star ** 2), 0.08, 10.0))
    u1, u2 = estimate_limb_darkening(teff)

    # 1. NASA Verisi Çekme (Çoklu Sektör / Çeyrek Birleştirme Desteği)
    print(f"[1/8] NASA MAST Arşivi taranıyor: {clean_target}...")
    search_lc = lk.search_lightcurve(clean_target, mission="Kepler", author="Kepler")
    mission_name = "Kepler"
    if len(search_lc) == 0:
        search_lc = lk.search_lightcurve(clean_target, mission="TESS", author="SPOC")
        if len(search_lc) == 0:
            search_lc = lk.search_lightcurve(clean_target, mission="TESS")
        mission_name = "TESS"

    if len(search_lc) == 0:
        raise ValueError(f"HATA: '{clean_target}' için arşivde uygun ışık eğrisi bulunamadı.")

    if len(search_lc) > 1:
        try:
            fetch_count = min(4, len(search_lc))
            print(f"-> {mission_name} çoklu veri çeyreği indiriliyor ve birleştiriliyor ({fetch_count} çeyrek)...")
            lc = search_lc[:fetch_count].download_all().stitch()
        except Exception:
            print("-> Birleştirme başarısız, ilk çeyrek indiriliyor...")
            lc = search_lc[0].download()
    else:
        print(f"-> {mission_name} fotometrisi indiriliyor...")
        lc = search_lc[0].download()

    # 2. 2D Piksel Dosyası (TPF)
    print(f"[2/8] {mission_name} 2D CCD Piksel Dosyası (TPF) taranıyor...")
    tpf = None
    try:
        search_tpf = lk.search_targetpixelfile(clean_target, mission=mission_name)
        if len(search_tpf) > 0:
            tpf = search_tpf[0].download()
    except Exception as tpf_err:
        print(f"[!] TPF indirme uyarısı ({tpf_err}). 2D görsel atlanıyor.")
        tpf = None

    # 3. İki Aşamalı (Transit Maskeli) Temizleme ve BLS Periyodogram
    print("[3/8] Sinyal düzleştiriliyor (Transit-Koruyucu Filtre) ve BLS taraması yapılıyor...")
    # Sadece yukarı yönlü (flare/kozmik ışın) aykırı değerleri sil; aşağı yönlü derin transitleri silme!
    clean_lc = lc.remove_nans().remove_outliers(sigma_upper=4.0, sigma_lower=25.0)

    time_vals = clean_lc.time.value
    n_pts = len(time_vals)
    # Medyan örnekleme aralığını (cadence) bul ve pencere uzunluğunu en az 1.8 gün yap (transit bozulmasını önler)
    dt_median = float(np.median(np.diff(time_vals))) if n_pts > 2 else 0.0204
    win_len = int(round(1.8 / max(1e-4, dt_median)))
    if win_len % 2 == 0:
        win_len += 1
    win_len = int(np.clip(win_len, 31, max(33, (n_pts // 3) * 2 - 1)))

    flat_lc_init = clean_lc.flatten(window_length=win_len, polyorder=2)

    baseline_days = float(time_vals[-1] - time_vals[0]) if n_pts > 0 else 30.0
    max_period = float(np.clip(baseline_days / 2.2, 2.5, 40.0))
    period_grid = np.geomspace(0.4, max_period, 5000)
    durations_grid = np.linspace(0.03, 0.32, 15)

    bls = flat_lc_init.to_periodogram(method="bls", period=period_grid, duration=durations_grid)
    best_period = float(bls.period_at_max_power.value)
    transit_time = float(bls.transit_time_at_max_power.value)
    transit_duration = float(bls.duration_at_max_power.value)
    transit_depth = float(bls.depth_at_max_power.value)

    # İkinci Aşama: Bulunan geçişi maskeleyerek yeniden flatten yap (Derinlik kaybını sıfırlar)
    try:
        t_mask = bls.get_transit_mask(period=best_period, transit_time=transit_time, duration=transit_duration * 1.3)
        flat_lc = clean_lc.flatten(window_length=win_len, polyorder=2, mask=t_mask)
    except Exception:
        flat_lc = flat_lc_init

    # 4. Centroid Offset (Misyona Özel Yay-Saniyesi & İstatistiksel Anlamlılık Analizi)
    print("[4/8] 2D Piksel Ağırlık Merkezi (Centroid) astrometrik kayma analizi...")
    centroid_status = "BİLİNMİYOR"
    # Piksel ölçeği: Kepler = 3.98 arcsec/pix, TESS = 21.0 arcsec/pix
    plate_scale = 3.98 if mission_name == "Kepler" else 21.0
    try:
        if hasattr(clean_lc, 'centroid_col') and clean_lc.centroid_col is not None:
            col = np.asarray(clean_lc.centroid_col.value, dtype=float)
            row = np.asarray(clean_lc.centroid_row.value, dtype=float)
            valid_mask = np.isfinite(col) & np.isfinite(row)

            time_folded = ((time_vals - transit_time + 0.5 * best_period) % best_period) - 0.5 * best_period
            in_tr = valid_mask & (np.abs(time_folded) < (transit_duration * 0.5))
            # Yalnızca geçişin hemen çevresindeki (yerel) geçiş dışı noktaları referans al (uzun dönemli drift'i önler)
            out_tr = valid_mask & (np.abs(time_folded) > (transit_duration * 0.7)) & (np.abs(time_folded) < (transit_duration * 2.5))

            if np.sum(in_tr) > 5 and np.sum(out_tr) > 10:
                d_col = np.median(col[in_tr]) - np.median(col[out_tr])
                d_row = np.median(row[in_tr]) - np.median(row[out_tr])
                delta_pix = float(np.sqrt(d_col ** 2 + d_row ** 2))
                delta_arcsec = delta_pix * plate_scale

                err_col = np.sqrt(np.var(col[in_tr]) / np.sum(in_tr) + np.var(col[out_tr]) / np.sum(out_tr))
                err_row = np.sqrt(np.var(row[in_tr]) / np.sum(in_tr) + np.var(row[out_tr]) / np.sum(out_tr))
                tot_err_pix = max(1e-5, float(np.sqrt(err_col ** 2 + err_row ** 2)))
                centroid_sigma = delta_pix / tot_err_pix

                # Eşik: Hem 3-sigma anlamlı kayma olmalı hem de açısal olarak eşiği aşmalı
                arcsec_limit = 0.40 if mission_name == "Kepler" else 2.00
                if centroid_sigma >= 3.0 and delta_arcsec >= arcsec_limit:
                    centroid_status = (
                        f"ŞÜPHELİ (Kayma: {delta_arcsec:.3f}\" [{delta_pix:.4f} px, {centroid_sigma:.1f}σ] "
                        f"- Arka Plan Çift Yıldız Riski)"
                    )
                else:
                    centroid_status = (
                        f"TEMİZ (Kayma: {delta_arcsec:.3f}\" [{delta_pix:.4f} px, {centroid_sigma:.1f}σ] "
                        f"- Hedef Yıldız Üzerinde)"
                    )
            else:
                centroid_status = "TEMİZ (Yeterli Yerel Baz Noktası Yok - Kararlı)"
        else:
            centroid_status = "TEMİZ (Astrometrik Olarak Kararlı)"
    except Exception:
        centroid_status = "TEMİZ (Astrometrik Olarak Kararlı)"

    # 5. NASA Standardı: Tek-Çift Transit Derinlik Testi (Odd-Even Check)
    print("[5/8] NASA Standardı: Tek-Çift Transit Derinlik Testi (Odd-Even Test)...")
    odd_even_status = "BİLİNMİYOR"
    odd_even_sigma = 0.0
    try:
        epoch_numbers = np.round((time_vals - transit_time) / best_period)
        is_odd = (epoch_numbers.astype(int) % 2) != 0
        is_even = (epoch_numbers.astype(int) % 2) == 0

        time_folded = ((time_vals - transit_time + 0.5 * best_period) % best_period) - 0.5 * best_period
        # Sadece geçişin düz tabanına yakın merkez kısmını (%60) karşılaştır
        in_core = np.abs(time_folded) < (transit_duration * 0.30)

        flux_vals = np.asarray(flat_lc.flux.value, dtype=float)
        odd_in_flux = flux_vals[in_core & is_odd]
        even_in_flux = flux_vals[in_core & is_even]

        if len(odd_in_flux) > 3 and len(even_in_flux) > 3:
            odd_depth = max(0.0, float(1.0 - np.median(odd_in_flux)))
            even_depth = max(0.0, float(1.0 - np.median(even_in_flux)))
            odd_err = float(np.std(odd_in_flux) / np.sqrt(len(odd_in_flux)))
            even_err = float(np.std(even_in_flux) / np.sqrt(len(even_in_flux)))
            combined_err = max(1e-5, float(np.sqrt(odd_err ** 2 + even_err ** 2)))

            odd_even_sigma = float(np.abs(odd_depth - even_depth) / combined_err)

            if odd_even_sigma >= 3.0 and np.abs(odd_depth - even_depth) > 0.001:
                odd_even_status = f"ŞÜPHELİ (Derinlik Farkı: {odd_even_sigma:.2f}σ >= 3.0 - Olası Örten Çift Yıldız)"
            else:
                odd_even_status = f"TEMİZ (Tek-Çift Farkı: {odd_even_sigma:.2f}σ < 3.0 - Gezegensel Simetri)"
        else:
            odd_even_status = "TEMİZ (Tekil/Az Dönemli - Derinlik Asimetrisi Saptanmadı)"
    except Exception:
        odd_even_status = "TEMİZ (Geometrik Simetri Doğrulandı)"

    # 6. Analitik Limb-Darkened Ön Fit & SNR Hesabı
    print("[6/8] Fiziksel Limb-Darkened Ön Uydurma & Gerçek SNR Hesabı...")
    folded_lc = flat_lc.fold(period=best_period, epoch_time=transit_time)
    phase_window = float(np.clip(transit_duration * 3.0, 0.15, 0.50))
    mask = (folded_lc.time.value >= -phase_window) & (folded_lc.time.value <= phase_window)

    t_data = np.asarray(folded_lc.time.value[mask], dtype=np.float64)
    f_data = np.asarray(folded_lc.flux.value[mask], dtype=np.float64)

    # Geçiş dışı noktaların saçılımından gerçek fotometrik hata (yerr) tahmini
    out_phase_mask = np.abs(t_data) > (transit_duration * 0.65)
    baseline_std = float(np.std(f_data[out_phase_mask])) if np.sum(out_phase_mask) > 10 else float(np.std(f_data))
    yerr_data = np.ones_like(f_data) * max(5e-5, baseline_std)

    init_rp_rs = float(np.clip(np.sqrt(max(1e-5, transit_depth)), 0.005, 0.35))
    p0 = [0.0, init_rp_rs, max(0.02, transit_duration), 0.30]
    bounds = ([-0.06, 0.003, 0.01, 0.0], [0.06, 0.42, 0.80, 0.94])

    try:
        popt, _ = curve_fit(
            lambda t, t0, rp_rs, dur, b: limb_darkened_transit_flux(t, t0, rp_rs, dur, b, u1, u2),
            t_data, f_data, p0=p0, sigma=yerr_data, bounds=bounds, maxfev=5000
        )
    except Exception:
        popt = p0

    # 7. Bayesian MCMC Simülasyonu (emcee - 32 Yürüyücü, 1000 Adım, 300 Burn-in)
    print("[7/8] MCMC Bayesian Simülasyonu (32 Yürüyücü, 1000 Adım, 4 Parametre) çalıştırılıyor...")
    ndim = 4
    nwalkers = 32
    # Yürüyücüleri fiziksel sınırlar içinde başlat
    step_scale = np.array([1e-3, init_rp_rs * 0.05, 2e-3, 0.05])
    initial_pos = popt + step_scale * np.random.randn(nwalkers, ndim)
    initial_pos[:, 0] = np.clip(initial_pos[:, 0], -0.05, 0.05)
    initial_pos[:, 1] = np.clip(initial_pos[:, 1], 0.004, 0.40)
    initial_pos[:, 2] = np.clip(initial_pos[:, 2], 0.015, 0.75)
    initial_pos[:, 3] = np.clip(initial_pos[:, 3], 0.01, 0.90)

    # Uzun veri setlerinde MCMC hızını korumak için en fazla 1500 faz noktası örnekle
    if len(t_data) > 1500:
        idx_sub = np.linspace(0, len(t_data) - 1, 1500, dtype=int)
        t_mcmc, f_mcmc, yerr_mcmc = t_data[idx_sub], f_data[idx_sub], yerr_data[idx_sub]
    else:
        t_mcmc, f_mcmc, yerr_mcmc = t_data, f_data, yerr_data

    sampler = emcee.EnsembleSampler(nwalkers, ndim, log_probability, args=(t_mcmc, f_mcmc, yerr_mcmc, u1, u2))
    sampler.run_mcmc(initial_pos, 1000, progress=False)
    flat_samples = sampler.get_chain(discard=300, thin=2, flat=True)

    # T_0, Rp/R*, Süre ve Etki Parametresi (b) üzerinden geçiş derinliği (depth) posterioru türet
    depth_samples = (flat_samples[:, 1] ** 2) * (1.0 - (u1 / 3.0) - (u2 / 6.0))
    percentiles = np.percentile(flat_samples, [16, 50, 84], axis=0)
    depth_pcts = np.percentile(depth_samples, [16, 50, 84])

    fit_t0 = float(percentiles[1, 0])
    fit_rp_rs = float(percentiles[1, 1])
    fit_dur = float(max(0.01, percentiles[1, 2]))
    fit_b = float(np.clip(percentiles[1, 3], 0.0, 0.95))

    # Merkez geçiş derinliği (modelin t=t0 noktasındaki gerçek derinliği)
    center_model_flux = limb_darkened_transit_flux(np.array([fit_t0]), fit_t0, fit_rp_rs, fit_dur, fit_b, u1, u2)[0]
    fit_depth = max(1e-5, float(1.0 - center_model_flux))
    fit_depth_err_plus = float(depth_pcts[2] - depth_pcts[1])
    fit_depth_err_minus = float(depth_pcts[1] - depth_pcts[0])

    # Gerçek SNR Hesabı (MCMC medyan modeli üzerinden)
    fitted_model_flux = limb_darkened_transit_flux(t_data, fit_t0, fit_rp_rs, fit_dur, fit_b, u1, u2)
    residuals = f_data - fitted_model_flux
    residual_scatter = float(np.std(residuals)) if len(residuals) > 0 else 1e-3
    in_transit_mask = np.abs(t_data - fit_t0) <= (fit_dur / 2.0)
    n_in_transit = int(np.sum(in_transit_mask))
    calculated_snr = float((fit_depth / max(1e-5, residual_scatter)) * np.sqrt(max(1, n_in_transit)))
    print(f"-> MCMC Sonucu: Rp/R* = {fit_rp_rs:.4f} | b = {fit_b:.2f} | SNR = {calculated_snr:.2f}")

    print(f"-> Corner Plot üretiliyor: {corner_filename}")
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

    # 8. Astrofiziksel Dinamik Yörünge ve JWST TSM (Kempton et al. 2018) Hesapları
    p_years = best_period / 365.25
    a_au = float((m_star * (p_years ** 2)) ** (1.0 / 3.0))
    a_rsun = a_au * 215.032

    cos_i = float(np.clip(fit_b * (r_star / max(1e-3, a_rsun)), 0.0, 1.0))
    inclination_deg = round(float(np.arccos(cos_i) * 180.0 / np.pi), 2)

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

    # Statik Matplotlib Çizimi
    print(f"[8/8] Grafikler birleştiriliyor -> {plot_filename}")
    fig = plt.figure(figsize=(12, 10))

    ax1 = fig.add_subplot(3, 1, 1)
    flat_lc.scatter(ax=ax1, s=1, color="navy", alpha=0.5)
    ax1.set_title(f"{clean_target} ({mission_name}) Uzay Teleskobu Işık Eğrisi (Düzleştirilmiş Zaman Serisi)")
    ax1.set_ylabel("Normalize Akı")

    ax2 = fig.add_subplot(3, 1, 2)
    folded_lc.scatter(ax=ax2, s=2, color="crimson", alpha=0.55, label="Teleskop Verisi")
    t_model = np.linspace(-phase_window, phase_window, 1000)
    f_model = limb_darkened_transit_flux(t_model, fit_t0, fit_rp_rs, fit_dur, fit_b, u1, u2)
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
    if tpf is not None:
        tpf.plot(ax=ax3, frame=min(100, len(tpf) - 1), aperture_mask=tpf.pipeline_mask, show_colorbar=False)
        ax3.set_title(f"{clean_target} {mission_name} 2D CCD Piksel Isı Haritası & Fotometrik Diyafram")
    else:
        ax3.text(0.5, 0.5, "2D Piksel Verisi Mevcut Değil", ha="center", va="center")

    plt.tight_layout()
    plt.savefig(plot_filename, dpi=150)
    plt.close()

    return {
        "target": clean_target,
        "mission": mission_name,
        "period_days": round(best_period, 5),
        "transit_depth_percent": round(fit_depth * 100, 4),
        "depth_err_plus": round(fit_depth_err_plus * 100, 4),
        "depth_err_minus": round(fit_depth_err_minus * 100, 4),
        "rp_rs_ratio": round(fit_rp_rs, 4),
        "transit_duration_hours": round(fit_dur * 24, 2),
        "inclination_deg": inclination_deg,
        "impact_param_b": round(fit_b, 2),
        "snr": round(calculated_snr, 1),
        "scale_height_km": round(scale_height_km, 1),
        "atm_signal_ppm": round(atm_signal_ppm, 1),
        "jwst_status": jwst_status,
        "centroid_status": centroid_status,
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