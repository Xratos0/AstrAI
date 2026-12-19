"""Kör benchmark: bölme, ağır geçiş, ucuz geçiş, metrikler, devam etme."""
import json

import numpy as np
import pandas as pd
import pytest

from astrai.microlens.bench import evaluate, metrics, runner
from astrai.microlens.bench.select import build_targets
from astrai.microlens.data import challenge2018
from astrai.microlens.schema import MLClass, MLLabel
from tests.microlens.synth_ml import make_flat, make_pspl

CUT_KEYS = ("full", "m5", "0", "p5")


def _label(eid, cls, t0=36.0):
    return MLLabel(event_id=eid, cls=cls, t0=t0, u0=0.1, tE=20.0, q=None, s=None, rho=None, source="syn")


def test_build_targets_stratified_disjoint():
    labels, groups = [], {}
    for cls in (MLClass.SINGLE_LENS, MLClass.PLANETARY_ANOMALY, MLClass.VARIABLE_OR_ARTIFACT):
        for i in range(3000):
            eid = f"{cls.value}-{i}"
            labels.append(_label(eid, cls))
            groups[eid] = f"g-{cls.value}-{i // 3}"
    df = build_targets(labels, groups)
    assert list(df.columns) == ["event_id", "cls", "t0", "tE", "group", "split"]
    assert set(df.split) == {"train", "dev", "test"}
    assert df.event_id.is_unique
    assert (df.groupby("group").split.nunique() == 1).all()           # grup tek bölümde
    for cls, sub in df.groupby("cls"):
        frac = sub.split.value_counts(normalize=True)
        for name, want in (("train", 0.6), ("dev", 0.2), ("test", 0.2)):
            assert abs(frac[name] - want) <= 0.05, (cls, name, frac[name])
    # aynı grup, hangi alt küme yüklenirse yüklensin aynı bölüme düşer
    sub = build_targets(labels[::7], groups)
    merged = sub.merge(df, on="event_id", suffixes=("_s", ""))
    assert (merged.split_s == merged.split).all()


def test_build_targets_missing_group_raises():
    with pytest.raises(KeyError):
        build_targets([_label("a", MLClass.SINGLE_LENS)], {})


def test_run_event_synthetic():
    lc = make_pspl(t0=36.0, u0=0.1, tE=20.0, cadence_min=60.0, event_id="syn")
    row = runner.run_event(lc, _label("syn", MLClass.SINGLE_LENS), "dev", group="g")
    assert set(row) == {"event_id", "split", "truth_cls", "group", "cuts", "runtime_s", "error",
                        "feat_version"}
    assert row["feat_version"] == 2
    assert row["error"] is None and row["truth_cls"] == "single_lens" and row["group"] == "g"
    from astrai.microlens.features import FEATURE_NAMES
    assert list(row["cuts"]["full"]["feats"]) == FEATURE_NAMES
    assert set(row["cuts"]) == set(CUT_KEYS)
    for k in CUT_KEYS:
        assert row["cuts"][k] is not None, k
        assert set(row["cuts"][k]) == {"fit", "feats", "robust"}
    json.dumps(row)                                                    # JSONL'e yazılabilir
    probs = {MLClass.SINGLE_LENS: 1.0}
    out = evaluate.decide_cut(row["cuts"]["full"], probs)
    assert out["status_tr"] == "TEK MERCEK"

    # eğitim bölümü yalnız tam kesiti hesaplar
    tr = runner.run_event(lc, _label("syn", MLClass.SINGLE_LENS), "train")
    assert tr["cuts"]["full"] is not None and all(tr["cuts"].get(k) is None for k in CUT_KEYS[1:])


def test_run_event_short_cut_is_none_and_errors_are_caught():
    lc = make_flat(cadence_min=60.0, event_id="flat")
    row = runner.run_event(lc, _label("flat", MLClass.SINGLE_LENS, t0=0.5), "dev")  # t0-5 < ilk nokta
    assert row["cuts"]["m5"] is None and row["cuts"]["full"] is not None
    bad = runner.run_event(lc, _label("flat", MLClass.SINGLE_LENS, t0=float("nan")), "dev")
    assert bad["error"] is None and bad["cuts"]["full"] is not None
    assert all(bad["cuts"][k] is None for k in CUT_KEYS[1:])           # t0 sonlu değil: kesit yok
    broken = runner.run_event(None, _label("x", MLClass.SINGLE_LENS), "dev")
    assert broken["error"] and broken["cuts"] == {}


