import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from astrai.microlens.classify import save, train
from astrai.microlens.features import FEATURE_NAMES, extract
from astrai.microlens.fit import fit_pspl
from astrai.microlens.schema import MLClass
from tests.microlens.synth_ml import make_pspl, make_variable

ROOT = Path(__file__).resolve().parents[2]
CAD = 60.0


def _curves():
    return [make_pspl(t0=36.0, u0=0.1, tE=20.0, cadence_min=12.1, seed=1, event_id="ev_single"),
            make_variable(period=3.0, amp_mag=0.3, cadence_min=12.1, seed=2, event_id="ev_var")]


@pytest.fixture(scope="module")
def parquet(tmp_path_factory):
    d = tmp_path_factory.mktemp("cli")
    frames = [pd.DataFrame({"event_id": lc.event_id, "t": lc.t, "mag": lc.mag,
                            "mag_err": lc.mag_err, "band": lc.band}) for lc in _curves()]
    p = d / "obs.parquet"
    pd.concat(frames).to_parquet(p)
    return p


@pytest.fixture(scope="module")
def model_path(tmp_path_factory):
    rng = np.random.default_rng(0)
    rows, y = [], []
    for i in range(30):
        s = int(rng.integers(1 << 30))
        lc = make_pspl(t0=rng.uniform(25, 45), u0=rng.uniform(0.05, 0.8), tE=rng.uniform(5, 30),
                       cadence_min=CAD, seed=s)
        rows.append(extract(lc, fit_pspl(lc))); y.append(MLClass.SINGLE_LENS)
        lc = make_variable(period=rng.uniform(1, 15), amp_mag=rng.uniform(0.1, 0.5),
                           cadence_min=CAD, seed=s)
        rows.append(extract(lc, fit_pspl(lc))); y.append(MLClass.VARIABLE_OR_ARTIFACT)
        # Üçüncü sınıf yalnızca modelin çok sınıflı olması için (xgboost 2 sınıfta num_class hatası
        # veriyor); etiket anlamsal değil, CLI testinde modelin doğruluğu aranmaz.
        lc = make_pspl(t0=rng.uniform(25, 45), u0=rng.uniform(0.01, 0.05), tE=rng.uniform(0.5, 3),
                       cadence_min=CAD, seed=s)
        rows.append(extract(lc, fit_pspl(lc))); y.append(MLClass.PLANETARY_ANOMALY)
    m = train(pd.DataFrame(rows, columns=FEATURE_NAMES), y, seed=0)
    p = tmp_path_factory.mktemp("model") / "m.joblib"
    save(m, p)
    return p


def _run(*args):
    return subprocess.run([sys.executable, "-X", "utf8", "-m", "astrai.microlens.cli", *map(str, args)],
                          capture_output=True, text=True, encoding="utf-8", cwd=ROOT)


def test_cli_json_on_synthetic(parquet, model_path):
    r = _run("--parquet", parquet, "--event", "ev_single", "--model", model_path, "--json")
    assert r.returncode == 0, r.stderr
    d = json.loads(r.stdout)
    assert d["status_code"] in {"no_event", "variable", "artifact_suspect", "single_lens",
                                "short_event", "anomaly"}
    assert d["fit"]["tE"] > 0 and abs(sum(d["probs"].values()) - 1) < 1e-6
    assert d["checks"] and isinstance(d["status"], str)


def test_cli_text(parquet, model_path):
    r = _run("--parquet", parquet, "--event", "ev_single", "--model", model_path)
    assert r.returncode == 0, r.stderr
    assert "Statü:" in r.stdout and "Kontrol tablosu" in r.stdout
    low = r.stdout.lower()
    assert "gezegen bulundu" not in low and "confirmed" not in low and "onaylı" not in low


def test_cli_errors(parquet, model_path, tmp_path):
    r = _run("--parquet", parquet, "--event", "yok", "--model", model_path)
    assert r.returncode == 3 and "Olay bulunamadı" in r.stderr
    r = _run("--parquet", tmp_path / "x.parquet", "--event", "a", "--model", model_path)
    assert r.returncode == 1 and "Dosya bulunamadı" in r.stderr
    r = _run("--parquet", parquet, "--event", "ev_single", "--model", tmp_path / "yok.joblib")
    assert r.returncode == 4 and "Model dosyası bulunamadı" in r.stderr


# --- UTF-8 olmayan konsol: Windows'ta yönlendirilmiş stdout cp1252 olur -----------------------

def _plain_env():
    """-X utf8 yok, PYTHONIOENCODING yok, UTF-8 kipi kapalı: Windows'ta borunun kodlaması cp1252."""
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONIOENCODING", "PYTHONUTF8")}
    env["PYTHONUTF8"] = "0"
    return env


HELP_MODULES = ["astrai.microlens.cli", "astrai.microlens.bench.evaluate", "astrai.microlens.bench.select",
                "astrai.microlens.bench.runner", "astrai.microlens.bench.rowgroups"]


@pytest.mark.parametrize("module", HELP_MODULES)
def test_help_without_utf8_mode(module):
    r = subprocess.run([sys.executable, "-m", module, "--help"], capture_output=True, env=_plain_env(),
                       cwd=ROOT)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
    assert r.stdout.decode("utf-8")          # UTF-8 yazıldı (Türkçe karakterler bozulmadan)


def test_cli_json_to_pipe_without_utf8_mode(parquet, model_path):
    r = subprocess.run([sys.executable, "-m", "astrai.microlens.cli", "--parquet", str(parquet),
                        "--event", "ev_single", "--model", str(model_path), "--json"],
                       capture_output=True, env=_plain_env(), cwd=ROOT)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
    d = json.loads(r.stdout.decode("utf-8"))
    assert d["status_tr"] and d["notice"].startswith("Ön eleme")
