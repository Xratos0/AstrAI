"""Transit analiz hattı (indirme, arama, doğrulama testleri, MCMC, raporlama).

Saf hesaplar astrai.transit.{search,checks,fit} alt modüllerine taşındı; adlar burada yeniden bağlanır.
Not: buradaki sabitleri (ör. transit_analyzer.SNR_THRESHOLD) yeniden atamak taşınan koda ulaşmaz;
taşınan fonksiyonlar kendi modüllerindeki adları okur.
"""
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
from astrai.transit.checks import (CENTROID_ARCSEC_LIMIT, CENTROID_VERDICTS, DIFF_IMAGE_MIN_SNR,
                                   DIFF_IMAGE_OFFSET_LIMIT, DIFF_IMAGE_WINDOW_HALF, DIFF_IMAGE_Z_LIMIT, ODD_EVEN_SIGMA_LIMIT,
                                   PLATE_SCALE_ARCSEC, PSF_ARCSEC, SECONDARY_RATIO_LIMIT,
                                   SECONDARY_SIGMA_LIMIT, UNTESTED, _diff_image_decision, _window_centroid,
                                   _window_sum, centroid_test, diff_image_verdict, difference_image_test,
                                   odd_even_test, resolve_period_alias, secondary_eclipse_test)
from astrai.transit.fit import (_robust_std, a_over_rstar, center_depth, estimate_limb_darkening, fit_transit,
                                limb_darkened_transit_flux, t14_days)
# Canlı BLS havuzu astrai.transit.search._BLS_POOL'dur; buradaki _BLS_POOL yalnızca içe aktarma anındaki değerdir.
from astrai.transit.search import (LONG_BAND_BIN_DAYS, LONG_DURATIONS, LONG_EVENT_DURATION_MARGIN,
                                   LONG_EVENT_SNR, MAX_SES_TO_MES, MIN_TRANSITS_LONG, MIN_TRANSITS_SHORT,
                                   PEAKS_PER_BAND, SHORT_BAND_MAX_BASELINE, SHORT_BAND_MAX_PERIOD,
                                   SHORT_DURATIONS, SINGLE_EVENT_VETO_ROUNDS, SNR_THRESHOLD, _BLS_FIELDS,
                                   _BLS_MIN_CHUNK, _BLS_POOL, _BLS_POOL_LOCK, _BLS_WORKERS, _arrays, _bin,
                                   _bls_power, _period_grid, _phase, _refine, _single_event_ratio,
                                   _strongest_event_time, _top_peaks, long_event_mask, max_event_duration,
                                   search_transit, transit_mask)
from catalog_engine import get_stellar_parameters, normalize_target_name

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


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
        # Dış sağlayıcılar token vermeyebilir ya da tanınmayan token verebilir (ör. "shift"):
        # yalnızca CENTROID_VERDICTS içindeki token saklanır, aksi halde tek legacy ayrıştırıcıya düşülür.
        di_token = diff_img.get("verdict")
        if di_token not in CENTROID_VERDICTS:
            di_token = None
        # vetting ile aynı temkinli birleştirme: SHIFT dışında token ya da metin UNTESTED diyorsa benimsenmez
        di_untested = di_token == "UNTESTED" or (
            di_token != "SHIFT" and _legacy.check_verdict_from_status(di_status) == "UNTESTED")
        if di_status and not di_untested:
            centroid_status = str(di_status)
            try:
                centroid_verdict = di_token or _legacy.centroid_verdict_from_status(centroid_status)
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