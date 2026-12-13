"""RGES-PIT adaptörü testleri. Kolon adları docs/microlens-data-schema.md'den."""
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from astrai.microlens.data import rgespit as R
from astrai.microlens.schema import MLClass

IDS = [3000, 306455, 342102]
NAMES = ["RMDC26_003000", "RMDC26_306455", "RMDC26_342102"]


def _meta(labels=("RMDC26_1S1L_ML", "RMDC26_1S2L_ML", "RMDC26_2S2L_ML")):
    return pd.DataFrame({
        "name": ["RMDC26_003000", "RMDC26_306455", "RMDC26_342102"],
        "event_id": IDS,
        "sim_label": list(labels),
        "t0lens1": [2461500.5, 2462000.0, 2462500.25],
        "u0lens1": [0.1, -0.05, 0.3],
        "tE_helio": [20.0, 12.5, 40.0],
        "rho": [0.001, 0.002, 0.003],
        "Planet_q": [np.nan, 1e-4, 2e-3],
        "Planet_s": [np.nan, 1.1, 0.8],
        "ObsGroup_0_chi2": [1000.0, 500.0, 300.0],
        "is_out_of_season": [False, True, False],
        "Source_Is_Binary": [np.nan, np.nan, 0.0],
        "final_weight": [0.1, 0.2, 0.3],
    })


def _obs():
    rows = []
    epochs = [(2461450.3, "F146"), (2461450.1, "F087"), (2461450.2, "F146"), (2461450.4, "F213")]
    for eid in IDS:
        for k, (bjd, filt) in enumerate(epochs):
            rows.append(dict(event_id=eid, epoch_id=k, filt=filt, flux_uJy=100.0,
                             flux_err_uJy=1.0, saturation_flag=0, bjd=bjd))
    # olay 3000: bir doymuş ve bir negatif akılı nokta atılmalı
    rows.append(dict(event_id=3000, epoch_id=9, filt="F146", flux_uJy=5000.0,
                     flux_err_uJy=1.0, saturation_flag=1, bjd=2461450.5))
    rows.append(dict(event_id=3000, epoch_id=10, filt="F146", flux_uJy=-0.5,
                     flux_err_uJy=1.0, saturation_flag=0, bjd=2461450.6))
    return pd.DataFrame(rows).sample(frac=1.0, random_state=1)


def test_to_internal_roundtrip():
    lcs, labels = R.to_internal(_obs(), _meta())
    assert [lc.event_id for lc in lcs] == [R.event_id_for(n) for n in NAMES]
    assert [lb.event_id for lb in labels] == [lc.event_id for lc in lcs]
    assert [lb.cls for lb in labels] == [
        MLClass.SINGLE_LENS, MLClass.PLANETARY_ANOMALY, MLClass.PLANETARY_ANOMALY]
    for lc in lcs:
        assert len(lc.t) == 4
        assert np.all(np.diff(lc.t) > 0)
        np.testing.assert_allclose(lc.t[0], 11450.1)
        np.testing.assert_allclose(lc.mag, 23.9 - 2.5 * np.log10(100.0))
        np.testing.assert_allclose(lc.mag_err, 2.5 / np.log(10) * 0.01)
        assert list(lc.band) == ["F087", "F146", "F146", "F213"]
    assert lcs[0].meta["n_dropped_saturated"] == 1
    assert lcs[0].meta["n_dropped_nonpositive"] == 1
    assert all(set(lc.meta) <= R.LC_META_KEYS for lc in lcs)
    truth = R.ml_truth(_meta())
    assert truth[lcs[1].event_id]["name"] == "RMDC26_306455"
    assert truth[lcs[1].event_id]["rgespit_event_id"] == 306455
    assert truth[lcs[1].event_id]["is_out_of_season"] is True
    assert truth[lcs[1].event_id]["obsgroup0_chi2"] == 500.0
    assert truth[lcs[2].event_id]["sim_label"] == "RMDC26_2S2L_ML"
    single, planet = labels[0], labels[1]
    assert single.t0 == pytest.approx(11500.5)
    assert single.q is None and single.s is None
    assert single.tE == 20.0 and single.u0 == 0.1 and single.rho == 0.001
    assert planet.q == 1e-4 and planet.s == 1.1
    assert planet.source == "rgespit:RMDC26_1S2L_ML"


