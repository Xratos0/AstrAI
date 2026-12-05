"""benchmark.report: saf, ağsız; el yapımı 6 satır."""
import pandas as pd

from benchmark import metrics, report

NAN = float("nan")


def _targets():
    return pd.DataFrame({
        "kepid": list(range(1, 11)),
        "kepoi_name": [f"K{i}.01" for i in range(1, 11)],
        "koi_disposition": ["CONFIRMED", "CONFIRMED", "CONFIRMED", "FALSE POSITIVE",
                            "FALSE POSITIVE", "CONFIRMED",
                            "FALSE POSITIVE", "CONFIRMED", "CONFIRMED", "CONFIRMED"],
        "koi_period": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0],
        "koi_depth": [1000.0] * 10, "koi_duration": [2.0] * 10,
        "koi_prad": [2.0] * 10, "koi_ror": [0.1] * 10, "koi_impact": [0.3] * 10,
        "koi_fpflag_ss": [0, 0, 0, 1, 0, 0, 0, 0, 0, 0], "koi_fpflag_co": [0, 0, 0, 0, 1, 0, 0, 0, 0, 0],
        "koi_fpflag_nt": [0] * 10, "koi_fpflag_ec": [0] * 10,
        "other_koi_periods": [""] * 10,
    })


def _row(kepid, truth, status, detected, period=None, **kw):
    r = {"kepid": kepid, "truth_class": truth, "status": status, "detected": detected,
         "period_days": period, "depth_ppm": 1000.0, "rp_rs": 0.1, "rp_earth": 2.2,
         "duration_hours": 2.0, "impact_b": 0.3, "ml_prob_physical": None,
         "ml_prob_legacy": None, "additional_periods": [], "star_is_fallback": False,
         "runtime_s": 10.0, "error": None}
    r.update(kw)
    return r


def _results():
    return pd.DataFrame([
        _row(1, "CONFIRMED", "KUVVETLİ ADAY", True, 1.0, ml_prob_physical=80.0, ml_prob_legacy=70.0),
        _row(2, "CONFIRMED", "ADAY", True, 7.7, ml_prob_physical=60.0, ml_prob_legacy=55.0),
        _row(3, "CONFIRMED", "SAHTE POZİTİF", True, 3.0, ml_prob_physical=20.0, ml_prob_legacy=30.0),
        _row(4, "FALSE POSITIVE", "SAHTE POZİTİF", True, 4.0, ml_prob_physical=10.0, ml_prob_legacy=40.0),
        _row(5, "FALSE POSITIVE", "SİNYAL YOK", False, None),
        _row(6, "CONFIRMED", None, False, None, error="ağ hatası"),
        _row(7, "FALSE POSITIVE", "ADAY", True, 7.0),
        _row(8, "CONFIRMED", "SAHTE POZİTİF ŞÜPHESİ", True, 8.0),
        _row(9, "CONFIRMED", "SİNYAL YOK", False, None),
        _row(10, "CONFIRMED", "ADAY", True, None),
    ])


def test_report_files_and_honesty(tmp_path):
    t, r = _targets(), _results()
    m = metrics.score(r, t)
    path = report.write_report(m, r, t, tmp_path, "Test Raporu")
    assert path == tmp_path / "rapor.md"
    for name in ("period_accuracy.png", "radius_error.png", "confusion.png", "roc.png"):
        assert (tmp_path / name).stat().st_size > 0
    text = path.read_text(encoding="utf-8")
    assert "K2.01" in text  # yanlış periyot
    assert "K3.01" in text  # gezegene SAHTE POZİTİF
    assert "K6.01" in text  # hata satırı
    assert "K7.01" in text  # kaçırılan sahte pozitif
    assert "K8.01" in text  # şüphe işaretli gezegen
    assert "K9.01" in text  # tespit edilmeyen CONFIRMED
    assert "K10.01" in text  # periyot "none"
    assert "onaylandı" not in text.lower()
    assert "# Test Raporu" in text


def test_report_shows_confidence_intervals_when_given(tmp_path):
    t, r = _targets(), _results()
    m = metrics.score(r, t)
    ci = {"fp_caught_rate": (0.25, 0.75), "period_match_rate": None}
    text = report.write_report(m, r, t, tmp_path, "CI", ci=ci).read_text(encoding="utf-8")
    line = next(l for l in text.splitlines() if l.startswith("| Sahte pozitif yakalama oranı"))
    assert "[%25.0, %75.0]" in line
    assert "%95 güven aralığı" in text


