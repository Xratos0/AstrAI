import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

import numpy as np

from catalog_engine import get_stellar_parameters, normalize_target_name
from ml_validator import evaluate_exoplanet_signal
from transit_analyzer import (
    _clean, _flatten, _stitch, centroid_test, fetch_light_curves, odd_even_test,
    resolve_period_alias, search_transit, secondary_eclipse_test, transit_mask,
)
from vetting import decide

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def _row(target, status, period="-", snr="-", prob="-", note=""):
    return {"Hedef Yıldız": target, "Durum": status, "Periyot (Gün)": period, "SNR": snr,
            "Gezegen Olasılığı (ML)": prob, "Teşhis": note}


def _scan_single_target(raw_target):
    """Tek yıldız için ana analizle aynı arama ve sahte pozitif testleri (MCMC hariç)."""
    target = normalize_target_name(raw_target)
    try:
        segments, mission = fetch_light_curves(target)
        clean_lc = _clean(_stitch(segments))
        flat = _flatten(clean_lc)
        stellar = get_stellar_parameters(target)
        search = search_transit(flat, stellar=stellar)
        if not search["detected"]:
            return _row(target, "SİNYAL YOK", snr=f"{search['snr']:.1f}",
                        note=f"{mission}: en güçlü aday SNR {search['snr']:.1f}, {search['n_transits']} geçiş")

        period, t0, dur = search["period"], search["t0"], search["duration"]
        flat = _flatten(clean_lc, mask=transit_mask(clean_lc.time.value, period, t0, dur * 1.3))
        t, f = flat.time.value, flat.flux.value
        alias = resolve_period_alias(t, f, period, t0, dur)
        period, t0 = alias["period"], alias["t0"]

        odd_even = odd_even_test(t, f, period, t0, dur)
        secondary = secondary_eclipse_test(t, f, period, t0, dur)
        centroid = centroid_test(segments, period, t0, dur, mission)
        transit_data = {
            "detected": True, "mission": mission, "period_days": round(period, 5), "snr": round(search["snr"], 1),
            "transit_depth_percent": round(search["depth"] * 100.0, 4),
            "rp_rs_ratio": float(np.sqrt(max(search["depth"], 0.0))),
            "transit_duration_hours": round(dur * 24.0, 2),
            "odd_even_verdict": odd_even["verdict"], "odd_even_status": odd_even["status"],
            "secondary_verdict": secondary["verdict"], "secondary_status": secondary["status"],
            "centroid_status": centroid["status"],
        }
        ml = evaluate_exoplanet_signal(transit_data, stellar)
        verdict = decide(transit_data, ml, known_planets=stellar.get("known_planets"))
        note = f"Rp ≈ {ml['estimated_radius_earth']} R⊕; " + "; ".join(verdict["reasons"][:2])
        if alias["action"] != "KEPT":
            note = f"Periyot {alias['action']} düzeltildi; " + note
        return _row(target, verdict["status"], f"{period:.5f}", f"{search['snr']:.1f}",
                    f"%{ml['planet_prob']:.1f}", note)
    except Exception as e:
        return _row(target, "⚠️ HATA", note=f"İşlem hatası: {str(e)[:80]}")


def run_blind_survey(target_list, progress_callback=None):
    """Yıldız listesini paralel tarar ve kural tabanlı statülerle tablo döndürür."""
    clean_targets = [t.strip() for t in target_list if t.strip()]
    total_targets = len(clean_targets)
    if total_targets == 0:
        return []

    print("\n" + "=" * 65)
    print(f"AstrAI Tarama: {total_targets} hedef")
    print("=" * 65)

    results_map = {}
    # MAST API dar boğazını aşmak için 2 paralel işçi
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

    return [results_map[t] for t in clean_targets]