def test_unknown_label_raises():
    meta = _meta(labels=("RMDC26_1S1L_ML", "RMDC26_3L1S_ML", "RMDC26_2S2L_ML"))
    with pytest.raises(ValueError, match="Bilinmeyen etiket: 'RMDC26_3L1S_ML'"):
        R.to_internal(_obs(), meta)


def test_two_lens_missing_q_raises():
    meta = _meta()
    meta.loc[1, "Planet_q"] = np.nan
    with pytest.raises(ValueError, match="q"):
        R.to_internal(_obs(), meta)


def test_two_lens_large_q_is_binary_star():
    meta = _meta()
    meta.loc[2, "Planet_q"] = 0.3
    _, labels = R.to_internal(_obs(), meta)
    assert labels[2].cls == MLClass.BINARY_STAR


def test_fp_to_internal():
    obs = pd.DataFrame({
        "name": ["OGLE-BLG-CEP-019"] * 3 + ["FL_0_1_2_WFmag_16"] * 2,
        "JD": [2461632.0, 2461631.5, 2461633.0, 2461700.0, 2461699.0],
        "mag": [16.3, 16.4, 16.5, 20.0, 20.1],
        "mag_error": [0.001, 0.001, 0.001, 0.05, 0.05],
        "filter": ["F146", "F087", "F146", "F146", "F213"],
    })
    meta = pd.DataFrame({"name": ["OGLE-BLG-CEP-019", "FL_0_1_2_WFmag_16"],
                         "filename": ["a.fits", "b.fits"], "vartype": ["cep", "fl"]})
    lcs, labels = R.fp_to_internal(obs, meta)
    assert [lc.event_id for lc in lcs] == [R.event_id_for("OGLE-BLG-CEP-019"),
                                           R.event_id_for("FL_0_1_2_WFmag_16")]
    assert all(lc.meta == {} for lc in lcs)
    assert R.fp_truth(meta)[lcs[1].event_id] == {"name": "FL_0_1_2_WFmag_16", "vartype": "fl"}
    assert all(lb.cls == MLClass.VARIABLE_OR_ARTIFACT for lb in labels)
    assert labels[1].source == "rgespit-fp:fl"
    assert labels[0].t0 is None and labels[0].tE is None
    np.testing.assert_allclose(lcs[0].t, [11631.5, 11632.0, 11633.0])
    assert list(lcs[0].band) == ["F087", "F146", "F146"]
    meta.loc[1, "vartype"] = "nova"
    with pytest.raises(ValueError, match="Bilinmeyen etiket: 'nova'"):
        R.fp_to_internal(obs, meta)


def _select_meta():
    rng = np.random.default_rng(3)
    rows = []
    eid = 3000
    for label, n in [("RMDC26_1S1L_ML", 40), ("RMDC26_1S2L_ML", 30), ("RMDC26_2S2L_ML", 30)]:
        for i in range(n):
            two = label != "RMDC26_1S1L_ML"
            rows.append(dict(
                name=f"RMDC26_{eid:06d}", event_id=eid, sim_label=label,
                Planet_q=float(rng.uniform(1e-5, 0.02)) if two else np.nan,
                ObsGroup_0_chi2=1000.0 if i % 3 else 100.0,
                Source_Is_Binary=(float(i % 2) if label == "RMDC26_2S2L_ML" else np.nan),
                is_out_of_season=bool(i % 4 == 0)))
            eid += 1
    meta = pd.DataFrame(rows)
    meta.loc[meta.index[45], "Planet_q"] = np.nan  # 1S2L, q eksik
    return meta


def test_select_events_allow_list_and_seed():
    meta = _select_meta()
    sel = R.select_events(meta, n_per_class=5, seed=7)
    assert sel["cls"].value_counts().to_dict() == {
        MLClass.SINGLE_LENS: 5, MLClass.PLANETARY_ANOMALY: 5}
    pool = R.select_events(meta, n_per_class=10_000, seed=7)
    planets = pool[pool["cls"] == MLClass.PLANETARY_ANOMALY]
    assert (planets["ObsGroup_0_chi2"] > R.ANOMALY_CHI2_MIN).all()
    assert planets["Planet_q"].notna().all()
    s2 = planets[planets["sim_label"] == "RMDC26_2S2L_ML"]
    assert (s2["Source_Is_Binary"] == 0).all()
    singles = pool[pool["cls"] == MLClass.SINGLE_LENS]
    assert len(singles) == 40  # 1S1L'de chi2 ve sezon filtresi yok
    assert pool.attrs["excluded"]["two_lens_nan_q"] == 1
    assert pool.attrs["excluded"]["two_lens_chi2_le_min"] == 20
    assert pool.attrs["excluded"]["binary_source"] == 10
    again = R.select_events(meta, n_per_class=5, seed=7)
    assert list(again["event_id"]) == list(sel["event_id"])
    other = R.select_events(meta, n_per_class=5, seed=8)
    assert list(other["event_id"]) != list(sel["event_id"])


