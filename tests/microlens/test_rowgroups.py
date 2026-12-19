"""Row group vekili eşlemesi (duyarlılık aralığı için): yalnız event_id → row group."""
import pandas as pd

from astrai.microlens.bench import rowgroups
from astrai.microlens.data import rgespit as R
from astrai.microlens.schema import MLClass, MLLabel
from tests.microlens.synth_ml import make_pspl


def test_proxy_follows_interleaved_passes():
    assert rowgroups.proxy_rowgroup(3000) == "rg-0-0"
    assert rowgroups.proxy_rowgroup(3016) == "rg-0-0"           # aynı kalan, 16 fark: aynı row group
    assert rowgroups.proxy_rowgroup(3000 + 16 * 20) == "rg-0-0"  # 21. kimlik hâlâ aynı blokta
    assert rowgroups.proxy_rowgroup(3000 + 16 * 21) == "rg-0-1"  # 22. kimlik sonraki blok
    assert rowgroups.proxy_rowgroup(3001) == "rg-1-0"           # komşu kimlik başka geçişte
    # ardışık 50 kimlik (bir bölme grubu) 16 geçişe dağılır
    assert len({rowgroups.proxy_rowgroup(i) for i in range(5000, 5050)}) >= 16


def _lc(seed, eid):
    lc = make_pspl(t0=36.0, u0=0.1, tE=20.0, cadence_min=240.0, seed=seed, event_id=eid)
    lc.meta = {}                                            # önbellek yalnız köken bilgisi kabul eder
    return lc


def _cache(tmp_path):
    ids = [3000, 3016, 3001, 9000]
    lcs, labels, truth = [], [], {}
    for k, rid in enumerate(ids):
        eid = f"ev-{k:016d}"
        lcs.append(_lc(k, eid))
        labels.append(MLLabel(event_id=eid, cls=MLClass.SINGLE_LENS, t0=36.0, u0=0.1, tE=20.0, q=None,
                              s=None, rho=None, source="syn"))
        truth[eid] = {"name": f"RMDC26_{rid:06d}", "rgespit_event_id": rid, "sim_label": "RMDC26_1S1L_ML",
                      "is_out_of_season": False, "obsgroup0_chi2": 500.0, "final_weight": 0.1,
                      "source_is_binary": None}
    fp = "ev-ffffffffffffffff"                              # yanlış pozitif gerçeği: eşlenmez
    lcs.append(_lc(9, fp))
    labels.append(MLLabel(event_id=fp, cls=MLClass.VARIABLE_OR_ARTIFACT, t0=None, u0=None, tE=None,
                          q=None, s=None, rho=None, source="syn"))
    truth[fp] = {"name": "fl_0001", "vartype": "fl"}
    path = tmp_path / "ml.parquet"
    R._save_cache(path, lcs, labels, truth=truth)
    return path


def test_build_from_cache_footer_only_ids(tmp_path):
    df = rowgroups.build_from_cache(_cache(tmp_path))
    assert list(df.columns) == ["event_id", "rowgroup"]
    m = dict(zip(df["event_id"], df["rowgroup"]))
    assert len(m) == 4 and "ev-ffffffffffffffff" not in m
    assert m["ev-0000000000000000"] == m["ev-0000000000000001"] == "rg-0-0"
    assert m["ev-0000000000000002"] == "rg-1-0"


def test_cli_writes_csv_without_labels(tmp_path, capsys):
    out = tmp_path / "rg.csv"
    rowgroups.main(["--cache", str(_cache(tmp_path)), "--out", str(out)])
    text = out.read_text(encoding="utf-8")
    assert text.splitlines()[0] == "event_id,rowgroup"
    for leak in ("RMDC26", "1S1L", "fl_0001", "single_lens", "variable"):
        assert leak not in text
    assert len(pd.read_csv(out)) == 4 and "4 olay" in capsys.readouterr().out
