"""Colab için kod zip'i: python scripts/make_colab_zip.py [--out dist/astrai_v2_code.zip]

Yalnızca ağır geçişin ihtiyacı olan dosyalar girer: astrai/ paketi, gereksinim dosyaları ve
benchmark/microlens_targets.csv. Veri, model, günlük ve derleme klasörleri girmez."""
from __future__ import annotations

import argparse
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INCLUDE_DIRS = ("astrai",)
INCLUDE_FILES = ("requirements.txt", "requirements-microlens.txt", "benchmark/microlens_targets.csv")
# Üst düzey data/, models/, live/, benchmark/results/ vb. zaten izin listesinde yok; burası
# paket içine sızabilecek artıkları ayıklar (astrai/microlens/data/ kod klasörüdür, girer).
SKIP_PARTS = {"__pycache__", ".git", "node_modules", ".pytest_cache"}
SKIP_SUFFIXES = (".pyc", ".pyo")


def _wanted(rel: Path) -> bool:
    return not (set(rel.parts) & SKIP_PARTS) and rel.suffix not in SKIP_SUFFIXES


def collect(root: Path = ROOT) -> list[Path]:
    """Zip'e girecek dosyaların kökten göreli yolları (sıralı)."""
    found: list[Path] = []
    for d in INCLUDE_DIRS:
        found += [p.relative_to(root) for p in sorted((root / d).rglob("*")) if p.is_file()]
    found += [Path(f) for f in INCLUDE_FILES]
    return [p for p in found if _wanted(p)]


def build_zip(out: Path, root: Path = ROOT) -> tuple[int, int]:
    """Zip'i yazar; (bayt, dosya sayısı) döndürür. Eksik gerekli dosya FileNotFoundError."""
    files = collect(root)
    missing = [str(p) for p in files if not (root / p).is_file()]
    if missing:
        raise FileNotFoundError(f"zip için dosya yok: {missing}")
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files:
            z.write(root / p, p.as_posix())
    return out.stat().st_size, len(files)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="Colab kod zip'ini yazar.")
    ap.add_argument("--out", type=Path, default=ROOT / "dist" / "astrai_v2_code.zip")
    a = ap.parse_args(argv)
    size, n = build_zip(a.out)
    print(f"{a.out}: {size / 1024:.0f} KB, {n} dosya")


if __name__ == "__main__":
    main()
