"""benchmark.rows.row_to_inputs: benchmark satırı -> decide()/vetting_checks() girdisi."""
import json
from pathlib import Path

from benchmark.rows import row_to_inputs

ROOT = Path(__file__).resolve().parent.parent


def test_row_to_inputs_untested_maps_to_status_prefix():
    transit, ml = row_to_inputs({"detected": True, "period_days": 5.0, "odd_even_verdict": "UNTESTED"})
    assert transit["odd_even_status"].startswith("TEST EDİLEMEDİ")
    assert ml == {"planet_prob": None, "estimated_radius_earth": None}


def test_row_to_inputs_no_detection_has_no_ml():
    assert row_to_inputs({"detected": False})[1] is None


def _canon(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True)


def test_row_to_inputs_reproduces_golden_inputs():
    """Veri kaynaklı her golden satırın transit/ml girdisi row_to_inputs ile aynen yeniden üretilir."""
    with open(ROOT / "tests" / "golden" / "vetting_golden.jsonl", encoding="utf-8") as f:
        golden = [json.loads(line) for line in f if line.strip()]
    golden = [g for g in golden if not g["src"].startswith("ozel")]
    produced = []
    for path in sorted((ROOT / "benchmark" / "rapor" / "data").glob("*.jsonl")):
        with open(path, encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                row = json.loads(line)
                produced.append((f"{path.name}#{row.get('kepid')}", *row_to_inputs(row)))
    assert len(produced) == len(golden)
    for (src, transit, ml), g in zip(produced, golden):
        assert src == g["src"]
        assert _canon(transit) == _canon(g["transit"]), src
        assert _canon(ml) == _canon(g["ml"]), src


def test_legacy_untested_prefix_matches_transit_checks():
    from astrai.core import legacy
    from astrai.transit.checks import UNTESTED
    assert legacy._UNTESTED == UNTESTED