def test_frame_plumbing(monkeypatch):
    lc = make_pspl(cadence_min=60.0, event_id="syn")
    rows = [runner.run_event(lc, _label("syn", MLClass.SINGLE_LENS), "dev"),
            {"event_id": "bad", "split": "dev", "truth_cls": "single_lens", "group": "g",
             "cuts": {}, "runtime_s": 0.1, "error": "boom"}]
    mono = pd.DataFrame([[0.0, 1.0, 0.0, 0.0]] * 2, columns=[c.value for c in MLClass])
    monkeypatch.setattr(evaluate, "predict_proba", lambda model, X: mono.iloc[: len(X)].set_axis(X.index))
    df = evaluate.build_frame(rows, model=object())
    assert list(df.columns) == ["event_id", "split", "truth_cls", "group", "status_full", "status_m5", "status_0",
                                "status_p5", "probs_full", "t0_fit", "tE_fit", "delta_chi2",
                                "runtime_s", "error"]
    ok = df[df.event_id == "syn"].iloc[0]
    assert ok.status_full == "TEK MERCEK" and ok.status_0 is not None
    bad = df[df.event_id == "bad"].iloc[0]
    assert bad.error == "boom" and bad.status_full is None


def _rows8():
    A, S, V = "ANOMALİ ADAYI", "TEK MERCEK", "DEĞİŞEN YILDIZ"
    spec = [("planetary_anomaly", A, A), ("planetary_anomaly", A, S), ("planetary_anomaly", S, S),
            ("single_lens", S, S), ("single_lens", A, S),
            ("variable_or_artifact", V, None), ("variable_or_artifact", S, None),
            ("variable_or_artifact", V, None)]
    rows = []
    for i, (t, full, zero) in enumerate(spec):
        p = {c.value: 0.0 for c in MLClass}
        p[t] = 1.0
        rows.append(dict(event_id=f"e{i}", split="dev", truth_cls=t, status_full=full, status_m5=None,
                         status_0=zero, status_p5=None, probs_full=p, t0_fit=1.0, tE_fit=2.0,
                         delta_chi2=100.0, runtime_s=float(i + 1), error=None))
    return pd.DataFrame(rows)


def test_score_rates():
    s = metrics.score(_rows8())
    assert s["anomaly_recall"] == pytest.approx(2 / 3)
    assert s["planetary_recall"] == pytest.approx(2 / 3)
    assert s["single_false_anomaly"] == pytest.approx(1 / 2)
    assert s["variable_catch"] == pytest.approx(2 / 3)
    assert s["early_anomaly_rate"] == pytest.approx(1 / 3)
    assert s["ece"] == pytest.approx(0.0)
    assert s["median_runtime_s"] == pytest.approx(4.5)
    assert s["n_errors"] == 0 and s["n_empty"] == 0 and s["n"] == 8
    assert s["confusion"]["planetary_anomaly"]["ANOMALİ ADAYI"] == 2
    lo, hi = s["ci"]["anomaly_recall"]
    assert 0.0 <= lo <= 2 / 3 <= hi <= 1.0
    assert metrics.STOP_RULE.max_rounds == 5 and not metrics.STOP_RULE.met(s)


def test_score_reports_errors_and_empty():
    df = _rows8()
    df.loc[0, "error"] = "boom"
    df.loc[1, "status_full"] = None
    s = metrics.score(df)
    assert s["n_errors"] == 1 and s["n_empty"] == 1 and s["n"] == 8
    assert s["anomaly_recall"] == pytest.approx(0.0)       # kalan tek anomali (index 2) TEK MERCEK


def test_resume(tmp_path, monkeypatch):
    out = tmp_path / "rows.jsonl"
    good = {"event_id": "e1", "error": None}
    bad = {"event_id": "e2", "error": "boom"}
    out.write_text(json.dumps(good) + "\n" + json.dumps(bad) + "\n" + '{"event_id": "e3", "er', encoding="utf-8")
    calls = []

    def fake(lc, label, split, group=None):
        calls.append(label.event_id)
        return {"event_id": label.event_id, "error": None}

    monkeypatch.setattr(runner, "run_event", fake)
    events = [(make_flat(cadence_min=600.0, event_id=e), _label(e, MLClass.SINGLE_LENS)) for e in ("e1", "e2", "e3", "e4")]
    meta = {e: ("dev", "g") for e in ("e1", "e2", "e3")}      # e4 bu bölümde değil
    n = runner.run_events(iter(events), meta, out, workers=1)
    assert calls == ["e2", "e3"] and n == 2
    ids = [json.loads(line)["event_id"] for line in out.read_text(encoding="utf-8").splitlines()]
    assert sorted(ids) == ["e1", "e2", "e3"]
    assert runner.run_events(iter(events), meta, out, workers=1) == 0   # tekrar: iş yok


def test_split_test_refused_without_final(tmp_path):
    rows = tmp_path / "r.jsonl"
    rows.write_text("", encoding="utf-8")
    for split in ("test", "ext2018"):
        with pytest.raises(SystemExit) as e:
            evaluate.main(["--rows", str(rows), "--split", split])
        assert e.value.code not in (0, None)


def test_dev_log_append(tmp_path):
    log = tmp_path / "log.md"
    evaluate.append_dev_log(log, "test")
    evaluate.append_dev_log(log, "ext2018")
    lines = log.read_text(encoding="utf-8").splitlines()
    assert lines[0].startswith("#") and sum("split=test" in x for x in lines) == 1
    assert sum("split=ext2018" in x for x in lines) == 1


