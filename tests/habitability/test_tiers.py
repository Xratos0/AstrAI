import numpy as np
import pandas as pd
import pytest

from astrai.core.verdict import Check, CheckResult, Effect
from astrai.habitability import physics as P
from astrai.habitability.tiers import FORBIDDEN, PlanetAssessment, Tier, assess

NAN = np.nan


def _row(**kw):
    base = {"pl_name": "Test b", "pl_rade": NAN, "pl_radeerr1": NAN, "pl_radeerr2": NAN,
            "pl_bmasse": NAN, "pl_bmasseerr1": NAN, "pl_bmasseerr2": NAN, "pl_bmassprov": None,
            "pl_orbsmax": NAN, "pl_insol": NAN, "pl_insolerr1": NAN, "pl_insolerr2": NAN,
            "st_teff": NAN, "st_tefferr1": NAN, "st_tefferr2": NAN,
            "st_rad": NAN, "st_lum": NAN, "sy_jmag": NAN, "sy_kmag": NAN}
    base.update(kw)
    return pd.Series(base)


def _earth(**kw):
    return _row(pl_rade=1.0, pl_radeerr1=0.05, pl_radeerr2=-0.05,
                pl_bmasse=1.0, pl_bmasseerr1=0.1, pl_bmasseerr2=-0.1,
                pl_insol=1.0, pl_insolerr1=0.05, pl_insolerr2=-0.05, st_teff=5772.0, **kw)


def _jwst(verified=True):
    return {"planet": "Test b", "program": "JWST", "result": "atmosphere_detected",
            "constraint": "CH4 ~4σ; CO2 için kanıt yok", "refs": ["arXiv:2501.18477"],
            "checked": "2026-12-12", "verified": verified, "note": ""}


def _no_forbidden(a):
    texts = [a.tier.tr, *a.reasons, *a.flags]
    for t in texts:
        for w in FORBIDDEN:
            assert w not in t.lower()


def test_earth_twin_T3():
    a = assess(_earth(), None)
    assert isinstance(a, PlanetAssessment)
    assert a.tier is Tier.T3
    assert a.p_hz_cons >= 0.5 and a.p_rocky >= 0.7
    assert all(isinstance(c, Check) for c in a.checks)
    _no_forbidden(a)


def test_hot_jupiter_T0():
    a = assess(_row(pl_rade=12.0, pl_insol=500.0, st_teff=5772.0), None)
    assert a.tier is Tier.T0
    assert a.p_hz_opt == 0.0


def test_missing_insol_inputs_T1():
    a = assess(_row(pl_rade=1.0, st_teff=5772.0), None)
    assert a.tier is Tier.T1
    assert a.p_hz_cons is None and a.p_hz_opt is None
    assert any("ölçülmedi" in r for r in a.reasons)
    assert any(c.result is CheckResult.UNTESTED for c in a.checks)


def test_missing_teff_T1_no_crash():
    a = assess(_row(pl_rade=1.0, pl_insol=1.0), None)
    assert a.tier is Tier.T1
    assert any("st_teff" in r and "ölçülmedi" in r for r in a.reasons)


def test_optimistic_subneptune_T2():
    a = assess(_row(pl_rade=2.2, pl_radeerr1=0.2, pl_radeerr2=-0.2, pl_insol=0.9, st_teff=3500.0), None)
    assert a.tier is Tier.T2
    assert {"m_dwarf", "possible_subneptune"} <= a.flags


def test_k2_18b_design_case():
    row = _row(pl_rade=2.6, pl_bmasse=8.6, pl_insol=1.0, st_teff=3500.0)
    a = assess(row, _jwst())
    assert a.tier is Tier.T4
    assert a.jwst == _jwst()
    assert any("atmosfer karakterizasyonu önceliği: sonuç mevcut" in r for r in a.reasons)
    assert any("CH4" in r for r in a.reasons)
    _no_forbidden(a)


def test_jwst_entry_overrides():
    assert assess(_earth(), _jwst()).tier is Tier.T4


def test_jwst_unverified_does_not_give_T4():
    a = assess(_earth(), _jwst(verified=False))
    assert a.tier is Tier.T3
    assert "jwst_ref_unverified" in a.flags
    assert any("doğrulanmadı" in r for r in a.reasons)
    _no_forbidden(a)
    # kayıt eksik anahtar taşıyorsa da doğrulanmış sayılmaz
    rec = _jwst()
    del rec["verified"]
    assert assess(_earth(), rec).tier is Tier.T3


def test_msini_only_flag_and_reason():
    row = _row(pl_bmasse=2.0, pl_bmassprov="Msini", pl_insol=1.0, st_teff=5772.0)
    a = assess(row, None)
    assert "msini_only" in a.flags
    assert P.MSINI_REASON in a.reasons
    assert a.tier is Tier.T3  # tüm eşikler karşılanır; bayrak yine de gerekçelenir


def test_insol_from_lum_and_teff_flags():
    a = assess(_row(pl_rade=1.0, pl_orbsmax=1.0, st_lum=0.0, st_teff=5772.0), None)
    assert "insol_from_lum" in a.flags
    b = assess(_row(pl_rade=1.0, pl_orbsmax=1.0, st_rad=1.0, st_teff=5772.0), None)
    assert "insol_from_teff" in b.flags


def test_hz_extrapolated_flag():
    a = assess(_row(pl_rade=1.0, pl_insol=1.0, st_teff=2400.0), None)
    assert "hz_extrapolated" in a.flags


def test_tsm_no_mass_and_observable():
    a = assess(_row(pl_rade=1.0, pl_insol=1.0, st_teff=3000.0), None)
    assert "tsm_no_mass" in a.flags
    assert a.tsm is None
    row = _row(pl_rade=1.0, pl_bmasse=1.0, pl_insol=1.0, pl_orbsmax=0.02, st_teff=3000.0,
               st_rad=0.12, sy_jmag=9.0, sy_kmag=8.5)
    b = assess(row, None)
    assert b.tsm is not None and b.esm is not None
    assert ("jwst_observable" in b.flags) == b.jwst_observable


def test_checks_traceable():
    a = assess(_earth(), None)
    codes = [c.code for c in a.checks]
    assert len(codes) == len(set(codes)) and codes
    for c in a.checks:
        assert c.reason_tr
        assert isinstance(c.result, CheckResult) and isinstance(c.effect, Effect)


def test_deterministic():
    r = _earth()
    a, b = assess(r, None, seed=3), assess(r, None, seed=3)
    assert a.p_hz_cons == b.p_hz_cons and a.p_rocky == b.p_rocky
    assert a.reasons == b.reasons and a.flags == b.flags and a.checks == b.checks


def test_forbidden_assertion_triggers():
    rec = _jwst()
    rec["constraint"] = "Yaşanabilir olduğu söylenemez"
    with pytest.raises(AssertionError):
        assess(_earth(), rec)
