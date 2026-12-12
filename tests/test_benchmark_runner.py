"""benchmark.runner: devam edebilen kör çalıştırıcı (tüm alt çağrılar sahte, ağsız)."""
import json

import numpy as np
import pandas as pd
import pytest

from benchmark import runner

KEYS = ["kepid", "kepoi_name", "split", "truth_class", "detected", "status", "period_days", "depth_ppm",
        "rp_rs", "rp_earth", "duration_hours", "impact_b", "impact_b_err", "inclination_deg", "snr",
        "ml_prob_physical", "ml_prob_legacy", "odd_even_verdict", "secondary_verdict", "centroid_status",
        "additional_periods", "star_is_fallback", "runtime_s", "error",
        "t0", "a_rs", "a_rs_prior", "centroid_offset_arcsec", "centroid_z", "centroid_method", "n_transits", "ses_mes",
        "centroid_error"]


def _csv(tmp_path, split="dev", n=3):
    df = pd.DataFrame({
        "kepid": [100 + i for i in range(n)], "kepoi_name": [f"K0000{i}.01" for i in range(n)],
        "koi_disposition": ["CONFIRMED"] * n, "split": [split] * n,
    })
    p = tmp_path / "targets.csv"
    df.to_csv(p, index=False)
    return p


@pytest.fixture
def calls(monkeypatch):
    rec = {"cache_dirs": [], "stellar": [], "decide": [], "kepids": [], "providers": []}

    def get_segments(kepid, cache_dir):
        rec["kepids"].append(kepid)
        rec["cache_dirs"].append(cache_dir)
        return ["seg"], "Kepler"

    def get_stellar(name, blind=False):
        rec["stellar"].append((name, blind))
        return {"is_fallback": False, "radius_srad": 1.0}

    def analyze(segments, mission, target, stellar, fast=False, output_dir=None, tpf=None, centroid_provider=None):
        rec["providers"].append(centroid_provider)
        return {"detected": True, "period_days": np.float64(2.5), "transit_depth_percent": np.float64(0.1),
                "rp_rs_ratio": 0.03, "transit_duration_hours": 2.0, "impact_param_b": 0.3,
                "impact_param_b_err": [0.1, 0.2], "inclination_deg": 88.0, "snr": 20.0,
                "odd_even_verdict": "OK", "secondary_verdict": "OK", "centroid_status": "OK",
                "additional_signals": [{"period_days": 7.1}], "t0": np.float64(131.51234),
                "a_rs": 9.1, "a_rs_prior": 8.7, "centroid_offset_arcsec": 7.9, "centroid_z": 31.0,
                "centroid_method": "difference_image", "n_transits": 120, "ses_mes": np.float64(0.09),
                "centroid_error": "RuntimeError('MAST yok')"}

    def ml(transit, stellar, output_dir=None, model="physical"):
        return {"planet_prob": 80.0 if model == "physical" else 70.0, "estimated_radius_earth": 3.3}

    def decide(transit, ml_res, known_planets=None):
        rec["decide"].append(known_planets)
        return {"status": "ADAY", "reasons": [], "matched_planet": None}

    monkeypatch.setattr(runner, "get_segments", get_segments)
    monkeypatch.setattr(runner, "get_stellar_parameters", get_stellar)
    monkeypatch.setattr(runner, "analyze_segments", analyze)
    monkeypatch.setattr(runner, "evaluate_exoplanet_signal", ml)
    monkeypatch.setattr(runner.vetting, "decide", decide)
    return rec


def _lines(p):
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines()]


def test_row_schema_and_json_safe(tmp_path, calls):
    out = tmp_path / "o.jsonl"
    runner.run_benchmark(_csv(tmp_path, n=1), "dev", out)
    (row,) = _lines(out)
    assert list(row) == KEYS
    assert row["depth_ppm"] == pytest.approx(1000.0)
    assert row["additional_periods"] == [7.1]
    assert row["ml_prob_physical"] == 80.0 and row["ml_prob_legacy"] == 70.0
    assert row["rp_earth"] == 3.3 and row["error"] is None and row["status"] == "ADAY"
    assert row["t0"] == pytest.approx(131.51234) and row["a_rs"] == 9.1 and row["a_rs_prior"] == 8.7
    assert row["centroid_offset_arcsec"] == 7.9 and row["centroid_z"] == 31.0
    assert row["centroid_method"] == "difference_image" and row["n_transits"] == 120
    assert row["ses_mes"] == pytest.approx(0.09)
    assert row["centroid_error"] == "RuntimeError('MAST yok')"  # sağlayıcı istisnası görünür