def test_challenge2018_missing_folder(tmp_path):
    with pytest.raises(FileNotFoundError) as e:
        challenge2018.load(tmp_path / "yok")
    assert "microlensing-source.org" in str(e.value)


# --- ucuz geçiş: kesit başına öznitelik ve uçtan uca main -------------------------------------

def _fit_dict(t0=36.0):
    return dict(t0=t0, u0=0.1, tE=20.0, fs=1.0, fb=0.0, chi2=100.0, chi2_flat=5000.0, dof=90,
                converged=True, at_bound=False)


def _cut_rec(marker, **feat_over):
    from astrai.microlens.features import FEATURE_NAMES
    feats = dict.fromkeys(FEATURE_NAMES, 0.0)
    feats.update(chi2_dof=marker, peak_coverage=1.0, n_event_points=50.0, max_resid_run=0.0)
    feats.update(feat_over)
    return {"fit": _fit_dict(), "feats": feats}


def test_build_frame_uses_each_cuts_own_features(monkeypatch):
    seen = {}

    def spy(model, X):
        seen[len(seen)] = X["chi2_dof"].tolist()
        return pd.DataFrame([[0.0, 1.0, 0.0, 0.0]] * len(X), columns=[c.value for c in MLClass], index=X.index)

    monkeypatch.setattr(evaluate, "predict_proba", spy)
    rows = []
    for i in range(2):
        cuts = {name: _cut_rec(10.0 * (j + 1) + i) for j, name in enumerate(("full", "m5", "0", "p5"))}
        rows.append({"event_id": f"e{i}", "split": "dev", "truth_cls": "single_lens", "group": "g",
                     "cuts": cuts, "runtime_s": 1.0, "error": None})
    rows[1]["cuts"]["m5"] = None                        # boş kesit: o kesite satır gitmez
    evaluate.build_frame(rows, model=object())
    # çağrı sırası full, m5, 0, p5; her çağrı yalnız kendi kesitinin değerlerini görür
    assert seen == {0: [10.0, 11.0], 1: [20.0], 2: [30.0, 31.0], 3: [40.0, 41.0]}


def _heavy_rows(splits=(("train", 30), ("dev", 8)), feat_version=None):
    rng = np.random.default_rng(0)
    rows = []
    for cls, base in (("single_lens", 1.0), ("planetary_anomaly", 5.0), ("variable_or_artifact", 25.0)):
        for split, n in splits:
            for i in range(n):
                feats = dict(chi2_dof=base + rng.normal(0, 0.3))
                cut = _cut_rec(feats["chi2_dof"])
                row = {"event_id": f"{cls}-{split}-{i}", "split": split, "truth_cls": cls,
                       "group": f"g-{cls}-{split}-{i}", "cuts": {"full": cut, "m5": cut, "0": cut, "p5": cut}
                       if split != "train" else {"full": cut},
                       "runtime_s": 1.0 + i, "error": None}
                if feat_version is not None:
                    row["feat_version"] = feat_version
                rows.append(row)
    return rows


def _write_final_inputs(tmp_path, rows, target_rows=None):
    """Satır dosyası + hedef tablosu (hedef tablosunda sınıf kolonu da var; ön kontrol okumamalı)."""
    path = tmp_path / "heavy.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    targets = tmp_path / "targets.csv"
    pd.DataFrame([{"event_id": r["event_id"], "cls": r.get("truth_cls"), "group": r.get("group"),
                   "split": r["split"]} for r in (target_rows or rows)]).to_csv(targets, index=False)
    return path, targets


def test_evaluate_main_end_to_end(tmp_path, monkeypatch, capsys):
    path = tmp_path / "heavy.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in _heavy_rows()) + "\n", encoding="utf-8")
    log = tmp_path / "dev_log.md"
    monkeypatch.setattr(evaluate, "DEV_LOG", log)

    with pytest.raises(SystemExit) as e:                  # --final yok: reddedilir, günlük yazılmaz
        evaluate.main(["--rows", str(path), "--split", "test"])
    assert e.value.code not in (0, None) and not log.exists()

    path, targets = _write_final_inputs(tmp_path, _heavy_rows(feat_version=2))
    model_out = tmp_path / "m.joblib"
    evaluate.main(["--rows", str(path), "--split", "dev", "--final", "--targets", str(targets),
                   "--model-out", str(model_out)])
    printed = json.loads(capsys.readouterr().out)
    saved = json.loads((tmp_path / "heavy_dev_score.json").read_text(encoding="utf-8"))
    assert printed == saved and model_out.exists()
    for k in ("anomaly_recall", "planetary_recall", "single_false_anomaly", "variable_catch",
              "early_anomaly_rate", "confusion", "ece", "median_runtime_s", "ci", "n", "n_errors", "n_empty"):
        assert k in printed, k
    assert printed["n"] == 24 and printed["n_errors"] == 0   # yalnız dev satırları skorlandı
    assert printed["variable_catch"] >= 0.5                       # sınıflar ayrılabilir: model gerçekten eğitildi
    lines = log.read_text(encoding="utf-8").splitlines()
    assert sum("split=dev" in x for x in lines) == 1


