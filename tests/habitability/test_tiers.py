import numpy as np
import pandas as pd
import pytest

from astrai.core.verdict import Check, CheckResult, Effect
from astrai.habitability import physics as P
from astrai.habitability.tiers import FORBIDDEN, PlanetAssessment, Tier, assess

NAN = np.nan
# arşivden alınmış gerçek reflink biçimleri (pscomppars, 2026-12-19)
CALC_REF = ("<a refstr=CALCULATED_VALUE href=/docs/pscp_calc.html target=_blank>"
            "Calculated Value</a>")
MEASURED_REF = ("<a refstr=GILLON_ET_AL__2017 href=https://ui.adsabs.harvard.edu/abs/"
                "2017Natur.542..456G/abstract target=ref>Gillon et al. 2017</a>")


def _row(**kw):
    base = {"pl_name": "Test b", "pl_rade": NAN, "pl_radeerr1": NAN, "pl_radeerr2": NAN,
            "pl_bmasse": NAN, "pl_bmasseerr1": NAN, "pl_bmasseerr2": NAN, "pl_bmassprov": None,
            "pl_orbsmax": NAN, "pl_insol": NAN, "pl_insolerr1": NAN, "pl_insolerr2": NAN,
            "st_teff": NAN, "st_tefferr1": NAN, "st_tefferr2": NAN,
            "st_rad": NAN, "st_lum": NAN, "sy_jmag": NAN, "sy_kmag": NAN,
            "tran_flag": 1.0, "pl_radelim": 0.0, "pl_bmasselim": 0.0,
            "pl_rade_reflink": MEASURED_REF}
    base.update(kw)
    return pd.Series(base)


def _earth(**kw):
    base = dict(pl_rade=1.0, pl_radeerr1=0.05, pl_radeerr2=-0.05,
                pl_bmasse=1.0, pl_bmasseerr1=0.1, pl_bmasseerr2=-0.1, pl_bmassprov="Mass",
                pl_insol=1.0, pl_insolerr1=0.05, pl_insolerr2=-0.05, st_teff=5772.0)
    base.update(kw)
    return _row(**base)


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


def _proxima_like(**kw):
    # pscomppars'taki geçiş yapmayan RV gezegeni biçimi: yarıçap arşivce hesaplanmış
    # (hatasız, CALCULATED_VALUE), kütle Msini, tran_flag = 0
    base = dict(pl_rade=1.07, pl_rade_reflink=CALC_REF, tran_flag=0.0,
                pl_bmasse=1.07, pl_bmasseerr1=0.06, pl_bmasseerr2=-0.06, pl_bmassprov="Msini",
                pl_orbsmax=0.04856, pl_insol=0.65, pl_insolerr1=0.03, pl_insolerr2=-0.03,
                st_teff=2900.0, st_tefferr1=100.0, st_tefferr2=-100.0, st_rad=0.141,
                sy_jmag=5.36, sy_kmag=4.38)
    base.update(kw)
    return _row(**base)


def test_non_transiting_has_no_tsm_esm():
    a = assess(_proxima_like(), None)
    assert a.tsm is None and a.esm is None
    assert a.jwst_observable is False
    assert "non_transiting" in a.flags and "jwst_observable" not in a.flags
    assert "tsm_no_mass" not in a.flags
    assert any("geçiş yapmıyor" in r for r in a.reasons)
    _no_forbidden(a)


def test_non_transiting_measured_radius_kept_but_no_tsm():
    # doğrudan görüntülenmiş gezegen: yarıçap ölçüm, ama geçiş yok
    a = assess(_row(pl_rade=1.2, pl_radeerr1=0.1, pl_radeerr2=-0.1, pl_bmasse=1.5,
                    pl_insol=1.0, st_teff=3000.0, pl_orbsmax=0.03, st_rad=0.2,
                    sy_jmag=8.0, sy_kmag=7.5, tran_flag=0.0), None)
    assert a.p_subneptune is not None  # yarıçap kullanıldı
    assert a.tsm is None and a.esm is None and not a.jwst_observable
    assert "non_transiting" in a.flags and "rade_calculated" not in a.flags