def test_report_prints_provenance_under_title(tmp_path):
    t, r = _targets(), _results()
    text = report.write_report(metrics.score(r, t), r, t, tmp_path, "Başlık",
                               provenance="Tek koşu; kod abc123").read_text(encoding="utf-8")
    lines = text.splitlines()
    assert lines[0] == "# Başlık"
    assert "Tek koşu; kod abc123" in "\n".join(lines[1:4])


def test_report_comparison_table_with_main_as_last_column(tmp_path):
    t, r = _targets(), _results()
    other = r.copy()
    other.loc[other.kepid == 4, "status"] = "ADAY"  # FP yakalama düşer
    text = report.write_report(metrics.score(r, t), r, t, tmp_path, "Karşılaştırma",
                               compare=[("Dev tur 0", other)], main_label="Bu rapor").read_text(encoding="utf-8")
    head = next(l for l in text.splitlines() if l.startswith("| Metrik | Dev tur 0"))
    assert head.rstrip().endswith("| Bu rapor |")
    for label in ("Tespit oranı", "Periyot eşleşme", "Sahte pozitif yakalama", "Gezegene yanlış SAHTE POZİTİF",
                  "ŞÜPHESİ"):
        assert any(label in l and l.count("|") == 4 for l in text.splitlines())
    fp_line = next(l for l in text.splitlines() if l.startswith("| Sahte pozitif yakalama") and l.count("|") == 4)
    cells = [c.strip() for c in fp_line.strip("|").split("|")]
    assert cells[1] != cells[2]


def test_report_without_compare_has_no_comparison_table(tmp_path):
    t, r = _targets(), _results()
    text = report.write_report(metrics.score(r, t), r, t, tmp_path, "X").read_text(encoding="utf-8")
    assert "Dev tur" not in text and "Karşılaştırma" not in text


def test_auc_rows_and_roc_are_captioned_as_detected_only(tmp_path):
    t, r = _targets(), _results()
    text = report.write_report(metrics.score(r, t), r, t, tmp_path, "X").read_text(encoding="utf-8")
    n_det = int(report._merge(r, t)["detected"].sum())
    assert f"yalnız tespit edilen hedefler, n={n_det}" in next(l for l in text.splitlines() if l.startswith("| ML AUC (fiziksel"))
    assert f"yalnız tespit edilen hedefler, n={n_det}" in next(l for l in text.splitlines() if l.startswith("![ROC"))


def test_wrong_period_that_is_other_koi_of_same_star_is_named(tmp_path):
    t, r = _targets(), _results()
    t.loc[t.kepid == 2, "other_koi_periods"] = "7.7;30.0"  # K2.01 bulunan 7.7 g: aynı yıldızın başka KOI'si
    text = report.write_report(metrics.score(r, t), r, t, tmp_path, "X").read_text(encoding="utf-8")
    line = next(l for l in text.splitlines() if l.startswith("- `K2.01`"))
    assert "başka KOI" in line and "7.7" in line
    # başka KOI olmayan yanlış periyot sade kalır
    t2 = _targets()
    text2 = report.write_report(metrics.score(r, t2), r, t2, tmp_path, "X").read_text(encoding="utf-8")
    assert "başka KOI" not in next(l for l in text2.splitlines() if l.startswith("- `K2.01`"))


def test_limitations_mention_per_star_target_choice(tmp_path):
    t, r = _targets(), _results()
    text = report.write_report(metrics.score(r, t), r, t, tmp_path, "X").read_text(encoding="utf-8")
    assert "CANDIDATE" in text.split("## Sınırlamalar")[1]


def test_cli_accepts_provenance_and_repeatable_compare(tmp_path):
    import json
    t, r = _targets(), _results()
    tp = tmp_path / "t.csv"
    t.to_csv(tp, index=False)
    paths = []
    for name in ("a", "b", "main"):
        p = tmp_path / f"{name}.jsonl"
        p.write_text("\n".join(json.dumps(x, default=str) for x in r.to_dict("records")), encoding="utf-8")
        paths.append(p)
    out = tmp_path / "out"
    rc = report.main(["--results", str(paths[2]), "--targets", str(tp), "--out", str(out), "--title", "T",
                      "--provenance", "P-yazısı", "--compare", f"Tur A={paths[0]}", "--compare", f"Tur B={paths[1]}"])
    assert rc == 0
    text = (out / "rapor.md").read_text(encoding="utf-8")
    assert "P-yazısı" in text and "| Metrik | Tur A | Tur B |" in text