def test_resume_skips_done_targets(tmp_path, calls):
    out = tmp_path / "o.jsonl"
    csv = _csv(tmp_path)
    out.write_text(json.dumps({"kepid": 100}) + "\n" + '{"kepid": 101, "tor', encoding="utf-8")
    runner.run_benchmark(csv, "dev", out)
    assert calls["kepids"] == [101, 102]  # 100 atlandi; yirtik satir tamamlanmis sayilmaz


def test_error_target_recorded_and_run_continues(tmp_path, calls, monkeypatch):
    orig = runner.get_segments

    def flaky(kepid, cache_dir):
        if kepid == 101:
            raise RuntimeError("indirme coktu")
        return orig(kepid, cache_dir)

    monkeypatch.setattr(runner, "get_segments", flaky)
    out = tmp_path / "o.jsonl"
    runner.run_benchmark(_csv(tmp_path), "dev", out)
    rows = _lines(out)
    assert len(rows) == 3
    assert rows[1]["error"] and rows[1]["detected"] is False and rows[1]["period_days"] is None
    assert rows[0]["error"] is None and rows[2]["error"] is None


def test_interrupted_target_writes_no_partial_line(tmp_path, calls, monkeypatch):
    orig = runner.get_segments

    def intr(kepid, cache_dir):
        if kepid == 101:
            raise KeyboardInterrupt
        return orig(kepid, cache_dir)

    monkeypatch.setattr(runner, "get_segments", intr)
    out = tmp_path / "o.jsonl"
    with pytest.raises(KeyboardInterrupt):
        runner.run_benchmark(_csv(tmp_path), "dev", out)
    text = out.read_text(encoding="utf-8")
    assert text.endswith("\n")
    rows = [json.loads(l) for l in text.splitlines()]
    assert [r["kepid"] for r in rows] == [100]


def test_blind_mode_used(tmp_path, calls):
    runner.run_benchmark(_csv(tmp_path, n=1), "dev", tmp_path / "o.jsonl")
    assert calls["stellar"] == [("KIC 100", True)]
    assert calls["decide"] == [None]


def test_test_split_uses_no_cache(tmp_path, calls):
    runner.run_benchmark(_csv(tmp_path, split="test", n=2), "test", tmp_path / "o.jsonl")
    assert calls["cache_dirs"] == [None, None]


def test_dev_split_uses_cache_dir(tmp_path, calls):
    runner.run_benchmark(_csv(tmp_path, n=1), "dev", tmp_path / "o.jsonl")
    assert calls["cache_dirs"][0] == runner.DEV_CACHE_DIR


def test_no_signal_row(tmp_path, calls, monkeypatch):
    monkeypatch.setattr(runner, "analyze_segments", lambda *a, **k: {
        "detected": False, "detection_status": "yok", "snr": 2.0, "best_candidate_period_days": None})
    monkeypatch.setattr(runner.vetting, "decide",
                        lambda t, m, known_planets=None: {"status": "SİNYAL YOK", "reasons": [], "matched_planet": None})
    out = tmp_path / "o.jsonl"
    runner.run_benchmark(_csv(tmp_path, n=1), "dev", out)
    (row,) = _lines(out)
    assert row["detected"] is False and row["status"] == "SİNYAL YOK"
    assert row["ml_prob_physical"] is None and row["rp_earth"] is None and row["additional_periods"] == []


def test_error_row_is_retried_single_row(tmp_path, calls):
    out = tmp_path / "o.jsonl"
    out.write_text(json.dumps({"kepid": 100, "error": "RuntimeError: x"}) + "\n"
                   + json.dumps({"kepid": 101, "error": None}) + "\n", encoding="utf-8")
    runner.run_benchmark(_csv(tmp_path, n=2), "dev", out)
    assert calls["kepids"] == [100]
    rows = _lines(out)
    assert sorted(r["kepid"] for r in rows) == [100, 101]
    assert [r for r in rows if r["kepid"] == 100][0]["error"] is None


