"""Doğrulama testleri: tek-çift, ikincil tutulma, periyot alias, centroid ve fark görüntüsü hesapları.

transit_analyzer.py'den mantık değişmeden taşındı; adlar transit_analyzer üzerinden de erişilebilir.
"""
import warnings
import numpy as np
from astrai.transit.fit import _robust_std
from astrai.transit.search import (MIN_TRANSITS_LONG, MIN_TRANSITS_SHORT, SHORT_BAND_MAX_PERIOD, _phase,
                                   transit_mask)


PLATE_SCALE_ARCSEC = {"Kepler": 3.98, "TESS": 21.0}
CENTROID_ARCSEC_LIMIT = {"Kepler": 0.40, "TESS": 2.00}
UNTESTED = "TEST EDİLEMEDİ"
# Geçerli yapısal centroid verdict token'ları; dışındaki token (ör. "shift") yok sayılır, metne düşülür.
CENTROID_VERDICTS = ("OK", "SHIFT", "UNTESTED")
# Yapısal karar kayıtları (vetting.vetting_checks) eşikleri buradan okur; elle kopyalanmaz.
ODD_EVEN_SIGMA_LIMIT = 3.0       # tek-çift derinlik farkı anlamlılığı (Kepler DV standart kuralı)
SECONDARY_SIGMA_LIMIT = 3.0      # faz 0.5 ikincil tutulma anlamlılığı
SECONDARY_RATIO_LIMIT = 0.10     # ikincil/birincil derinlik oranı alt sınırı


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
