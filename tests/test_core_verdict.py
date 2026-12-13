import vetting
from astrai.core.verdict import Check, CheckResult, Effect, Status, resolve_status


def _c(result, effect, code="x"):
    return Check(code, result, effect)


def test_status_labels_match_legacy():
    assert [s.tr for s in Status] == list(vetting.STATUSES)
    assert {s.tr: s.code for s in Status} == vetting.STATUS_CODES


def test_status_from_tr():
    assert Status.from_tr("ADAY") is Status.CANDIDATE
    try:
        Status.from_tr("yok")
    except ValueError:
        pass
    else:
        raise AssertionError("ValueError bekleniyordu")


def test_resolve_priority():
    F, U, P = CheckResult.FAIL, CheckResult.UNTESTED, CheckResult.PASS
    assert resolve_status([_c(F, Effect.FP), _c(F, Effect.SUSPECT)], False) is Status.FALSE_POSITIVE
    assert resolve_status([_c(F, Effect.SUSPECT), _c(F, Effect.CAP)], False) is Status.FP_SUSPECT
    assert resolve_status([_c(U, Effect.SUSPECT)], False) is Status.CANDIDATE
    assert resolve_status([_c(F, Effect.CAP)], False) is Status.CANDIDATE
    assert resolve_status([_c(P, Effect.FP), _c(F, Effect.INFO)], False) is Status.STRONG_CANDIDATE
    assert resolve_status([], False) is Status.STRONG_CANDIDATE
    assert resolve_status([_c(F, Effect.FP)], True) is Status.KNOWN_PLANET


def test_check_to_dict_shape():
    d = Check("snr", CheckResult.PASS, Effect.CAP, 12.0, 10.0, "sigma", reason_tr="x").to_dict()
    assert set(d) == {"code", "result", "effect", "value", "threshold", "unit"}
    assert d["result"] == "pass" and d["effect"] == "cap"
    assert type(d["result"]) is str