# --- C9b: test bakışından önce kayıt, grup bootstrap, çöken işçi satırı -------------------------

def _clustered_rows(n_groups=20, per_group=10, with_group=True):
    """Her grup içi tamamen homojen: yarısı hep ANOMALİ, yarısı hep TEK MERCEK (hepsi planetary)."""
    from astrai.microlens.vetting import MLStatus
    p = {c.value: 0.0 for c in MLClass}
    p["planetary_anomaly"] = 1.0
    rows = []
    for g in range(n_groups):
        st = (MLStatus.ANOMALY if g % 2 == 0 else MLStatus.SINGLE_LENS).tr
        for i in range(per_group):
            rec = dict(event_id=f"g{g}-{i}", split="dev", truth_cls="planetary_anomaly", status_full=st,
                       status_m5=None, status_0=st, status_p5=None, probs_full=p, t0_fit=1.0, tE_fit=2.0,
                       delta_chi2=100.0, runtime_s=1.0, error=None)
            if with_group:
                rec["group"] = f"grp-{g}"
            rows.append(rec)
    return pd.DataFrame(rows)


def test_group_bootstrap_is_wider_than_event_bootstrap():
    g = metrics.score(_clustered_rows())
    e = metrics.score(_clustered_rows(with_group=False))
    assert g["ci_method"] == "group" and g["n_groups"] == 20
    assert e["ci_method"] == "event" and e["n_groups"] is None
    assert g["anomaly_recall"] == e["anomaly_recall"] == pytest.approx(0.5)      # nokta oranı değişmez
    gl, gh = g["ci"]["anomaly_recall"]
    el, eh = e["ci"]["anomaly_recall"]
    assert (gh - gl) > 1.5 * (eh - el)


def test_group_bootstrap_resamples_whole_groups():
    s = metrics.score(_clustered_rows(n_groups=10, per_group=5), n_boot=200)
    lo, hi = s["ci"]["anomaly_recall"]
    assert s["ci_method"] == "group" and hi - lo >= 0.4        # 10 homojen grup: aralık geniş


def test_build_frame_carries_group(monkeypatch):
    monkeypatch.setattr(evaluate, "predict_proba", lambda m, X: pd.DataFrame(
        [[0.0, 1.0, 0.0, 0.0]] * len(X), columns=[c.value for c in MLClass], index=X.index))
    rows = [{"event_id": "e0", "split": "dev", "truth_cls": "single_lens", "group": "ml-7",
             "cuts": {"full": _cut_rec(1.0)}, "runtime_s": 1.0, "error": None},
            {"event_id": "e1", "split": "dev", "truth_cls": "single_lens", "group": "ml-8",
             "cuts": {}, "runtime_s": None, "error": "boom"}]
    df = evaluate.build_frame(rows, model=object())
    assert df["group"].tolist() == ["ml-7", "ml-8"]


def test_final_logs_before_scoring_even_if_scoring_raises(tmp_path, monkeypatch):
    path, targets = _write_final_inputs(tmp_path, _heavy_rows(feat_version=2))
    log = tmp_path / "dev_log.md"
    monkeypatch.setattr(evaluate, "DEV_LOG", log)

    def boom(*a, **k):
        raise RuntimeError("skor çöktü")

    monkeypatch.setattr(evaluate, "score", boom)
    with pytest.raises(RuntimeError):
        evaluate.main(["--rows", str(path), "--split", "dev", "--final", "--targets", str(targets)])
    assert sum("split=dev" in x for x in log.read_text(encoding="utf-8").splitlines()) == 1


def test_error_row_keeps_truth_and_group():
    row = runner._error_row("e1", "dev", ValueError("x"), truth_cls="planetary_anomaly", group="ml-3")
    assert row["truth_cls"] == "planetary_anomaly" and row["group"] == "ml-3" and row["split"] == "dev"
    assert row["cuts"] == {} and row["error"].startswith("ValueError")


def test_crashed_worker_row_keeps_truth_and_group(tmp_path, monkeypatch):
    class _Res:
        def get(self):
            raise RuntimeError("işçi öldü")

    class _Pool:
        def __init__(self, n): pass
        def apply_async(self, fn, args): return _Res()
        def close(self): pass
        def join(self): pass

    monkeypatch.setattr(runner.mp, "Pool", _Pool)
    out = tmp_path / "rows.jsonl"
    ev = [(make_flat(cadence_min=600.0, event_id="e1"), _label("e1", MLClass.PLANETARY_ANOMALY))]
    runner.run_events(iter(ev), {"e1": ("dev", "ml-9")}, out, workers=2)
    row = json.loads(out.read_text(encoding="utf-8"))
    assert row["truth_cls"] == "planetary_anomaly" and row["group"] == "ml-9" and row["split"] == "dev"
    assert row["error"].startswith("RuntimeError")


