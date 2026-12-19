"""Kural tabanlı mikromercek statüsü (`core.Check` tabanlı).

Öncelik `decide_microlens` içinde uygulanır: olay yok > değişen yıldız > artefakt şüphesi >
anomali adayı > kısa olay > tek mercek. Metinler nesneldir: ölçüm + eşik + kural.
"""
import math
from enum import Enum

from astrai.core.verdict import Check, CheckResult, Effect
from astrai.microlens.fit import PSPLFit
from astrai.microlens.schema import MLClass

# Başlangıç eşikleri: yalnızca dev'de ayarlanır.
EVENT_DCHI2 = 50.0
VARIABLE_PROB = 0.5
# ANOMALY_PROB / ANOMALY_MIN_RUN dev'de ayarlandı (gerekçe ve ölçümler:
# benchmark/microlens_dev_log.md, "Tur 1" ve "Tur 3"). run = 1 (tek aykırı nokta / kozmik ışın) anomali olmaz.
ANOMALY_PROB = 0.68
ANOMALY_MIN_RUN = 2
# Tur 2: kural 4'ün ikinci kapı dalı — 1 saatlik kutularda ardışık |z| > 3 dizisi (özniteliğin
# tanımı features._v2_features). Başlangıç değeri; yalnız yeni ağır geçişten sonra dev'de
# ayarlanır. Öznitelik yoksa (sürüm 1 satırları) ya da sonlu değilse dal kapalıdır.
ANOMALY_MIN_BINNED_RUN = 3
SHORT_TE_DAYS = 2.0
MIN_PEAK_COVERAGE = 0.3
MIN_EVENT_POINTS = 5


class MLStatus(Enum):
    NO_EVENT = ("no_event", "OLAY YOK")
    VARIABLE = ("variable", "DEĞİŞEN YILDIZ")
    ARTIFACT_SUSPECT = ("artifact_suspect", "ARTEFAKT ŞÜPHESİ")
    SINGLE_LENS = ("single_lens", "TEK MERCEK")
    SHORT_EVENT = ("short_event", "KISA OLAY ADAYI")
    ANOMALY = ("anomaly", "ANOMALİ ADAYI")

    @property
    def code(self) -> str:
        return self.value[0]

    @property
    def tr(self) -> str:
        return self.value[1]


def _finite(x) -> bool:
    return x is not None and math.isfinite(float(x))


def _event_state(fit: PSPLFit) -> tuple[bool, str]:
    """(olay var mı, gerekçe)."""
    if not fit.converged:
        return False, "Fit yakınsamadı: olay yok kabul edildi."
    d = fit.delta_chi2
    if not _finite(d) or d < EVENT_DCHI2:
        return False, f"Δχ² {d:.1f} < {EVENT_DCHI2:g}: düz eğriden ayırt edilebilir olay yok."
    if not _finite(fit.fs) or fit.fs <= 0:
        return False, (f"Fitin kaynak akısı {fit.fs:.3g} ≤ 0 (sönümlenme): "
                       "pozitif büyütülmüş akı yok, olay değil.")
    return True, f"Δχ² {d:.1f} ≥ {EVENT_DCHI2:g}: olay var."


def _probs(probs: dict[MLClass, float]) -> dict[MLClass, float]:
    return {c: float(probs.get(c, 0.0)) for c in MLClass}