def test_torn_line_removed(tmp_path, calls):
    out = tmp_path / "o.jsonl"
    out.write_text(json.dumps({"kepid": 100, "error": None}) + "\n" + '{"kepid": 101, "tor', encoding="utf-8")
    runner.run_benchmark(_csv(tmp_path, n=2), "dev", out)
    rows = _lines(out)  # her satir gecerli JSON
    assert [r["kepid"] for r in rows] == [100, 101]


def test_interrupt_then_resume_no_duplicates(tmp_path, calls, monkeypatch):
    orig = runner.get_segments
    state = {"boom": True}

    def intr(kepid, cache_dir):
        if kepid == 101 and state["boom"]:
            raise KeyboardInterrupt
        return orig(kepid, cache_dir)

    monkeypatch.setattr(runner, "get_segments", intr)
    out = tmp_path / "o.jsonl"
    csv = _csv(tmp_path)
    with pytest.raises(KeyboardInterrupt):
        runner.run_benchmark(csv, "dev", out)
    state["boom"] = False
    runner.run_benchmark(csv, "dev", out)
    assert [r["kepid"] for r in _lines(out)] == [100, 101, 102]


def test_additional_periods_filters_none(tmp_path, calls, monkeypatch):
    base = runner.analyze_segments(None, None, None, None)
    base["additional_signals"] = [{"period_days": None}, {"period_days": float("nan")},
                                  {"period_days": np.float64(7.1)}, {}]
    monkeypatch.setattr(runner, "analyze_segments", lambda *a, **k: base)
    out = tmp_path / "o.jsonl"
    runner.run_benchmark(_csv(tmp_path, n=1), "dev", out)
    assert _lines(out)[0]["additional_periods"] == [7.1]


# ---------- fark görüntüsü sağlayıcısı ve önbelleği ----------

def test_run_target_passes_centroid_provider(tmp_path, calls):
    runner.run_benchmark(_csv(tmp_path, n=1), "dev", tmp_path / "o.jsonl")
    assert callable(calls["providers"][0])


@pytest.fixture
def diffimg(monkeypatch):
    rec = {"loads": [], "dirs": [], "measures": 0}

    def load(target, mission, download_dir=None, max_seasons=4):
        rec["loads"].append((target, mission))
        rec["dirs"].append(download_dir)
        assert download_dir is not None and __import__("os").path.isdir(download_dir)
        return ["cube"]

    def test(cubes, period, t0, duration, mission):
        rec["measures"] += 1
        return {"status": "TEMİZ (ofset 0.3\")", "offset_arcsec": 0.3, "z": 1.2, "quarters_used": 4,
                "method": "difference_image"}

    monkeypatch.setattr(runner, "load_tpf_cubes", load)
    monkeypatch.setattr(runner, "difference_image_test", test)
    return rec


def test_diffimg_cache_hit_skips_download(tmp_path, diffimg):
    prov = runner._centroid_provider(100, "Kepler", tmp_path)
    a = prov(2.5000012, 131.51234, 0.08333)
    b = prov(2.5000049, 131.5121, 0.0832)  # aynı yuvarlanmış efemeris
    assert a == b and a["offset_arcsec"] == 0.3 and a["status"].startswith("TEMİZ")
    assert diffimg["loads"] == [("KIC 100", "Kepler")]
    assert (tmp_path / "KIC100_diffimg_v2.json").exists()
    # yeni koşu (yeni sağlayıcı) da önbellekten okur
    runner._centroid_provider(100, "Kepler", tmp_path)(2.5000012, 131.51234, 0.08333)
    assert len(diffimg["loads"]) == 1
    # farklı efemeris -> yeni ölçüm, aynı dosyaya eklenir
    prov(5.0, 131.5, 0.1)
    assert len(diffimg["loads"]) == 2
    data = json.loads((tmp_path / "KIC100_diffimg_v2.json").read_text(encoding="utf-8"))
    assert len(data) == 2
    # önbellekte yalnızca ham ölçüm; karar (status) okuma anında hesaplanır
    assert all(set(v) == {"offset_arcsec", "z", "quarters_used"} for v in data.values())
    # küplerin indiği geçici dizin silindi
    assert not any(__import__("os").path.exists(d) for d in diffimg["dirs"])


