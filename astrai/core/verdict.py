"""Karar mantığının yapısal tipleri: Check kayıtları ve Status."""
from dataclasses import dataclass
from enum import Enum


class CheckResult(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    UNTESTED = "untested"
    NOT_APPLICABLE = "not_applicable"


class Effect(str, Enum):
    FP = "fp"
    SUSPECT = "suspect"
    CAP = "cap"
    INFO = "info"


class Status(Enum):
    NO_SIGNAL = ("no_signal", "SİNYAL YOK")
    FALSE_POSITIVE = ("false_positive", "SAHTE POZİTİF")
    FP_SUSPECT = ("fp_suspect", "SAHTE POZİTİF ŞÜPHESİ")
    CANDIDATE = ("candidate", "ADAY")
    STRONG_CANDIDATE = ("strong_candidate", "KUVVETLİ ADAY")
    KNOWN_PLANET = ("known_planet", "BİLİNEN GEZEGEN")

    @property
    def code(self) -> str:
        return self.value[0]

    @property
    def tr(self) -> str:
        return self.value[1]

    @classmethod
    def from_tr(cls, s: str) -> "Status":
        for status in cls:
            if status.tr == s:
                return status
        raise ValueError(f"bilinmeyen statü metni: {s!r}")


@dataclass(frozen=True)
class Check:
    code: str
    result: CheckResult
    effect: Effect
    value: float | None = None
    threshold: object = None
    unit: str | None = None
    reason_tr: str | None = None

    def to_dict(self) -> dict:
        return {"code": self.code, "result": self.result.value,
                "effect": self.effect.value, "value": self.value,
                "threshold": self.threshold, "unit": self.unit}


def resolve_status(checks: list[Check], known: bool) -> Status:
    """Check listesinden statü. NO_SIGNAL burada üretilmez (check'ler yokken belirlenir)."""
    if known:
        return Status.KNOWN_PLANET
    effects = set()
    for c in checks:
        if c.result is CheckResult.FAIL:
            effects.add(c.effect)
        elif c.result is CheckResult.UNTESTED:
            effects.add(Effect.CAP)
    if Effect.FP in effects:
        return Status.FALSE_POSITIVE
    if Effect.SUSPECT in effects:
        return Status.FP_SUSPECT
    if Effect.CAP in effects:
        return Status.CANDIDATE
    return Status.STRONG_CANDIDATE
