import json

import numpy as np
import pandas as pd

from astrai.habitability.run import NOTES, WARNING, build_summary, run_all
from astrai.habitability.tiers import FORBIDDEN, Tier

NAN = np.nan
CODES = {t.code for t in Tier}


def _row(name, **kw):
    base = {"pl_name": name, "pl_rade": NAN, "pl_radeerr1": NAN, "pl_radeerr2": NAN,
            "pl_bmasse": NAN, "pl_bmasseerr1": NAN, "pl_bmasseerr2": NAN, "pl_bmassprov": None,
            "pl_orbsmax": NAN, "pl_insol": NAN, "pl_insolerr1": NAN, "pl_insolerr2": NAN,
            "st_teff": NAN, "st_tefferr1": NAN, "st_tefferr2": NAN,
            "st_rad": NAN, "st_lum": NAN, "sy_jmag": NAN, "sy_kmag": NAN,
            "tran_flag": 1.0, "pl_radelim": 0.0, "pl_bmasselim": 0.0, "pl_rade_reflink": None}
    base.update(kw)
    return base


def _frame():
    earth = dict(pl_rade=1.0, pl_radeerr1=0.05, pl_radeerr2=-0.05, pl_bmasse=1.0, pl_bmasseerr1=0.1,
                 pl_bmasseerr2=-0.1, pl_insol=1.0, pl_insolerr1=0.05, pl_insolerr2=-0.05, st_teff=5772.0)
    return pd.DataFrame([
        _row("Earthlike b", **earth),
        _row("Hot Jupiter b", pl_rade=11.0, pl_radeerr1=0.3, pl_radeerr2=-0.3, pl_insol=500.0,
             pl_insolerr1=10.0, pl_insolerr2=-10.0, st_teff=5800.0),
        _row("Empty c"),
        _row("Cool d", **{**earth, "pl_insol": 0.8}),
        _row("Known e", **earth),
    ])


JWST = {"Known e": {"planet": "Known e", "program": "JWST", "result": "atmosphere_detected",
                    "constraint": "CH4 ~4σ", "refs": ["x"], "checked": "2026-12-12",
                    "verified": True, "note": ""}}


def test_run_all_small():
    out = run_all(_frame(), JWST, seed=0)
    assert len(out) == 5
    assert set(out["tier"]) <= CODES
    assert out.loc[out.pl_name == "Known e", "tier"].item() == "T4"
    assert out.loc[out.pl_name == "Empty c", "tier"].item() == "T1"
    assert isinstance(out["flags"].iloc[0], str)
    json.loads(out["checks"].iloc[0])
    again = run_all(_frame(), JWST, seed=0)
    pd.testing.assert_frame_equal(out, again)


def test_summary_has_no_forbidden_words():
    out = run_all(_frame(), JWST, seed=0)
    unver = [{"planet": "X b", "note": "Referans uyuşmuyor", "constraint": "c"}]
    md = build_summary(out, fetched_at="2026-12-19T02:29:03+00:00", unverified=unver)
    assert WARNING in md
    assert "2026-12-19" in md
    low = md.lower()
    for w in FORBIDDEN:
        assert w not in low


def test_summary_table_shows_flags_and_reasons():
    out = pd.DataFrame([{"pl_name": "A b", "tier": "T3", "tier_tr": "x", "p_hz_cons": 0.9,
                         "p_hz_opt": 0.9, "p_rocky": 0.8, "p_subneptune": None, "tsm": 12.0,
                         "esm": 1.0, "flags": "m_dwarf;msini_only", "reasons": "a | b"}])
    md = build_summary(out, fetched_at=None, unverified=[])
    assert "m_dwarf;msini_only" in md
    assert "a / b" in md


def test_summary_has_point_value_and_provenance_notes():
    out = run_all(_frame(), JWST, seed=0)
    md = build_summary(out, fetched_at=None, unverified=[])
    for n in NOTES:
        assert n in md
    assert "basamak" in md and "kesinlik anlamına gelmez" in md


def test_main_cache_independent_of_out(tmp_path, monkeypatch):
    from astrai.habitability import run as R
    seen = {}

    def fake_fetch(cache, refresh):
        seen["cache"] = cache
        return _frame()

    monkeypatch.setattr(R, "fetch_pscomppars", fake_fetch)
    monkeypatch.setattr(R, "load_jwst", lambda path, names: {})
    R.main(["--out", str(tmp_path / "o")])
    assert seen["cache"] == R.DEFAULT_CACHE
    assert (tmp_path / "o" / "tiers.parquet").exists()
    assert (tmp_path / "o" / "tiers_summary.md").exists()
    R.main(["--out", str(tmp_path / "o"), "--cache", str(tmp_path / "c.csv")])
    assert seen["cache"] == tmp_path / "c.csv"