def test_calculated_radius_dropped():
    a = assess(_proxima_like(), None)
    assert "rade_calculated" in a.flags
    assert a.p_subneptune is None  # yarıçap kullanılmadı
    assert "no_uncertainty:pl_rade" not in a.flags
    assert any("hesaplanmış" in r and "yarıçap" in r for r in a.reasons)


def test_radius_limit_dropped():
    a = assess(_earth(pl_radelim=-1.0), None)
    assert "rade_limit" in a.flags and a.p_subneptune is None


def test_real_msini_row_triggers_msini_only():
    a = assess(_proxima_like(), None)
    assert "msini_only" in a.flags
    assert P.MSINI_REASON in a.reasons
    assert a.tier is Tier.T3
    # P(kayalık) kütle eşiğinden: P(M ≤ 3 M⊕)
    assert a.p_rocky == 1.0


def test_msini_with_measured_radius_states_lower_estimate():
    row = _earth(pl_bmassprov="Msini", pl_orbsmax=0.02, st_rad=0.12, st_teff=3000.0,
                 sy_jmag=9.0, sy_kmag=8.5)
    a = assess(row, None)
    assert "msini_only" not in a.flags and P.MSINI_REASON not in a.reasons
    assert "mass_msini" in a.flags
    assert P.MSINI_RADIUS_REASON in a.reasons
    assert any("TSM" in r and "üst tahmin" in r for r in a.reasons)


def test_non_transiting_mass_only_is_minimum_mass_even_if_labelled_mass():
    # GJ 1061 d biçimi: tran_flag = 0, kütle "Mass" etiketli, yarıçap hesaplanmış (düşer)
    a = assess(_proxima_like(pl_bmassprov="Mass"), None)
    assert "msini_only" in a.flags
    assert P.MSINI_REASON in a.reasons
    # geçiş yapan gezegende "Mass" etiketi gerçek kütle sayılır
    b = assess(_row(pl_bmasse=2.0, pl_bmassprov="Mass", pl_insol=1.0, st_teff=5772.0), None)
    assert "msini_only" not in b.flags


def test_msin_i_over_sin_i_is_not_msini():
    row = _row(pl_bmasse=2.0, pl_bmassprov="Msin(i)/sin(i)", pl_insol=1.0, st_teff=5772.0)
    a = assess(row, None)
    assert "msini_only" not in a.flags and P.MSINI_REASON not in a.reasons


def test_upper_limit_mass_not_used():
    row = _earth(pl_bmasse=35.0, pl_bmasseerr1=NAN, pl_bmasseerr2=NAN, pl_bmasselim=1.0,
                 pl_orbsmax=0.02, st_rad=0.12, st_teff=3000.0, sy_jmag=9.0)
    a = assess(row, None)
    assert "mass_upper_limit" in a.flags
    assert a.tsm is None and "tsm_no_mass" in a.flags
    assert "no_uncertainty:pl_bmasse" not in a.flags
    lo = assess(_earth(pl_bmasselim=-1.0), None)
    assert "mass_lower_limit" in lo.flags and "mass_upper_limit" not in lo.flags
    assert any("üst sınır" in r and "kütle" in r for r in a.reasons)


def test_upper_limit_mass_p_rocky_uses_radius_only():
    # rade 1.7 ± 0.02: Zeng sınırı (35 M⊕ -> ~2.80 R⊕) ile ~1, yarıçap-yalnız (≤ 1.6) ile ~0
    kw = dict(pl_rade=1.7, pl_radeerr1=0.02, pl_radeerr2=-0.02, pl_insol=1.0, st_teff=5772.0)
    used = assess(_row(pl_bmasse=35.0, pl_bmassprov="Mass", **kw), None)
    lim = assess(_row(pl_bmasse=35.0, pl_bmassprov="Mass", pl_bmasselim=1.0, **kw), None)
    assert used.p_rocky > 0.99 and lim.p_rocky < 0.01