def test_too_few_groups_falls_back_to_event_bootstrap():
    s = metrics.score(_clustered_rows(n_groups=metrics.MIN_GROUPS_FOR_CLUSTER - 1, per_group=10))
    assert s["ci_method"] == "event" and s["n_groups"] == metrics.MIN_GROUPS_FOR_CLUSTER - 1
    one = _clustered_rows(n_groups=4, per_group=10)
    one["group"] = "ext2018"
    s1 = metrics.score(one)
    assert s1["ci_method"] == "event" and s1["n_groups"] == 1
    lo, hi = s1["ci"]["anomaly_recall"]
    assert hi > lo                                              # sıfır genişlikli aralık yok


# --- Tur 2: öznitelik sürümü ------------------------------------------------------------------

def _v_rows(version, n_train=30, n_dev=8):
    """Sürüm 1: feats yalnız V1 alanları, feat_version yok. Sürüm 2: tüm alanlar + feat_version."""
    from astrai.microlens.features import FEATURE_NAMES_BY_VERSION
    names = FEATURE_NAMES_BY_VERSION[version]
    rng = np.random.default_rng(version)
    rows = []
    for cls, base in (("single_lens", 1.0), ("planetary_anomaly", 5.0), ("variable_or_artifact", 25.0)):
        for split, n in (("train", n_train), ("dev", n_dev)):
            for i in range(n):
                feats = {k: v for k, v in _cut_rec(base + rng.normal(0, 0.3))["feats"].items() if k in names}
                cut = {"fit": _fit_dict(), "feats": feats}
                row = {"event_id": f"{cls}-{split}-{i}-v{version}", "split": split, "truth_cls": cls,
                       "group": f"g-{cls}-{split}-{i}", "cuts": {"full": cut, "m5": cut, "0": cut, "p5": cut},
                       "runtime_s": 1.0, "error": None}
                if version != 1:
                    row["feat_version"] = version
                rows.append(row)
    return rows


def test_feature_version_detection():
    assert evaluate.feature_version(_v_rows(1)) == 1          # alan yok → sürüm 1
    assert evaluate.feature_version(_v_rows(2)) == 2
    assert evaluate.feature_version([]) == 1
    with pytest.raises(ValueError, match="sürüm"):
        evaluate.feature_version(_v_rows(1) + _v_rows(2))      # karışık: reddedilir
    with pytest.raises(ValueError, match="sürüm"):
        evaluate.feature_version([{"event_id": "x", "feat_version": 7, "cuts": {"full": {"feats": {}}}}])
    # özniteliksiz (hatalı) satırın sürümü sayılmaz
    err = {"event_id": "e", "split": "dev", "cuts": {}, "error": "boom"}
    assert evaluate.feature_version(_v_rows(2) + [err]) == 2


def test_evaluate_refuses_mixed_versions(tmp_path):
    path = tmp_path / "mixed.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in _v_rows(1) + _v_rows(2)) + "\n", encoding="utf-8")
    with pytest.raises(SystemExit) as e:
        evaluate.main(["--rows", str(path), "--split", "dev"])
    assert "sürüm" in str(e.value.code)


@pytest.mark.parametrize("version", [1, 2])
def test_evaluate_selects_matching_feature_list(tmp_path, capsys, version):
    from astrai.microlens.features import FEATURE_NAMES_BY_VERSION
    path = tmp_path / f"v{version}.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in _v_rows(version)) + "\n", encoding="utf-8")
    model_out = tmp_path / "m.joblib"
    evaluate.main(["--rows", str(path), "--split", "dev", "--model-out", str(model_out)])
    printed = json.loads(capsys.readouterr().out)
    assert printed["n"] == 24 and printed["n_errors"] == 0
    meta = json.loads((tmp_path / "microlens_meta.json").read_text(encoding="utf-8"))
    assert meta["feature_names"] == FEATURE_NAMES_BY_VERSION[version]


def test_train_model_and_classify_accept_feature_names():
    from astrai.microlens import classify
    from astrai.microlens.features import FEATURE_NAMES_V1
    model = evaluate.train_model(_v_rows(1))                   # V1 satırlarında v2 alanı yok
    assert model.feature_names == FEATURE_NAMES_V1
    X = pd.DataFrame([r["cuts"]["full"]["feats"] for r in _v_rows(1) if r["split"] == "train"])
    y = [MLClass(r["truth_cls"]) for r in _v_rows(1) if r["split"] == "train"]
    m = classify.train(X, y, seed=0, feature_names=FEATURE_NAMES_V1)
    assert m.feature_names == FEATURE_NAMES_V1
    assert list(classify.predict_proba(m, X).columns) == [c.value for c in MLClass]