def test_select_events_unknown_label_raises_before_filtering():
    meta = _select_meta()
    extra = meta.iloc[[0]].assign(name="RMDC26_999999", event_id=999999,
                                  sim_label="RMDC26_XYZ", ObsGroup_0_chi2=1.0)
    with pytest.raises(ValueError, match="Bilinmeyen etiket: 'RMDC26_XYZ'"):
        R.select_events(pd.concat([meta, extra], ignore_index=True), n_per_class=5, seed=0)


def test_select_false_positives_unknown_vartype_raises():
    meta = pd.DataFrame({"name": ["A", "B", "C"], "filename": ["a", "b", "c"],
                         "vartype": ["cep", "fl", "nova"]})
    with pytest.raises(ValueError, match="Bilinmeyen etiket: 'nova'"):
        R.select_false_positives(meta, n=2, seed=0)
    sel = R.select_false_positives(meta.iloc[:2], n=5, seed=0)
    assert sorted(sel["name"]) == ["A", "B"]


def test_locate_row_groups():
    # İki geçiş (modül = geçiş sayısı = 2): çift kimlikler A'da, tekler B'de.
    # Sınır olayı 3032 A'nın iki row group'unda. 3017 A'nın aralığında ama tek,
    # yalnızca B'den okunmalı.
    emin = np.array([3000, 3032, 3001, 3049])
    emax = np.array([3032, 3064, 3033, 3065])
    got = R.locate_row_groups([3032, 3017, 3049], emin, emax)
    assert got == {0: {3032}, 1: {3032}, 2: {3017}, 3: {3049}}
    with pytest.raises(ValueError):
        R.locate_row_groups([3070], emin, emax)


def test_cache_roundtrip(tmp_path):
    lcs, labels = R.to_internal(_obs(), _meta())
    path = tmp_path / "c.parquet"
    R._save_cache(path, lcs, labels)
    lcs2, labels2 = R._load_cache(path)
    assert [lc.event_id for lc in lcs2] == [lc.event_id for lc in lcs]
    for a, b in zip(lcs, lcs2):
        np.testing.assert_array_equal(a.t, b.t)
        np.testing.assert_allclose(a.mag, b.mag, rtol=1e-6)
        np.testing.assert_allclose(a.mag_err, b.mag_err, rtol=1e-6)
        assert list(a.band) == list(b.band)
        assert a.meta == b.meta
    assert labels2 == labels


def test_cache_float32_roundtrip(tmp_path):
    lcs, labels = R.to_internal(_obs(), _meta())
    lcs[0].t = lcs[0].t + 1e-6  # float64 hassasiyeti korunmalı
    path = tmp_path / "c.parquet"
    R._save_cache(path, lcs, labels, extra={"seed": 3})
    schema = pq.read_schema(path)
    assert schema.field("t").type == pa.float64()
    assert schema.field("mag").type == pa.float32()
    assert schema.field("mag_err").type == pa.float32()
    assert R.cache_info(path)["seed"] == 3
    lcs2, _ = R._load_cache(path)
    for a, b in zip(lcs, lcs2):
        np.testing.assert_array_equal(a.t, b.t)
        np.testing.assert_array_equal(a.mag.astype(np.float32), b.mag)
        np.testing.assert_array_equal(a.mag_err.astype(np.float32), b.mag_err)


def test_iter_cached_streams_across_row_groups(tmp_path):
    lcs, labels = R.to_internal(_obs(), _meta())
    path = tmp_path / "c.parquet"
    R._save_cache(path, lcs, labels, row_group_size=3)  # 4 noktalık olaylar row group sınırını aşar
    assert pq.ParquetFile(path).num_row_groups > len(lcs)
    it = R.iter_cached(path)
    assert not isinstance(it, list)
    got = list(it)
    assert [lc.event_id for lc, _ in got] == [lc.event_id for lc in lcs]
    assert [lb for _, lb in got] == labels
    for (b, _), a in zip(got, lcs):
        np.testing.assert_array_equal(a.t, b.t)
        assert list(a.band) == list(b.band)