def test_diffimg_no_cache_on_test_split(tmp_path, diffimg, monkeypatch):
    monkeypatch.chdir(tmp_path)
    prov = runner._centroid_provider(100, "Kepler", None)
    prov(2.5, 131.5, 0.08)
    prov(2.5, 131.5, 0.08)
    assert len(diffimg["loads"]) == 2
    assert list(tmp_path.iterdir()) == []


def test_diffimg_download_failure_not_cached(tmp_path, diffimg, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("MAST yok")

    monkeypatch.setattr(runner, "load_tpf_cubes", boom)
    prov = runner._centroid_provider(100, "Kepler", tmp_path)
    with pytest.raises(RuntimeError):
        prov(2.5, 131.5, 0.08)
    assert not (tmp_path / "KIC100_diffimg_v2.json").exists()


def test_diffimg_status_computed_from_raw_cache(tmp_path, diffimg):
    key = str((2.5, 131.5, 0.08))
    (tmp_path / "KIC100_diffimg_v2.json").write_text(json.dumps({
        key: {"offset_arcsec": 3.0, "z": 12.0, "quarters_used": 4}}), encoding="utf-8")
    res = runner._centroid_provider(100, "Kepler", tmp_path)(2.5, 131.5, 0.08)
    assert diffimg["loads"] == []  # isabet: indirme yok
    assert res["status"].startswith("ŞÜPHELİ")  # 3.0" > 1.5", z > 5 — eşikten yeniden hesaplandı
    assert res["offset_arcsec"] == 3.0 and res["z"] == 12.0 and res["method"] == "difference_image"


def test_diffimg_v1_cache_ignored(tmp_path, diffimg):
    key = str((2.5, 131.5, 0.08))
    (tmp_path / "KIC100_diffimg_v1.json").write_text(json.dumps({
        key: {"status": "ŞÜPHELİ (eski)", "offset_arcsec": 9.0, "z": 50.0, "quarters_used": 4}}), encoding="utf-8")
    res = runner._centroid_provider(100, "Kepler", tmp_path)(2.5, 131.5, 0.08)
    assert len(diffimg["loads"]) == 1  # v1 (hatalı algoritma) okunmadı
    assert res["offset_arcsec"] == 0.3


def test_parallel_workers_write_each_target_once(tmp_path):
    import bench_fake
    out = tmp_path / "r.jsonl"
    runner.run_benchmark(_csv(tmp_path, n=6), "dev", out, workers=3, target_fn=bench_fake.fake_run_target)
    rows = _lines(out)
    assert sorted(r["kepid"] for r in rows) == [100, 101, 102, 103, 104, 105]
    assert len({r["pid"] for r in rows}) >= 2  # gerçekten ayrı süreçlerde çalıştı
    assert all(r["cache_dir"] == str(runner.DEV_CACHE_DIR) for r in rows)


def test_parallel_resume_skips_done_targets(tmp_path):
    import bench_fake
    out = tmp_path / "r.jsonl"
    out.write_text(json.dumps({"kepid": 100, "error": None}) + "\n", encoding="utf-8")
    runner.run_benchmark(_csv(tmp_path, n=4), "dev", out, workers=2, target_fn=bench_fake.fake_run_target)
    assert sorted(r["kepid"] for r in _lines(out)) == [100, 101, 102, 103]


def test_runner_empty_split_exits(tmp_path):
    csv = _csv(tmp_path, split="test")  # targets.csv benzeri: test2 satırı yok
    out = tmp_path / "o.jsonl"
    with pytest.raises(SystemExit) as ei:
        runner.run_benchmark(csv, "test2", out, target_fn=lambda row, cache_dir: {})
    assert str(ei.value) == f"Bu bölümde hedef yok: test2 ({csv})"
    assert not out.exists()


def test_runner_accepts_test2_choice(monkeypatch, tmp_path):
    seen = {}
    monkeypatch.setattr(runner, "run_benchmark", lambda *a, **k: seen.update(split=a[1]))
    monkeypatch.setattr("sys.argv", ["runner", "--split", "test2", "--out", str(tmp_path / "o.jsonl")])
    runner.main()
    assert seen["split"] == "test2"
