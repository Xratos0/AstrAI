import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
import numpy as np
import lightkurve as lk
from catalog_engine import get_stellar_parameters, normalize_target_name
from ml_validator import evaluate_exoplanet_signal

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def _scan_single_target(raw_target):
    """Tek bir yıldızı indirir, transit-koruyucu BLS koşar ve ML kararı döndürür."""
    target = normalize_target_name(raw_target)
    try:
        search_lc = lk.search_lightcurve(target, mission="Kepler", author="Kepler")
        if len(search_lc) == 0:
            search_lc = lk.search_lightcurve(target, mission="TESS", author="SPOC")
            if len(search_lc) == 0:
                search_lc = lk.search_lightcurve(target, mission="TESS")

        if len(search_lc) == 0:
            return {
                "Hedef Yıldız": target,
                "Durum": "⚪ VERİ BULUNAMADI",
                "Periyot (Gün)": "-",
                "SNR": "-",
                "Gezegen Olasılığı": "-",
                "Teşhis": "NASA MAST arşivinde fotometrik veri yok"
            }

        lc = search_lc[0].download()
        clean_lc = lc.remove_nans().remove_outliers(sigma_upper=4.0, sigma_lower=25.0)

        time_vals = clean_lc.time.value
        n_pts = len(time_vals)
        dt_med = float(np.median(np.diff(time_vals))) if n_pts > 2 else 0.0204
        win_len = int(round(1.8 / max(1e-4, dt_med)))
        if win_len % 2 == 0:
            win_len += 1
        win_len = int(np.clip(win_len, 31, max(33, (n_pts // 3) * 2 - 1)))

        flat_lc = clean_lc.flatten(window_length=win_len, polyorder=2)

        baseline_days = float(time_vals[-1] - time_vals[0]) if n_pts > 0 else 30.0
        max_period = float(np.clip(baseline_days / 2.2, 2.5, 30.0))
        period_grid = np.geomspace(0.4, max_period, 3000)

        bls = flat_lc.to_periodogram(method="bls", period=period_grid, duration=np.linspace(0.03, 0.30, 10))

        best_period = float(bls.period_at_max_power.value)
        transit_time = float(bls.transit_time_at_max_power.value)
        transit_duration = float(bls.duration_at_max_power.value)
        transit_depth = float(bls.depth_at_max_power.value)

        # Gerçek geçiş içi nokta sayısına (N_in) dayalı fiziksel SNR hesabı
        folded_time = ((time_vals - transit_time + 0.5 * best_period) % best_period) - 0.5 * best_period
        in_tr_mask = np.abs(folded_time) <= (transit_duration * 0.5)
        out_tr_mask = np.abs(folded_time) > (transit_duration * 0.7)

        flux_vals = np.asarray(flat_lc.flux.value, dtype=float)
        noise_est = float(np.std(flux_vals[out_tr_mask])) if np.sum(out_tr_mask) > 10 else float(np.std(flux_vals))
        n_in_pts = int(np.sum(in_tr_mask))
        real_snr = float((transit_depth / max(1e-5, noise_est)) * np.sqrt(max(1, n_in_pts)))

        transit_data = {
            "period_days": round(best_period, 4),
            "transit_depth_percent": round(transit_depth * 100.0, 4),
            "transit_duration_hours": round(transit_duration * 24.0, 2),
            "snr": round(real_snr, 1)
        }

        stellar_data = get_stellar_parameters(target)
        ml_res = evaluate_exoplanet_signal(transit_data, stellar_data)

        is_candidate = ml_res["planet_prob"] >= 50.0 and real_snr >= 7.1
        status_badge = "🟢 GEZEGEN ADAYI / KEŞİF" if is_candidate else "🔴 SAHTE POZİTİF / GÜRÜLTÜ"

        return {
            "Hedef Yıldız": target,
            "Durum": status_badge,
            "Periyot (Gün)": f"{best_period:.4f}",
            "SNR": f"{real_snr:.1f}",
            "Gezegen Olasılığı": f"%{ml_res['planet_prob']:.1f}",
            "Teşhis": f"{ml_res['decision']} (Rp: {ml_res['estimated_radius_earth']} R_Dünya)"
        }

    except Exception as e:
        return {
            "Hedef Yıldız": target,
            "Durum": "⚠️ HATA",
            "Periyot (Gün)": "-",
            "SNR": "-",
            "Gezegen Olasılığı": "-",
            "Teşhis": f"İşlem hatası: {str(e)[:45]}"
        }


def run_blind_survey(target_list, progress_callback=None):
    """
    Verilen yıldız listesini paralel iş parçacıklarıyla (ThreadPool) tarar ve
    Keşif Tablosu (Discovery Table) döndürür.
    """
    clean_targets = [t.strip() for t in target_list if t.strip()]
    total_targets = len(clean_targets)
    if total_targets == 0:
        return []

    print("\n" + "=" * 65)
    print(f"AstrAI Otonom Tarama Robotu Başlatıldı: {total_targets} Hedef Taranacak")
    print("=" * 65)

    results_map = {}
    # MAST API dar boğazını aşmak için 2 paralel işçiyle güvenli tarama
    with ThreadPoolExecutor(max_workers=2) as executor:
        future_to_target = {executor.submit(_scan_single_target, t): t for t in clean_targets}
        completed = 0
        for future in as_completed(future_to_target):
            t_raw = future_to_target[future]
            res = future.result()
            results_map[t_raw] = res
            completed += 1
            if progress_callback:
                progress_callback(completed / total_targets, desc=f"{res['Hedef Yıldız']} tamamlandı ({completed}/{total_targets})")

    # Kullanıcının girdiği sırayı koru
    survey_results = [results_map[t] for t in clean_targets]
    return survey_results