def test_build_frame_binned_gate_only_for_v2_rows(monkeypatch):
    monkeypatch.setattr(evaluate, "predict_proba", lambda m, X: pd.DataFrame(
        [[0.05, 0.9, 0.0, 0.05]] * len(X), columns=[c.value for c in MLClass], index=X.index))
    v2 = {"event_id": "e2", "split": "dev", "truth_cls": "planetary_anomaly", "group": "g", "feat_version": 2,
          "cuts": {"full": _cut_rec(1.0, max_resid_run=1.0, binned_run_1h=4.0)}, "runtime_s": 1.0, "error": None}
    df = evaluate.build_frame([v2], model=object())
    assert df.iloc[0].status_full == "ANOMALİ ADAYI"
    feats_v1 = {k: v for k, v in v2["cuts"]["full"]["feats"].items() if k != "binned_run_1h"}
    v1 = {**v2, "event_id": "e1", "cuts": {"full": {"fit": _fit_dict(), "feats": feats_v1}}}
    del v1["feat_version"]
    df1 = evaluate.build_frame([v1], model=object())
    assert df1.iloc[0].status_full == "TEK MERCEK"


# --- Tur 2 düzeltme 1: dayanıklı fit durumu satırda, olay dışı kesitte atlanır -----------------

ROBUST_KEYS = {"computed", "converged", "usable", "tE", "at_bound", "chi2", "robust_used"}


def test_row_records_robust_status_for_event():
    from astrai.microlens.features import FEATURE_NAMES
    lc = make_pspl(t0=36.0, u0=0.1, tE=20.0, cadence_min=60.0, event_id="syn")
    rob = runner.run_event(lc, _label("syn", MLClass.SINGLE_LENS), "train")["cuts"]["full"]["robust"]
    assert set(rob) == ROBUST_KEYS
    assert rob["computed"] and rob["converged"] and rob["usable"] and rob["robust_used"]
    assert abs(rob["tE"] / 20.0 - 1.0) < 0.05 and rob["at_bound"] is False and rob["chi2"] > 0
    assert not set(rob) & set(FEATURE_NAMES)                       # meta veri, öznitelik değil
    json.dumps(rob)


def test_row_records_forced_robust_failure(monkeypatch):
    from astrai.microlens import fit as fitmod
    monkeypatch.setattr(fitmod, "_robust", lambda d, start, grid: fitmod._failed(d.chi2_flat, d.n))
    lc = make_pspl(t0=36.0, u0=0.1, tE=20.0, cadence_min=60.0, event_id="syn")
    cut = runner.run_event(lc, _label("syn", MLClass.SINGLE_LENS), "train")["cuts"]["full"]
    rob = cut["robust"]
    assert rob["computed"] and not rob["converged"] and not rob["usable"] and rob["robust_used"] is False
    assert rob["tE"] is None and rob["chi2"] is not None              # sonlu olmayan → None (geçerli JSON)
    json.loads(json.dumps(rob, allow_nan=False))
    assert cut["feats"]["robust_log_tE"] == cut["feats"]["log_tE"]   # standart fite düşüldü
    assert cut["feats"]["dchi2_std_vs_robust"] == 0.0


def test_non_event_cut_skips_robust_and_features_are_identical():
    from astrai.microlens.features import extract, is_event
    from astrai.microlens.fit import fit_pspl, fit_pspl_robust
    lc = make_flat(cadence_min=60.0, event_id="flat")
    fit = fit_pspl(lc)
    assert not is_event(fit)                                           # ön koşul: olay yok
    cut = runner.run_event(lc, _label("flat", MLClass.SINGLE_LENS), "train")["cuts"]["full"]
    assert cut["robust"]["computed"] is False and cut["robust"]["robust_used"] is False
    # atlamasız (dayanıklı fit hesaplanmış) özniteliklerle birebir aynı
    assert cut["feats"] == extract(lc, fit, robust=fit_pspl_robust(lc, fit))


# --- Son dalga: --final yapısal ön kontrolü ---------------------------------------------------

FINAL_SPLITS = (("train", 30), ("dev", 8), ("test", 6))


def _final_main(tmp_path, monkeypatch, rows, target_rows=None, split="test"):
    log = tmp_path / "dev_log.md"
    monkeypatch.setattr(evaluate, "DEV_LOG", log)
    path, targets = _write_final_inputs(tmp_path, rows, target_rows)
    evaluate.main(["--rows", str(path), "--split", split, "--final", "--targets", str(targets)])
    return log, path, targets


def _refused(tmp_path, monkeypatch, rows, target_rows=None, split="test"):
    with pytest.raises(SystemExit) as e:
        _final_main(tmp_path, monkeypatch, rows, target_rows, split)
    assert e.value.code not in (0, None)
    assert "Ön kontrol başarısız" in str(e.value.code)
    assert not (tmp_path / "dev_log.md").exists()          # bakış harcanmadı: günlük satırı yok
    assert not (tmp_path / f"heavy_{split}_score.json").exists()
    return str(e.value.code)