def test_mass_from_mr_not_used():
    kw = dict(pl_rade=1.7, pl_radeerr1=0.02, pl_radeerr2=-0.02, pl_insol=1.0, st_teff=3000.0,
              pl_orbsmax=0.02, st_rad=0.12, sy_jmag=9.0)
    a = assess(_row(pl_bmasse=3.3, pl_bmassprov="M-R relationship", **kw), None)
    assert "mass_from_mr" in a.flags and "tsm_no_mass" in a.flags
    assert a.tsm is None and a.p_rocky < 0.01
    assert "no_uncertainty:pl_bmasse" not in a.flags
    assert any("kütle-yarıçap ilişkisi" in r for r in a.reasons)


def test_rule3_first_arm_alone_large_planet_in_hz_T0():
    a = assess(_row(pl_rade=6.0, pl_radeerr1=0.1, pl_radeerr2=-0.1,
                    pl_insol=1.0, pl_insolerr1=0.05, pl_insolerr2=-0.05, st_teff=5772.0), None)
    assert a.p_hz_opt == 1.0
    assert a.tier is Tier.T0
    assert any("gezegen büyük" in r for r in a.reasons)
    assert not any("akı bölge dışında" in r for r in a.reasons)


def test_rule5_radius_missing_fallback_T2_via_p_rocky():
    # yarıçap yok, kütle ölçülmüş; akı iyimser HZ içinde, muhafazakâr dışında
    a = assess(_row(pl_bmasse=1.0, pl_bmasseerr1=0.1, pl_bmasseerr2=-0.1, pl_bmassprov="Mass",
                    pl_insol=1.5, pl_insolerr1=0.02, pl_insolerr2=-0.02, st_teff=5772.0), None)
    assert a.p_hz_cons == 0.0 and a.p_hz_opt == 1.0
    assert a.tier is Tier.T2
    assert any("P(kayalık)" in r and "bileşim belirsiz" in r for r in a.reasons)
    codes = {c.code for c in a.checks}
    assert "p_rocky_t2" in codes and "p_rade_le_2p5_t2" not in codes


def test_no_uncertainty_flags_per_used_input():
    # pl_rade hatasız (kullanıldı) -> etiket; st_rad hatasız ama tier'a girmiyor -> etiket yok
    a = assess(_row(pl_rade=1.0, pl_bmasse=NAN, pl_insol=1.0, pl_insolerr1=0.05,
                    pl_insolerr2=-0.05, st_teff=5772.0, st_tefferr1=50.0, st_tefferr2=-50.0,
                    st_rad=1.0, pl_orbsmax=1.0), None)
    assert "no_uncertainty:pl_rade" in a.flags
    assert "no_uncertainty:st_rad" not in a.flags
    assert "no_uncertainty:pl_insol" not in a.flags and "no_uncertainty:st_teff" not in a.flags
    assert "no_uncertainty" not in a.flags  # havuzlanmış etiket artık yok
    # akı yolu L/a²: kullanılan pl_orbsmax ve st_lum etiketlenir, pl_insol yok
    b = assess(_row(pl_rade=1.0, pl_radeerr1=0.05, pl_radeerr2=-0.05, pl_orbsmax=1.0,
                    st_lum=0.0, st_teff=5772.0), None)
    assert {"no_uncertainty:pl_orbsmax", "no_uncertainty:st_lum", "no_uncertainty:st_teff"} <= b.flags
    assert "no_uncertainty:pl_rade" not in b.flags
    # akı yolu R²T⁴/a²: st_rad ve st_teff kullanılır
    c = assess(_row(pl_rade=1.0, pl_radeerr1=0.05, pl_radeerr2=-0.05, pl_orbsmax=1.0,
                    st_rad=1.0, st_teff=5772.0), None)
    assert {"no_uncertainty:pl_orbsmax", "no_uncertainty:st_rad", "no_uncertainty:st_teff"} <= c.flags
    # kütle Zeng dalında kullanıldıysa etiketlenir
    d = assess(_earth(pl_bmasseerr1=NAN, pl_bmasseerr2=NAN), None)
    assert "no_uncertainty:pl_bmasse" in d.flags


def test_empty_constraint_not_added_as_reason():
    rec = _jwst()
    rec["constraint"] = "  "
    a = assess(_earth(), rec)
    assert a.tier is Tier.T4
    assert all(r.strip() for r in a.reasons)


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