def _cluster_fixture():
    # İki geçiş: çiftler A'da, tekler B'de; her row group 5 olay.
    emin = np.array([3000, 3010, 3020, 3030, 3001, 3011, 3021, 3031])
    emax = np.array([3008, 3018, 3028, 3038, 3009, 3019, 3029, 3039])
    ids = np.arange(3000, 3040)
    pool = pd.DataFrame({"event_id": ids,
                         "cls": [MLClass.SINGLE_LENS if i < 3020 else MLClass.PLANETARY_ANOMALY
                                 for i in ids]})
    return pool, emin, emax


def test_cluster_select_deterministic():
    pool, emin, emax = _cluster_fixture()
    sel, sampled = R.cluster_select(pool, emin, emax, n_per_class=7, seed=0)
    assert sel["cls"].value_counts().to_dict() == {
        MLClass.SINGLE_LENS: 7, MLClass.PLANETARY_ANOMALY: 7}
    assert set(sampled) == {"single_lens", "planetary_anomaly"}
    for cls in (MLClass.SINGLE_LENS, MLClass.PLANETARY_ANOMALY):
        rgs = sampled[cls.value]
        assert len(rgs) == 2  # 5 + 2
        members = set()
        for rg in rgs:
            members |= set(range(int(emin[rg]), int(emax[rg]) + 1, 2))
        assert set(sel.loc[sel["cls"] == cls, "event_id"]) <= members
    sel2, sampled2 = R.cluster_select(pool, emin, emax, n_per_class=7, seed=0)
    assert list(sel2["event_id"]) == list(sel["event_id"]) and sampled2 == sampled
    outs = {tuple(R.cluster_select(pool, emin, emax, 7, seed=s)[0]["event_id"]) for s in range(6)}
    assert len(outs) > 1
    big, _ = R.cluster_select(pool, emin, emax, n_per_class=100, seed=0)
    assert len(big) == 40


def test_cluster_select_skips_boundary_events():
    # 3008 iki row group'a bölünmüş: komşu row group'u da okutacağı için alınmaz.
    emin = np.array([3000, 3008])
    emax = np.array([3008, 3016])
    pool = pd.DataFrame({"event_id": np.arange(3000, 3017),
                         "cls": [MLClass.SINGLE_LENS] * 17})
    sel, sampled = R.cluster_select(pool, emin, emax, n_per_class=100, seed=0)
    assert 3008 not in set(sel["event_id"])
    assert len(sel) == 16
    wanted = R.locate_row_groups(sel["event_id"], emin, emax)
    assert set(wanted) <= set(sampled["single_lens"])


FORBIDDEN_META = {"sim", "sim_label", "vartype", "name", "rgespit_event_id",
                  "is_out_of_season", "obsgroup0_chi2", "final_weight", "source_is_binary"}


def test_cached_lc_meta_has_no_truth_and_truth_sidecar(tmp_path):
    lcs, labels = R.to_internal(_obs(), _meta())
    path = tmp_path / "c.parquet"
    R._save_cache(path, lcs, labels, truth=R.ml_truth(_meta()))
    for lc, lb in R.iter_cached(path):
        assert set(lc.meta) <= R.LC_META_KEYS
        assert not (set(lc.meta) & FORBIDDEN_META)
        assert lc.event_id.startswith("ev-") and "RMDC26" not in lc.event_id
    truth = R.load_truth(path)
    assert sorted(t["name"] for t in truth.values()) == NAMES
    assert set(truth) == {lc.event_id for lc in lcs}


def test_cache_writer_rejects_truth_on_lc_meta(tmp_path):
    lcs, labels = R.to_internal(_obs(), _meta())
    lcs[0].meta["sim_label"] = "RMDC26_1S1L_ML"
    with pytest.raises(ValueError, match="lc.meta"):
        R._save_cache(tmp_path / "c.parquet", lcs, labels)


_REAL_CACHES = sorted(Path("data/microlens/cache").glob("*.parquet"))


@pytest.mark.skipif(not _REAL_CACHES, reason="yerel RGES-PIT önbelleği yok")
@pytest.mark.parametrize("path", _REAL_CACHES, ids=lambda p: p.name)
def test_real_cache_lc_meta_has_no_truth(path):
    info = R.cache_info(path)
    if info.get("format") != R.CACHE_FORMAT:
        pytest.skip("eski biçim (bir sonraki çağrıda yeniden kurulur)")
    assert len(info["lc_meta"]) == len(info["event_ids"]) == len(info["labels"])
    for m in info["lc_meta"]:
        assert set(m) <= R.LC_META_KEYS
    assert all(e.startswith("ev-") for e in info["event_ids"])
    assert set(info["truth"]) == set(info["event_ids"])