def test_final_preflight_complete_passes_and_logs_provenance(tmp_path, monkeypatch, capsys):
    import hashlib
    log, path, targets = _final_main(tmp_path, monkeypatch, _heavy_rows(FINAL_SPLITS, feat_version=2))
    printed = json.loads(capsys.readouterr().out)
    assert printed["n"] == 18 and printed["n_errors"] == 0           # yalnız test satırları skorlandı
    line = [x for x in log.read_text(encoding="utf-8").splitlines() if "split=test" in x]
    assert len(line) == 1
    line = line[0]
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    tsha = hashlib.sha256(targets.read_bytes()).hexdigest()
    assert f"rows={path.as_posix()}:sha256={sha}" in line
    assert f"targets={targets.as_posix()}:sha256={tsha}" in line
    assert "feat_version=2" in line and "n_test=18" in line and "n_train=90" in line
    assert any(f"tree={t}" in line for t in ("clean", "dirty", "unknown")) and "git=" in line


def test_final_preflight_partial_split_refused(tmp_path, monkeypatch):
    rows = _heavy_rows(FINAL_SPLITS, feat_version=2)
    partial = [r for r in rows if not (r["split"] == "test" and r["event_id"].endswith("-5"))]
    msg = _refused(tmp_path, monkeypatch, partial, target_rows=rows)
    assert "test: 3 olay eksik" in msg


def test_final_preflight_incomplete_train_refused(tmp_path, monkeypatch):
    rows = _heavy_rows(FINAL_SPLITS, feat_version=2)
    partial = [r for r in rows if not (r["split"] == "train" and r["event_id"].endswith("-0"))]
    assert "train: 3 olay eksik" in _refused(tmp_path, monkeypatch, partial, target_rows=rows)


def test_final_preflight_mixed_version_refused(tmp_path, monkeypatch):
    rows = _heavy_rows(FINAL_SPLITS, feat_version=2)
    next(r for r in rows if r["split"] == "test")["feat_version"] = 1
    assert "öznitelik sürümleri [1, 2]" in _refused(tmp_path, monkeypatch, rows)


def test_final_preflight_old_version_file_refused(tmp_path, monkeypatch):
    rows = _heavy_rows(FINAL_SPLITS)            # feat_version alanı yok → sürüm 1 (eski v1 dosyası)
    assert "beklenen yalnız 2" in _refused(tmp_path, monkeypatch, rows)


def test_final_preflight_error_rows_refused(tmp_path, monkeypatch):
    rows = _heavy_rows(FINAL_SPLITS, feat_version=2)
    bad = next(r for r in rows if r["split"] == "test")
    bad.update(cuts={}, error="RuntimeError: boom")
    assert "test: 1 hatalı satır" in _refused(tmp_path, monkeypatch, rows)


def test_final_preflight_torn_line_refused(tmp_path, monkeypatch):
    log = tmp_path / "dev_log.md"
    monkeypatch.setattr(evaluate, "DEV_LOG", log)
    rows = _heavy_rows(FINAL_SPLITS, feat_version=2)
    path, targets = _write_final_inputs(tmp_path, rows)
    with open(path, "a", encoding="utf-8") as f:
        f.write('{"event_id": "yarim", "split": "te')             # yazımı süren son satır
    with pytest.raises(SystemExit) as e:
        evaluate.main(["--rows", str(path), "--split", "test", "--final", "--targets", str(targets)])
    assert "yırtık" in str(e.value.code) and not log.exists()


def test_final_preflight_missing_targets_refused(tmp_path, monkeypatch):
    log = tmp_path / "dev_log.md"
    monkeypatch.setattr(evaluate, "DEV_LOG", log)
    path, _ = _write_final_inputs(tmp_path, _heavy_rows(FINAL_SPLITS, feat_version=2))
    with pytest.raises(SystemExit) as e:
        evaluate.main(["--rows", str(path), "--split", "test", "--final",
                       "--targets", str(tmp_path / "yok.csv")])
    assert "Hedef tablosu okunamadı" in str(e.value.code) and not log.exists()


def test_preflight_reads_only_structural_fields(tmp_path):
    """Satırlarda etiket, grup ve kesit yokken de çalışır: yalnız event_id/split/error/feat_version."""
    rows = [{"event_id": f"e{i}", "split": s, "error": None, "feat_version": 2}
            for i, s in enumerate(["train"] * 4 + ["test"] * 3)]
    path = tmp_path / "r.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    targets = tmp_path / "t.csv"
    pd.DataFrame([{"event_id": r["event_id"], "split": r["split"]} for r in rows]).to_csv(targets, index=False)
    info = evaluate.preflight([path], "test", targets)
    assert info["counts"] == {"train": 4, "test": 3} and info["feat_version"] == 2


