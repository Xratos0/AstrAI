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
    assert set(row) == {"event_id", "split", "truth_cls", "group", "cuts", "runtime_s", "error"}
    assert row["error"] is None and row["truth_cls"] == "single_lens" and row["group"] == "g"
    assert set(row["cuts"]) == set(CUT_KEYS)
    for k in CUT_KEYS:
        assert row["cuts"][k] is not None, k
        assert set(row["cuts"][k]) == {"fit", "feats"}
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


def _heavy_rows():
    rng = np.random.default_rng(0)
    rows = []
    for cls, base in (("single_lens", 1.0), ("planetary_anomaly", 5.0), ("variable_or_artifact", 25.0)):
        for split, n in (("train", 30), ("dev", 8)):
            for i in range(n):
                feats = dict(chi2_dof=base + rng.normal(0, 0.3))
                cut = _cut_rec(feats["chi2_dof"])
                rows.append({"event_id": f"{cls}-{split}-{i}", "split": split, "truth_cls": cls,
                             "group": f"g-{cls}-{split}-{i}", "cuts": {"full": cut, "m5": cut, "0": cut, "p5": cut}
                             if split == "dev" else {"full": cut},
                             "runtime_s": 1.0 + i, "error": None})
    return rows


def test_evaluate_main_end_to_end(tmp_path, monkeypatch, capsys):
    path = tmp_path / "heavy.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in _heavy_rows()) + "\n", encoding="utf-8")
    log = tmp_path / "dev_log.md"
    monkeypatch.setattr(evaluate, "DEV_LOG", log)

    with pytest.raises(SystemExit) as e:                  # --final yok: reddedilir, günlük yazılmaz
        evaluate.main(["--rows", str(path), "--split", "test"])
    assert e.value.code not in (0, None) and not log.exists()

    model_out = tmp_path / "m.joblib"
    evaluate.main(["--rows", str(path), "--split", "dev", "--final", "--model-out", str(model_out)])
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
    path = tmp_path / "heavy.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in _heavy_rows()) + "\n", encoding="utf-8")
    log = tmp_path / "dev_log.md"
    monkeypatch.setattr(evaluate, "DEV_LOG", log)

    def boom(*a, **k):
        raise RuntimeError("skor çöktü")

    monkeypatch.setattr(evaluate, "score", boom)
    with pytest.raises(RuntimeError):
        evaluate.main(["--rows", str(path), "--split", "dev", "--final"])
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
