"""Colab iş akışı: kod zip'i ve defterin geçerliliği."""
import ast
import json
import re
import zipfile
from pathlib import Path

from scripts import make_colab_zip

ROOT = Path(__file__).resolve().parents[2]
NOTEBOOK = ROOT / "notebooks" / "microlens_colab.ipynb"
EXCLUDED_TOP = (".git", ".superpowers", "data", "models", "live", "benchmark/results", "benchmark/cache",
                "benchmark/microlens_results", "node_modules", "web", "dist")


def test_zip_contents(tmp_path):
    out = tmp_path / "code.zip"
    size, n = make_colab_zip.build_zip(out)
    with zipfile.ZipFile(out) as z:
        names = z.namelist()
    assert size > 0 and n == len(names)
    for need in ("astrai/microlens/bench/runner.py", "astrai/microlens/bench/select.py",
                 "astrai/microlens/data/rgespit.py", "requirements.txt", "requirements-microlens.txt",
                 "benchmark/microlens_targets.csv"):
        assert need in names, need
    for n_ in names:
        assert not any(n_ == e or n_.startswith(e + "/") for e in EXCLUDED_TOP), n_
        assert "__pycache__" not in n_ and not n_.endswith(".pyc"), n_
    assert not any(n_.startswith("benchmark/") and n_ != "benchmark/microlens_targets.csv" for n_ in names)


def test_zip_imports_standalone(tmp_path):
    """Zip'ten çıkarılan kodla runner ve select içe aktarılabilir (repo dışı bir klasörde)."""
    import subprocess
    import sys
    out = tmp_path / "code.zip"
    make_colab_zip.build_zip(out)
    dest = tmp_path / "x"
    zipfile.ZipFile(out).extractall(dest)
    r = subprocess.run([sys.executable, "-I", "-c",
                        "import sys; sys.path.insert(0, '.'); "
                        "import astrai.microlens.bench.runner, astrai.microlens.bench.select"],
                       cwd=dest, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def _cells():
    nb = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    assert nb["nbformat"] == 4
    return nb["cells"]


def test_notebook_valid_and_ordered():
    cells = _cells()
    kinds = [c["cell_type"] for c in cells]
    assert kinds[0] == "markdown" and kinds[-1] == "markdown" and kinds[1:-1] == ["code"] * 8
    for c in cells:   # Python kısmı derlenir (Colab'a özgü ! ve % satırları atlanır)
        if c["cell_type"] == "code":
            py = "".join(ln if not ln.lstrip().startswith(("!", "%")) else ln[: len(ln) - len(ln.lstrip())] + "pass\n"
                         for ln in c["source"])
            ast.parse(py)
    try:
        import nbformat
    except ImportError:
        return
    nbformat.validate(nbformat.reads(NOTEBOOK.read_text(encoding="utf-8"), as_version=4))


def test_notebook_uses_real_runner_flags_and_trains_nothing():
    code = "\n".join("".join(c["source"]) for c in _cells() if c["cell_type"] == "code")
    runner_flags = set(re.findall(r"--[a-z0-9-]+", (ROOT / "astrai/microlens/bench/runner.py").read_text("utf-8")))
    select_flags = set(re.findall(r"--[a-z0-9-]+", (ROOT / "astrai/microlens/bench/select.py").read_text("utf-8")))
    used = set(re.findall(r"--[a-z0-9-]+", code))
    assert used <= runner_flags | select_flags, used - (runner_flags | select_flags)
    for banned in ("evaluate", "train(", "score(", "pip install -r requirements.txt"):
        assert banned not in code, banned
    assert "OPENBLAS_NUM_THREADS" in code and "microlens_v2.jsonl" in code


def _code():
    return "\n".join("".join(c["source"]) for c in _cells() if c["cell_type"] == "code")


def test_notebook_kernel_imports_no_numeric_stack_and_pins_nothing():
    code = _code()
    assert not re.search(r"^\s*(import|from)\s+(pandas|numpy|pyarrow|scipy|xgboost|sklearn)\b", code, re.M)
    pips = [ln for ln in code.splitlines() if "pip install" in ln]
    assert pips == ["!pip install -q -r requirements-microlens.txt"]
    assert not re.search(r"(numpy|scipy|xgboost|pandas|scikit-learn)==", code)


def test_notebook_atomic_backup_and_exit_code():
    code = _code()
    assert code.count("os.replace(") == 1 and "safe_copy(OUT, DRIVE_OUT)" in code
    assert "shutil.copy(OUT, DRIVE_OUT)" not in code                 # Drive'a doğrudan yazılmaz
    assert "HEAVY_RC" in code and "UYARI" in code


def test_notebook_output_is_v2_everywhere():
    """Tur 2: çıktı microlens_v2.jsonl (OUT, Drive yedeği, devam, özet, son not); eski v1 dosya adı
    (microlens_all.jsonl) defterin hiçbir hücresinde geçmez, Drive'daki v1 sonucu ezilmez."""
    cells = _cells()
    code = _code()
    text = "\n".join("".join(c["source"]) for c in cells)
    assert "microlens_all.jsonl" not in text
    assert "OUT = '/content/results/microlens_v2.jsonl'" in code
    assert "DRIVE_OUT = f'{DRIVE}/microlens_v2.jsonl'" in code
    assert "MyDrive/AstrAI_v2/microlens_v2.jsonl" in code                       # özetin son satırı
    assert "microlens_v2.jsonl" in "".join(cells[-1]["source"])                  # sonuç notu