def microlens_checks(fit: PSPLFit, feats: dict, probs: dict[MLClass, float]) -> list[Check]:
    p = _probs(probs)
    P, F = CheckResult.PASS, CheckResult.FAIL
    ok, ev_reason = _event_state(fit)
    d = fit.delta_chi2

    p_var = p[MLClass.VARIABLE_OR_ARTIFACT]
    var_fail = p_var >= VARIABLE_PROB

    cov = feats.get("peak_coverage", math.nan)
    cov_fail = not (_finite(cov) and cov >= MIN_PEAK_COVERAGE)

    edge = bool(feats.get("near_edge", False))

    n_ev = feats.get("n_event_points", math.nan)
    pts_fail = not (_finite(n_ev) and n_ev >= MIN_EVENT_POINTS)

    p_anom = p[MLClass.PLANETARY_ANOMALY] + p[MLClass.BINARY_STAR]
    run = feats.get("max_resid_run", 0)
    run_ok = _finite(run) and run >= ANOMALY_MIN_RUN
    binned = feats.get("binned_run_1h")
    has_binned = _finite(binned)
    binned_ok = has_binned and binned >= ANOMALY_MIN_BINNED_RUN
    # Gerekçe metinleri için: None / sonlu olmayan değer biçimlendirmede hata vermesin.
    run_txt = f"{float(run):g}" if _finite(run) else "hesaplanamadı"
    binned_txt = f"{float(binned):g}" if has_binned else "hesaplanamadı"
    anom_fail = p_anom >= ANOMALY_PROB and (run_ok or binned_ok)
    if anom_fail and run_ok:
        anom_reason = (f"Anomali olasılığı {p_anom:.2f} ≥ {ANOMALY_PROB:g} ve ardışık artık "
                       f"{run_txt} ≥ {ANOMALY_MIN_RUN}: anomali adayı.")
    elif anom_fail:
        anom_reason = (f"Anomali olasılığı {p_anom:.2f} ≥ {ANOMALY_PROB:g} ve 1 saatlik kutularda "
                       f"ardışık sapma dizisi {binned_txt} ≥ {ANOMALY_MIN_BINNED_RUN} (ardışık artık "
                       f"{run_txt}): anomali adayı.")
    elif p_anom >= ANOMALY_PROB and has_binned:
        anom_reason = (f"Anomali olasılığı {p_anom:.2f} ≥ {ANOMALY_PROB:g} ama ardışık artık "
                       f"{run_txt} < {ANOMALY_MIN_RUN} ve 1 saatlik kutularda ardışık sapma dizisi "
                       f"{binned_txt} < {ANOMALY_MIN_BINNED_RUN}: anomali koşulu sağlanmadı.")
    elif p_anom >= ANOMALY_PROB:
        anom_reason = (f"Anomali olasılığı {p_anom:.2f} ≥ {ANOMALY_PROB:g} ama ardışık artık "
                       f"{run_txt} < {ANOMALY_MIN_RUN}: anomali koşulu sağlanmadı.")
    else:
        anom_reason = f"Anomali olasılığı {p_anom:.2f} < {ANOMALY_PROB:g}: anomali koşulu sağlanmadı."

    short_fail = _finite(fit.tE) and fit.tE < SHORT_TE_DAYS

    return [
        Check("event", P if ok else F, Effect.FP, value=d, threshold=EVENT_DCHI2, unit="Δχ²",
              reason_tr=ev_reason),
        Check("variable", F if var_fail else P, Effect.FP, value=p_var, threshold=VARIABLE_PROB,
              unit="olasılık",
              reason_tr=(f"Değişen yıldız/artefakt olasılığı {p_var:.2f} "
                         f"{'≥' if var_fail else '<'} {VARIABLE_PROB:g}.")),
        Check("coverage", F if cov_fail else P, Effect.SUSPECT,
              value=float(cov) if _finite(cov) else None, threshold=MIN_PEAK_COVERAGE, unit="oran",
              reason_tr=(f"Zirve kapsaması {cov:.2f} < {MIN_PEAK_COVERAGE:g}: zirve gözlenmemiş, "
                         "anomali değerlendirilmedi." if cov_fail and _finite(cov) else
                         "Zirve kapsaması hesaplanamadı: anomali değerlendirilmedi." if cov_fail else
                         f"Zirve kapsaması {cov:.2f} ≥ {MIN_PEAK_COVERAGE:g}.")),
        Check("edge", F if edge else P, Effect.SUSPECT, value=float(edge), threshold=0, unit="bayrak",
              reason_tr=("Olay sezon kenarında: zirve zamanı veri aralığının ucunda ya da dışında."
                         if edge else "Olay sezon kenarında değil.")),
        Check("event_points", F if pts_fail else P, Effect.SUSPECT,
              value=float(n_ev) if _finite(n_ev) else None, threshold=MIN_EVENT_POINTS, unit="nokta",
              reason_tr=(f"Olay içi nokta sayısı {n_ev:g} < {MIN_EVENT_POINTS}: olay tek ya da birkaç "
                         "noktaya dayanıyor." if pts_fail and _finite(n_ev) else
                         "Olay içi nokta sayısı hesaplanamadı." if pts_fail else
                         f"Olay içi nokta sayısı {n_ev:g} ≥ {MIN_EVENT_POINTS}.")),
        Check("anomaly", F if anom_fail else P, Effect.INFO, value=p_anom, threshold=ANOMALY_PROB,
              unit="olasılık", reason_tr=anom_reason),
        Check("short", F if short_fail else P, Effect.INFO,
              value=float(fit.tE) if _finite(fit.tE) else None, threshold=SHORT_TE_DAYS, unit="gün",
              reason_tr=(f"tE {fit.tE:.2f} gün < {SHORT_TE_DAYS:g} gün: kısa olay." if short_fail
                         else f"tE {fit.tE:.2f} gün ≥ {SHORT_TE_DAYS:g} gün.")),
    ]


def decide_microlens(fit: PSPLFit, feats: dict, probs: dict[MLClass, float]) -> dict:
    checks = microlens_checks(fit, feats, probs)
    by = {c.code: c for c in checks}
    failed = lambda code: by[code].result is CheckResult.FAIL  # noqa: E731

    if failed("event"):
        status, reasons = MLStatus.NO_EVENT, [by["event"].reason_tr]
    elif failed("variable"):
        status = MLStatus.VARIABLE
        reasons = [by["variable"].reason_tr + " Kural: değişen yıldız."]
    elif failed("coverage") or failed("edge") or failed("event_points"):
        status = MLStatus.ARTIFACT_SUSPECT
        reasons = [by[c].reason_tr for c in ("coverage", "edge", "event_points") if failed(c)]
        reasons.append("Kural: kapsama, sezon kenarı ya da olay içi nokta yetersiz; anomali denmez.")
    elif failed("anomaly"):
        status, reasons = MLStatus.ANOMALY, [by["anomaly"].reason_tr]
    elif failed("short"):
        status, reasons = MLStatus.SHORT_EVENT, [by["short"].reason_tr]
    else:
        status = MLStatus.SINGLE_LENS
        reasons = [by["anomaly"].reason_tr, by["short"].reason_tr,
                   "Kural: koşulların hiçbiri sağlanmadı, tek mercek modeli ile uyumlu."]

    p = _probs(probs)
    return {"status": status, "status_tr": status.tr, "status_code": status.code,
            "reasons": reasons, "checks": [c.to_dict() for c in checks],
            "probs": {c.value: p[c] for c in MLClass}}