def _no_network(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("ağ çağrısı yapılmamalıydı")
    monkeypatch.setattr(R, "hf_hub_download", boom)
    monkeypatch.setattr(R, "HfFileSystem", boom)


def test_load_subset_reads_cache_without_network(tmp_path, monkeypatch):
    lcs, labels = R.to_internal(_obs(), _meta())
    R._save_cache(R.subset_cache_path(tmp_path, R.REVISION, 2, 0), lcs, labels)
    _no_network(monkeypatch)
    lcs2, labels2 = R.load_subset(n_per_class=2, seed=0, cache_dir=tmp_path)
    assert labels2 == labels
    assert len(lcs2) == 3
    streamed = list(R.iter_subset(n_per_class=2, seed=0, cache_dir=tmp_path))
    assert [lb for _, lb in streamed] == labels


def test_iter_false_positives_reads_cache_without_network(tmp_path, monkeypatch):
    obs = pd.DataFrame({"name": ["A"] * 3, "JD": [2461632.0, 2461631.5, 2461633.0],
                        "mag": [16.3, 16.4, 16.5], "mag_error": [0.001] * 3,
                        "filter": ["F146"] * 3})
    meta = pd.DataFrame({"name": ["A"], "filename": ["a.fits"], "vartype": ["cep"]})
    lcs, labels = R.fp_to_internal(obs, meta)
    R._save_cache(R.fp_cache_path(tmp_path, R.REVISION_FP, 1, 0), lcs, labels)
    _no_network(monkeypatch)
    got = list(R.iter_false_positives(n=1, seed=0, cache_dir=tmp_path))
    assert [lb for _, lb in got] == labels


def test_loader_defaults():
    import inspect
    assert inspect.signature(R.load_subset).parameters["n_per_class"].default == 1500
    assert inspect.signature(R.iter_subset).parameters["n_per_class"].default == 1500
    assert inspect.signature(R.load_false_positives).parameters["n"].default == 1500
    assert inspect.signature(R.iter_false_positives).parameters["n"].default == 1500


def test_revisions_are_pinned_hashes():
    for rev in (R.REVISION, R.REVISION_FP):
        assert len(rev) == 40 and all(c in "0123456789abcdef" for c in rev)


@pytest.mark.live
def test_load_subset_small(tmp_path, monkeypatch):
    lcs, labels = R.load_subset(n_per_class=5, seed=0, cache_dir=tmp_path)
    counts = pd.Series([lb.cls for lb in labels]).value_counts().to_dict()
    # Bu revizyonda BINARY_STAR örneği yok (docs/microlens-data-schema.md).
    assert counts == {MLClass.SINGLE_LENS: 5, MLClass.PLANETARY_ANOMALY: 5}
    assert all(len(lc.t) > 1000 and np.all(np.diff(lc.t) >= 0) for lc in lcs)
    assert R.LAST_FETCH_STATS["obs_bytes"] > 0
    info = R.cache_info(R.subset_cache_path(tmp_path, R.REVISION, 5, 0))
    assert info["sampling"] == "cluster_row_groups" and info["sampled_row_groups"]
    assert info["excluded"]["two_lens_nan_q"] == 0
    assert all(set(lc.meta) <= R.LC_META_KEYS for lc in lcs)
    truth = R.load_truth(R.subset_cache_path(tmp_path, R.REVISION, 5, 0))
    assert set(truth) == {lc.event_id for lc in lcs}
    assert all(t["name"].startswith("RMDC26_") for t in truth.values())

    fp_lcs, fp_labels = R.load_false_positives(n=5, seed=0, cache_dir=tmp_path)
    assert len(fp_labels) == 5
    assert all(lb.cls == MLClass.VARIABLE_OR_ARTIFACT for lb in fp_labels)
    assert all(len(lc.t) > 1000 for lc in fp_lcs)

    _no_network(monkeypatch)
    lcs2, labels2 = R.load_subset(n_per_class=5, seed=0, cache_dir=tmp_path)
    assert labels2 == labels
    assert all(np.array_equal(a.t, b.t) for a, b in zip(lcs, lcs2))
    _, fp_labels2 = R.load_false_positives(n=5, seed=0, cache_dir=tmp_path)
    assert fp_labels2 == fp_labels
