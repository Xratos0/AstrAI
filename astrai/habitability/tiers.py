"""T0–T4 öncelik seviyeleri. Seviye, atmosfer karakterizasyonu önceliğidir; bir hüküm değildir."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

import numpy as np
import pandas as pd

from astrai.core.verdict import Check, CheckResult, Effect
from astrai.habitability import observability as O
from astrai.habitability import physics as P
from astrai.habitability.sampling import N_SAMPLES, _clean, sample_planet

# Eşikler: plan D, Task D6 kural tablosu.
ELIMINATE_BELOW = 0.05   # kural 3: P(rade ≤ 2.5) ya da P(HZ_opt) bunun altındaysa T0
HZ_CONS_MIN = 0.5        # kural 4
ROCKY_MIN = 0.7          # kural 4
HZ_OPT_MIN = 0.5         # kural 5
NEPTUNE_MAX_MIN = 0.5    # kural 5: P(rade ≤ 2.5) (rade yoksa p_rocky)
RADIUS_MAX = 2.5         # R⊕, alt-Neptün üst sınırı (constants.RADIUS_SUBNEPTUNE_MAX)
SUBNEPTUNE_FLAG_MIN = 0.3
M_DWARF_TEFF = 3900.0    # K

FORBIDDEN = ("yaşanabilir", "habitable", "yaşam", "life", "onaylı", "confirmed")

_INSOL_FLAGS = {"lum_a2": "insol_from_lum", "rstar_teff_a2": "insol_from_teff"}


class Tier(Enum):
    T0 = ("T0", "Elenmiş (yüksek güven)")
    T1 = ("T1", "Yetersiz veri / belirsiz")
    T2 = ("T2", "İyimser HZ adayı, bileşim belirsiz")
    T3 = ("T3", "Kayalık HZ adayı")
    T4 = ("T4", "JWST atmosfer kısıtı mevcut")

    @property
    def code(self) -> str:
        return self.value[0]

    @property
    def tr(self) -> str:
        return self.value[1]


@dataclass
class PlanetAssessment:
    pl_name: str
    tier: Tier
    p_hz_cons: float | None
    p_hz_opt: float | None
    p_rocky: float | None
    p_subneptune: float | None
    tsm: float | None
    esm: float | None
    jwst_observable: bool
    jwst: dict | None
    flags: set[str] = field(default_factory=set)
    reasons: list[str] = field(default_factory=list)
    checks: list[Check] = field(default_factory=list)


def _med(x) -> float | None:
    return None if x is None else float(np.median(x))


def _fmt(p: float | None) -> str:
    return "ölçülmedi" if p is None else f"{p:.2f}"


def _is_msini(prov) -> bool:
    return isinstance(prov, str) and prov.strip().lower().startswith("msini")


def _threshold_check(code, value, threshold, ok, fail_effect, reason_ok, reason_fail) -> Check:
    if value is None:
        return Check(code, CheckResult.UNTESTED, Effect.CAP, None, threshold, None,
                     f"ölçülmedi: {code} hesaplanamadı")
    return Check(code, CheckResult.PASS if ok else CheckResult.FAIL,
                 Effect.INFO if ok else fail_effect, float(value), threshold, None,
                 reason_ok if ok else reason_fail)


def _missing_inputs(s: dict, S) -> list[str]:
    missing = []
    if S is None:
        missing.append("akı (pl_insol, ya da pl_orbsmax ile st_lum / st_rad)")
    if s["teff"] is None:
        missing.append("yıldız sıcaklığı (st_teff)")
    if s["rade"] is None and s["mass"] is None:
        missing.append("yarıçap (pl_rade) ve kütle (pl_bmasse)")
    return missing


def assess(row: pd.Series, jwst: dict | None, n: int = N_SAMPLES, seed: int = 0) -> PlanetAssessment:
    s = sample_planet(row, n=n, seed=seed)
    flags: set[str] = set(s["flags"])
    reasons: list[str] = []
    checks: list[Check] = []

    # --- fizik büyüklükleri (eksik girdi -> None, dolgu yok) ---
    S, method = P.insolation(s["insol"], s["a"], s["lum"], s["rstar"], s["teff"])
    if method in _INSOL_FLAGS:
        flags.add(_INSOL_FLAGS[method])
    p_cons = p_opt = None
    if S is not None and s["teff"] is not None:
        p_cons = P.p_in_hz(S, s["teff"], "conservative")
        p_opt = P.p_in_hz(S, s["teff"], "optimistic")
        if P.hz_extrapolated(s["teff"]):
            flags.add("hz_extrapolated")
    mass_is_msini = _is_msini(row.get("pl_bmassprov"))
    p_rocky, rocky_flags = P.p_rocky(s["rade"], s["mass"], mass_is_msini)
    flags |= rocky_flags
    p_sub = P.p_subneptune_zone(s["rade"])
    p_rade25 = None if s["rade"] is None else float(np.mean(s["rade"] <= RADIUS_MAX))
    if p_sub is not None and p_sub >= SUBNEPTUNE_FLAG_MIN:
        flags.add("possible_subneptune")
    teff_med = _med(s["teff"])
    if teff_med is not None and teff_med < M_DWARF_TEFF:
        flags.add("m_dwarf")

    # --- gözlenebilirlik ---
    rade_m, mass_m = _med(s["rade"]), _med(s["mass"])
    teq_m = None
    if s["teff"] is not None and s["rstar"] is not None and s["a"] is not None:
        teq_m = float(np.median(P.teq(s["teff"], s["rstar"], s["a"])))
    jmag, kmag = _clean(row.get("sy_jmag")), _clean(row.get("sy_kmag"))
    tsm_v = O.tsm(rade_m, mass_m, teq_m, _med(s["rstar"]), jmag)
    esm_v = O.esm(rade_m, _med(s["rstar"]), teq_m, teff_med, kmag)
    observable = O.jwst_observable(rade_m, tsm_v, esm_v)
    if observable:
        flags.add("jwst_observable")
    if rade_m is not None and mass_m is None:
        flags.add(O.TSM_NO_MASS_FLAG)

    # --- kararlar (Check) ---
    if jwst is None:
        checks.append(Check("jwst_record", CheckResult.NOT_APPLICABLE, Effect.INFO, None, None, None,
                            "JWST sonuç kaydı yok"))
        has_jwst = False
    elif jwst.get("verified") is True:
        checks.append(Check("jwst_record", CheckResult.PASS, Effect.INFO, None, "verified: true", None,
                            "JWST kaydı var ve kaynağı doğrulandı"))
        has_jwst = True
    else:
        flags.add("jwst_ref_unverified")
        checks.append(Check("jwst_record", CheckResult.UNTESTED, Effect.CAP, None, "verified: true", None,
                            "JWST kaydının kaynağı doğrulanmadı; seviye diğer kurallarla belirlendi"))
        has_jwst = False

    checks.append(_threshold_check(
        "p_hz_opt_known", p_opt, "ölçülmüş olmalı", p_opt is not None, Effect.CAP,
        "P(HZ, iyimser) hesaplandı", "ölçülmedi"))
    comp_known = p_rocky is not None or p_sub is not None
    checks.append(Check("composition_known",
                        CheckResult.PASS if comp_known else CheckResult.UNTESTED,
                        Effect.INFO if comp_known else Effect.CAP, None, "p_rocky ya da p_subneptune",
                        None, "bileşim göstergesi (yarıçap/kütle) var" if comp_known
                        else "ölçülmedi: yarıçap ve kütle yok"))
    if p_rade25 is not None:
        checks.append(_threshold_check(
            "p_rade_le_2p5_min", p_rade25, ELIMINATE_BELOW, p_rade25 >= ELIMINATE_BELOW, Effect.FP,
            f"P(R ≤ {RADIUS_MAX} R⊕) elenme eşiğinin üstünde",
            f"P(R ≤ {RADIUS_MAX} R⊕) elenme eşiğinin altında"))
    checks.append(_threshold_check(
        "p_hz_opt_min", p_opt, ELIMINATE_BELOW, p_opt is not None and p_opt >= ELIMINATE_BELOW, Effect.FP,
        "P(HZ, iyimser) elenme eşiğinin üstünde", "P(HZ, iyimser) elenme eşiğinin altında"))
    checks.append(_threshold_check(
        "p_hz_cons", p_cons, HZ_CONS_MIN, p_cons is not None and p_cons >= HZ_CONS_MIN, Effect.CAP,
        "P(HZ, muhafazakâr) T3 eşiğini karşılıyor", "P(HZ, muhafazakâr) T3 eşiğinin altında"))
    checks.append(_threshold_check(
        "p_rocky_min", p_rocky, ROCKY_MIN, p_rocky is not None and p_rocky >= ROCKY_MIN, Effect.CAP,
        "P(kayalık) T3 eşiğini karşılıyor", "P(kayalık) T3 eşiğinin altında"))
    checks.append(_threshold_check(
        "p_hz_opt_t2", p_opt, HZ_OPT_MIN, p_opt is not None and p_opt >= HZ_OPT_MIN, Effect.CAP,
        "P(HZ, iyimser) T2 eşiğini karşılıyor", "P(HZ, iyimser) T2 eşiğinin altında"))
    if p_rade25 is not None:
        t2_code, t2_val = "p_rade_le_2p5_t2", p_rade25
    else:
        t2_code, t2_val = "p_rocky_t2", p_rocky
    checks.append(_threshold_check(
        t2_code, t2_val, NEPTUNE_MAX_MIN, t2_val is not None and t2_val >= NEPTUNE_MAX_MIN, Effect.CAP,
        "bileşim göstergesi T2 eşiğini karşılıyor", "bileşim göstergesi T2 eşiğinin altında"))

    # --- kural sırası: ilk eşleşen kazanır ---
    if has_jwst:
        tier = Tier.T4
        reasons.append(f"{jwst.get('constraint', '')}".strip())
        reasons.append("atmosfer karakterizasyonu önceliği: sonuç mevcut")
    elif p_opt is None or (p_rocky is None and p_sub is None):
        tier = Tier.T1
        missing = _missing_inputs(s, S)
        if p_opt is not None:
            missing = ["yarıçap (pl_rade) ve kütle (pl_bmasse)"]
        reasons.append("ölçülmedi: " + "; ".join(missing))
    elif (p_rade25 is not None and p_rade25 < ELIMINATE_BELOW) or p_opt < ELIMINATE_BELOW:
        tier = Tier.T0
        if p_rade25 is not None and p_rade25 < ELIMINATE_BELOW:
            reasons.append(f"P(R ≤ {RADIUS_MAX} R⊕) = {p_rade25:.2f} < {ELIMINATE_BELOW}: "
                           "gezegen büyük, kayalık ya da alt-Neptün aralığı dışında")
        if p_opt < ELIMINATE_BELOW:
            reasons.append(f"P(HZ, iyimser) = {p_opt:.2f} < {ELIMINATE_BELOW}: akı bölge dışında")
    elif p_cons >= HZ_CONS_MIN and p_rocky >= ROCKY_MIN:
        tier = Tier.T3
        reasons.append(f"P(HZ, muhafazakâr) = {p_cons:.2f} ≥ {HZ_CONS_MIN} ve "
                       f"P(kayalık) = {p_rocky:.2f} ≥ {ROCKY_MIN}")
    elif p_opt >= HZ_OPT_MIN and t2_val is not None and t2_val >= NEPTUNE_MAX_MIN:
        tier = Tier.T2
        what = f"P(R ≤ {RADIUS_MAX} R⊕)" if p_rade25 is not None else "P(kayalık)"
        reasons.append(f"P(HZ, iyimser) = {p_opt:.2f} ≥ {HZ_OPT_MIN} ve {what} = {t2_val:.2f} "
                       f"≥ {NEPTUNE_MAX_MIN}; bileşim belirsiz")
    else:
        tier = Tier.T1
        reasons.append(f"belirsiz: P(HZ, muhafazakâr) = {_fmt(p_cons)}, P(HZ, iyimser) = {_fmt(p_opt)}, "
                       f"P(kayalık) = {_fmt(p_rocky)}; hiçbir üst seviye eşiği karşılanmadı")

    if "jwst_ref_unverified" in flags:
        reasons.append("JWST kaydının kaynağı doğrulanmadı; seviye diğer kurallarla belirlendi")
    if "msini_only" in flags:
        reasons.append(P.MSINI_REASON)
    if "hz_extrapolated" in flags:
        reasons.append("yıldız sıcaklığı Kopparapu aralığı (2600–7200 K) dışında: HZ aralık dışına ekstrapolasyonla hesaplandı")

    for text in [tier.tr, *reasons, *flags]:
        low = text.lower()
        for w in FORBIDDEN:
            assert w not in low, f"yasaklı ifade: {w!r} ({text!r})"

    return PlanetAssessment(
        pl_name=str(row.get("pl_name", "")), tier=tier, p_hz_cons=p_cons, p_hz_opt=p_opt,
        p_rocky=p_rocky, p_subneptune=p_sub, tsm=tsm_v, esm=esm_v, jwst_observable=observable,
        jwst=jwst, flags=flags, reasons=reasons, checks=checks)
