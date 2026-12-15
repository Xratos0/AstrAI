"""PSPL (nokta kaynak, nokta mercek) fiti. Zaman gün, parlaklık mag; akı yalnızca burada."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.optimize import minimize

from astrai.microlens.schema import MLLightCurve

U0_BOUNDS = (1e-4, 3.0)
TE_BOUNDS = (0.05, 500.0)  # gün
# Başlangıç kuralları (spec bunları sabitlemez; C5 düzeltme turu 1):
# t0 adayları = medyan kutularının en parlakları (< MIN_BIN_PTS noktalı kutu yok sayılır,
# tek aykırı nokta kazanamaz) + her zaman tek en parlak noktanın zamanı (seyrek örneklemede
# kısa olay); her aday için u0 × tE ızgarasında kaba χ²; en iyi N_FULL aday tam
# Nelder-Mead ile optimize edilir, en iyisi bir kez daha yeniden başlatılır.
BIN_WIDTHS = (0.1, 1.0)  # gün: kısa olaylar için dar, zayıf uzun olaylar için geniş kutu
MIN_BIN_PTS = 3
N_CAND_PER_WIDTH = 3
T0_SEP_DAYS = 5.0  # adaylar arası en küçük ayrım
U0_GRID = (0.01, 0.05, 0.15, 0.4, 1.0)
TE_GRID = (0.1, 0.3, 1.0, 3.0, 10.0, 30.0, 100.0)  # gün
N_FULL = 3
N_BRIGHT = 5  # yedek: hiç geçerli kutu yoksa en parlak 5 noktanın medyan zamanı
BOUND_TOL = 1e-3  # log10 cinsinden; u0/tE bu kadar yakınsa "sınırda"
N_PARAMS = 5  # t0, u0, tE, fs, fb
MAG_ZP = 22.0  # MulensModel'in akı sıfır noktası; fs/fb aynı birimde
LOG_STEP = 0.3  # log10 u0 / log10 tE için başlangıç simpleks adımı


@dataclass
class PSPLFit:
    t0: float
    u0: float
    tE: float
    fs: float
    fb: float
    chi2: float
    chi2_flat: float
    dof: int
    converged: bool
    at_bound: bool = False  # son u0 ya da tE bir sınırda (BOUND_TOL içinde)

    @property
    def delta_chi2(self) -> float:
        return self.chi2_flat - self.chi2


def _band_mask(lc: MLLightCurve, band: str | None) -> np.ndarray:
    names = np.asarray(lc.band).astype(str)
    if names.size == 0:
        return np.zeros(0, dtype=bool)
    if band is None:  # varsayılan: en çok noktası olan bant
        vals, counts = np.unique(names, return_counts=True)
        band = str(vals[np.argmax(counts)])
    return names == band


def _failed(chi2_flat: float, n: int) -> PSPLFit:
    """Başarısız fit: parametreler NaN, chi2 = chi2_flat (delta_chi2 = 0, sonlu)."""
    nan = float("nan")
    c = chi2_flat if np.isfinite(chi2_flat) else 0.0
    return PSPLFit(nan, nan, nan, nan, nan, c, c, max(n - N_PARAMS, 0), False)


def fit_pspl(lc: MLLightCurve, band: str | None = None) -> PSPLFit:
    """Tek bantta PSPL fiti. Hata fırlatmaz; başarısızlıkta converged=False.

    Yalnızca lc.t / lc.mag / lc.mag_err / lc.band okunur; lc.meta (gerçek değerler) asla.

    Akı modeli fs·A(u) + fb, fs/fb ağırlıklı doğrusal en küçük kareler. Bilinçli sapma:
    MulensModel'in varsayılanı serbest harmanlamadır (fb < 0 olabilir); burada fb ≥ 0
    kısıtı uygulanır. Serbest çözüm fb < 0 verirse fb = 0 alınır ve fs yeniden çözülür.
    Sebep: serbest harmanlamada zayıf, büyük u0'lı olaylarda yalnızca u0·tE belirlenir,
    u0 üst sınıra (3) kayar ve tE düşük çıkar; fb ≥ 0 bu yozlaşmayı fiziksel olarak keser.
    """
    chi2_flat, n = 0.0, 0
    try:
        m = _band_mask(lc, band)
        t, mag, err = lc.t[m], lc.mag[m], lc.mag_err[m]
        n = len(t)
        if n == 0:
            return _failed(0.0, 0)
        flux = 10.0 ** (-0.4 * (mag - MAG_ZP))
        w = 1.0 / (flux * err * (0.4 * np.log(10.0))) ** 2
        fmean = float(w @ flux) / float(w.sum())
        chi2_flat = float(w @ (flux - fmean) ** 2)  # sabit parlaklık (ağırlıklı ortalama)
        if n <= N_PARAMS or not np.isfinite(chi2_flat):
            return _failed(chi2_flat, n)
        return _fit(t, flux, w, fmean, chi2_flat, _t0_candidates(t, mag))
    except Exception:
        return _failed(chi2_flat, n)


def _brightest_bins(t: np.ndarray, mag: np.ndarray, width: float) -> tuple[np.ndarray, np.ndarray]:
    """width günlük kutuların (en az MIN_BIN_PTS nokta) ortalama zamanı ve medyan mag'ı,
    parlaktan sönüğe sıralı. t artan sıralıdır (şema garantisi)."""
    idx = np.floor((t - t[0]) / width).astype(np.int64)
    order = np.lexsort((mag, idx))  # kutular bitişik kalır, kutu içinde mag artan
    ms, ids = mag[order], idx[order]
    starts = np.flatnonzero(np.r_[True, ids[1:] != ids[:-1]])
    counts = np.diff(np.r_[starts, len(ids)])
    tmean = np.add.reduceat(t[order], starts) / counts
    ok = counts >= MIN_BIN_PTS
    starts, counts, tmean = starts[ok], counts[ok], tmean[ok]
    if starts.size == 0:
        return np.empty(0), np.empty(0)
    med = 0.5 * (ms[starts + (counts - 1) // 2] + ms[starts + counts // 2])
    rank = np.argsort(med, kind="stable")
    return tmean[rank], med[rank]


def _t0_candidates(t: np.ndarray, mag: np.ndarray) -> list[float]:
    """Etiket ya da lc.meta kullanmadan t0 başlangıç adayları (birbirinden > T0_SEP_DAYS)."""
    cands: list[float] = []
    for width in BIN_WIDTHS:
        times, _ = _brightest_bins(t, mag, width)
        taken = 0
        for tc in times:
            if taken >= N_CAND_PER_WIDTH:
                break
            if all(abs(tc - c) > T0_SEP_DAYS for c in cands):
                cands.append(float(tc))
                taken += 1
    if not cands:  # seyrek eğri: geçerli kutu yok → en parlak noktalar
        cands.append(float(np.median(t[np.argsort(mag, kind="stable")[:N_BRIGHT]])))
    # Her zaman ek aday: tek en parlak noktanın zamanı (Review Focus 4: seyrek örneklemede
    # kısa olayın zirvesi tek noktadır, kutu medyanı onu siler). Aykırı mı olay mı,
    # u0 × tE ızgarasının χ²'si karar verir.
    t_peak = float(t[np.argmin(mag)])
    if t_peak not in cands:
        cands.append(t_peak)
    return cands


def _magnification(t, t0, u0, tE):
    """Nokta kaynak Paczyński büyütmesi (nokta kaynak için analitik ve kesin)."""
    tau = (t - t0) / tE
    u2 = u0 * u0 + tau * tau
    return (u2 + 2.0) / np.sqrt(u2 * (u2 + 4.0))


def _fit(t, flux, w, fmean, chi2_flat, t0_cands: list[float]) -> PSPLFit:
    # Akı ağırlıklı ortalamaya göre merkezlenir: F' = F − F̄. Model fs·A + fb'in doğrusal
    # ağırlıklı en küçük kareler çözümü fs = Σw·Ac·F' / Σw·Ac², χ² = χ²_düz − fs·Σw·Ac·F'
    # (Ac = A − Ā). fb ≥ 0 iken MulensModel Event.get_chi2 ile aynı χ² (testte karşılaştırılır).
    # Serbest çözüm fb < 0 verirse fb = 0 sabitlenip fs yeniden çözülür:
    #   fs = Σw·A·F / Σw·A² = (S_af + Σw·Ā·F̄) / (S_aa + Σw·Ā²),
    #   χ² = χ²_serbest + fb² · Σw · S_aa / Σw·A²  (iki parametreli karesel formun kesin
    # kısıtlı minimumu; büyük sayıların farkı alınmaz).
    sw = float(w.sum())
    wfc = w * (flux - fmean)

    def solve(x):
        a = _magnification(t, x[0], 10.0 ** x[1], 10.0 ** x[2])
        abar = float(w @ a) / sw
        ac = a - abar
        saa = float((w * ac) @ ac)
        saf = float(wfc @ ac)
        fs = saf / saa if saa > 0.0 else 0.0
        fb = fmean - fs * abar
        c = chi2_flat - fs * saf
        if fb >= 0.0:
            return c, fs, fb
        sa2 = saa + sw * abar * abar  # Σw·A²
        return c + fb * fb * sw * saa / sa2, (saf + sw * abar * fmean) / sa2, 0.0

    def chi2(x):
        c = solve(x)[0]
        return c if np.isfinite(c) else 1e300

    lo = np.array([-np.inf, np.log10(U0_BOUNDS[0]), np.log10(TE_BOUNDS[0])])
    hi = np.array([np.inf, np.log10(U0_BOUNDS[1]), np.log10(TE_BOUNDS[1])])
    bounds = list(zip(lo, hi))

    def run(t0, u0, tE):
        x0 = np.clip([t0, np.log10(u0), np.log10(tE)], lo, hi)
        simplex = [x0]
        for i, step in enumerate((0.2 * 10.0 ** x0[2], LOG_STEP, LOG_STEP)):
            v = x0.copy()
            # Sınırdaki başlangıçta adım içeri yönelir; yoksa kırpılan köşe x0'la çakışır.
            v[i] += step if x0[i] + step <= hi[i] else -step
            simplex.append(v)
        return minimize(chi2, x0, method="Nelder-Mead", bounds=bounds,
                        options=dict(initial_simplex=np.array(simplex)))

    # Kaba geçiş: her t0 adayı için u0 × tE ızgarasında χ²; adayın en iyi noktası saklanır.
    starts = []
    for tc in t0_cands:
        grid = [(chi2(np.array([tc, np.log10(u), np.log10(te)])), tc, u, te)
                for u in U0_GRID for te in TE_GRID]
        starts.append(min(grid))
    starts.sort()
    best = None
    for _, tc, u, te in starts[:N_FULL]:
        r = run(tc, u, te)
        if best is None or r.fun < best.fun:
            best = r
    r = run(best.x[0], 10.0 ** best.x[1], 10.0 ** best.x[2])  # yeniden başlatma (cilalama)
    if r.fun <= best.fun:
        best = r
    x = best.x
    c, fs, fb = solve(x)
    ok = bool(best.success) and np.isfinite(c) and np.isfinite(fs) and np.isfinite(fb)
    edge = np.minimum(np.abs(x[1:] - lo[1:]), np.abs(x[1:] - hi[1:]))
    at_bound = bool(np.any(edge < BOUND_TOL))
    return PSPLFit(float(x[0]), float(10.0 ** x[1]), float(10.0 ** x[2]), float(fs),
                   float(fb), float(c), chi2_flat, len(t) - N_PARAMS, ok, at_bound)
