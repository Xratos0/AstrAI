"""Periyot araması: iki bantlı BLS, periyot ızgarası, tepe seçimi, tekil olay ve uzun olay maskeleri.

transit_analyzer.py'den mantık değişmeden taşındı; adlar transit_analyzer üzerinden de erişilebilir.
"""
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
import numpy as np
from astropy.timeseries import BoxLeastSquares
from astrai.transit.fit import _robust_std, a_over_rstar, t14_days


SNR_THRESHOLD = 7.1  # Kepler/TESS standart tespit eşiği


def _phase(time_vals, period, t0):
    return ((time_vals - t0 + 0.5 * period) % period) - 0.5 * period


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