def test_preflight_duplicates_last_wins(tmp_path):
    """Yeniden denenen olay: önce hatalı, sonra başarılı satır → geçer (load_rows ile aynı kural)."""
    rows = [{"event_id": "a", "split": "train", "error": None, "feat_version": 2},
            {"event_id": "b", "split": "test", "error": "boom", "feat_version": 2},
            {"event_id": "b", "split": "test", "error": None, "feat_version": 2}]
    path = tmp_path / "r.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    targets = tmp_path / "t.csv"
    pd.DataFrame([{"event_id": "a", "split": "train"}, {"event_id": "b", "split": "test"}]).to_csv(
        targets, index=False)
    assert evaluate.preflight([path], "test", targets)["counts"] == {"train": 1, "test": 1}


def test_dev_split_without_final_needs_no_targets(tmp_path, capsys):
    path = tmp_path / "heavy.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in _heavy_rows()) + "\n", encoding="utf-8")
    evaluate.main(["--rows", str(path), "--split", "dev", "--targets", str(tmp_path / "yok.csv")])
    assert json.loads(capsys.readouterr().out)["n"] == 24


# --- Son dalga: model meta verisi ve row group duyarlılık aralığı -----------------------------

def test_model_out_meta_is_filled(tmp_path, capsys):
    path = tmp_path / "heavy.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in _heavy_rows(feat_version=2)) + "\n", encoding="utf-8")
    evaluate.main(["--rows", str(path), "--split", "dev", "--model-out", str(tmp_path / "m.joblib")])
    printed = json.loads(capsys.readouterr().out)
    meta = json.loads((tmp_path / "microlens_meta.json").read_text(encoding="utf-8"))
    from astrai.microlens.data import rgespit
    assert rgespit.REVISION in meta["data_revision"] and rgespit.REVISION_FP in meta["data_revision"]
    assert "feat_version=2" in meta["data_revision"] and "heavy.jsonl:" in meta["data_revision"]
    m = meta["metrics"]
    assert m["split"] == "dev" and m["feat_version"] == 2
    assert m["anomaly_recall"] == printed["anomaly_recall"] and m["n"] == printed["n"]


def test_rowgroup_ci_clusters_by_map():
    """Her olay kendi grubunda (event bootstrap'e eşdeğer) ama row group'lar homojen: row group
    aralığı daha geniş olmalı."""
    df = _clustered_rows(n_groups=20, per_group=10)
    df["group"] = [f"own-{i}" for i in range(len(df))]
    rg = {eid: eid.split("-")[0] for eid in df["event_id"]}          # g0..g19: homojen bloklar
    base = metrics.score(df)
    alt = metrics.rowgroup_ci(df, rg)
    assert alt["ci_method"] == "rowgroup" and alt["n_clusters"] == 20
    assert alt["n_mapped"] == 200 and alt["n_fallback"] == 0
    bl, bh = base["ci"]["anomaly_recall"]
    al, ah = alt["ci"]["anomaly_recall"]
    assert (ah - al) > 1.5 * (bh - bl)
    assert metrics.score(df) == base                    # ana aralık ve rastgele akış değişmedi


def test_rowgroup_ci_unmapped_rows_fall_back_to_group():
    df = _clustered_rows(n_groups=20, per_group=10)
    rg = {eid: "rg-" + eid.split("-")[0] for eid in df["event_id"] if not eid.startswith("g1")}
    alt = metrics.rowgroup_ci(df, rg)
    n_fb = sum(e.startswith("g1") for e in df["event_id"])
    assert alt["n_fallback"] == n_fb and alt["n_mapped"] == 200 - n_fb
    assert alt["n_clusters"] == 20                      # düşenler kendi grup anahtarıyla


def test_evaluate_rowgroup_map_option(tmp_path, capsys):
    rows = _heavy_rows(feat_version=2)
    path = tmp_path / "heavy.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    m = tmp_path / "rg.csv"
    pd.DataFrame([{"event_id": r["event_id"], "rowgroup": f"rg-{i // 2}"} for i, r in enumerate(rows)
                  if r["truth_cls"] != "variable_or_artifact"]).to_csv(m, index=False)
    evaluate.main(["--rows", str(path), "--split", "dev", "--rowgroup-map", str(m)])
    out = json.loads(capsys.readouterr().out)
    rc = out["rowgroup_ci"]
    assert rc["n_mapped"] == 16 and rc["n_fallback"] == 8
    assert set(rc["ci"]) == set(out["ci"])


def test_evaluate_rowgroup_map_unreadable_exits(tmp_path):
    path = tmp_path / "heavy.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in _heavy_rows()) + "\n", encoding="utf-8")
    bad = tmp_path / "rg.csv"
    bad.write_text("a,b\n1,2\n", encoding="utf-8")
    with pytest.raises(SystemExit) as e:
        evaluate.main(["--rows", str(path), "--split", "dev", "--rowgroup-map", str(bad)])
    assert "Row group eşlemesi okunamadı" in str(e.value.code)
