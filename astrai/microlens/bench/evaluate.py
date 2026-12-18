"""Ucuz geçiş: ağır JSONL'lerden model eğitir, kesit başına olasılık ve statü üretir, skorlar.

Model yalnız `train` bölümünün tam-kesit özniteliklerinden eğitilir (etiket = gerçek sınıf).
`--split test` ve `--split ext2018` yalnızca `--final` ile çalışır ve her çalıştırma
benchmark/microlens_dev_log.md'ye bir satır ekler.

Öznitelik sürümü: satırın `feat_version` alanı (yoksa 1). Bir koşudaki satırlar tek sürümde
olmalı (karışık sürüm reddedilir); öznitelik listesi sürüme göre seçilir
(features.FEATURE_NAMES_BY_VERSION). Eski v1 JSONL'leri böylece aynen yeniden skorlanır.

    python -m astrai.microlens.bench.evaluate --rows a.jsonl b.jsonl --split dev
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from astrai.microlens import classify
from astrai.microlens.bench.metrics import score
from astrai.microlens.classify import predict_proba, train
from astrai.microlens.features import FEATURE_NAMES_BY_VERSION
from astrai.microlens.fit import PSPLFit
from astrai.microlens.schema import MLClass
from astrai.microlens.vetting import decide_microlens

CUT_NAMES = ("full", "m5", "0", "p5")
FINAL_ONLY = ("test", "ext2018")
DEV_LOG = Path(__file__).resolve().parents[3] / "benchmark" / "microlens_dev_log.md"
LOG_HEADER = ("# Mikromercek kör benchmark günlüğü\n\n"
              "Test ve 2018 dış testi yalnızca `--final` ile koşar; her koşu aşağıya bir satır ekler.\n\n")
COLUMNS = ["event_id", "split", "truth_cls", "group", "status_full", "status_m5", "status_0", "status_p5",
           "probs_full", "t0_fit", "tE_fit", "delta_chi2", "runtime_s", "error"]


def load_rows(paths) -> list[dict]:
    """JSONL'leri okur; tekrarlanan event_id'de sonuncusu kalır. Yırtık satırlar atlanır."""
    by_id: dict[str, dict] = {}
    for p in paths:
        with open(p, encoding="utf-8") as f:
            for line in f:
                try:
                    row = json.loads(line)
                    by_id[row["event_id"]] = row
                except (ValueError, KeyError, TypeError):
                    continue
    return list(by_id.values())


def feature_version(rows: list[dict]) -> int:
    """Satırların öznitelik sürümü (`feat_version`, yoksa 1). Yalnız özniteliği olan satırlar
    sayılır (hatalı / kesitsiz satırların özniteliği yok). Karışık ya da bilinmeyen sürüm
    ValueError. Öznitelikli satır yoksa 1."""
    versions = {int(r.get("feat_version", 1)) for r in rows
                if any(c and "feats" in c for c in (r.get("cuts") or {}).values())}
    if len(versions) > 1:
        raise ValueError(f"Karışık öznitelik sürümleri {sorted(versions)}: bir koşudaki satırlar "
                         "tek sürümden olmalı (eski ve yeni ağır geçiş JSONL'leri birlikte verilemez).")
    v = versions.pop() if versions else 1
    if v not in FEATURE_NAMES_BY_VERSION:
        raise ValueError(f"Bilinmeyen öznitelik sürümü {v}; bilinen sürümler "
                         f"{sorted(FEATURE_NAMES_BY_VERSION)}.")
    return v


def _features(rows_cuts: list[dict], names: list[str]) -> pd.DataFrame:
    return pd.DataFrame([c["feats"] for c in rows_cuts])[names]


def train_model(rows: list[dict], seed: int = 0):
    """Yalnız split == "train", hatasız ve tam kesiti dolu satırlardan; öznitelik listesi
    satırların sürümünden."""
    tr = [r for r in rows if r.get("split") == "train" and r.get("error") is None
          and (r.get("cuts") or {}).get("full")]
    if not tr:
        raise ValueError("Eğitim için train bölümünden tam kesitli satır yok")
    names = FEATURE_NAMES_BY_VERSION[feature_version(tr)]
    X = _features([r["cuts"]["full"] for r in tr], names)
    return train(X, [MLClass(r["truth_cls"]) for r in tr], seed=seed, feature_names=names)


def decide_cut(cut: dict, probs: dict) -> dict:
    """Bir kesit kaydı + olasılıklar → decide_microlens çıktısı."""
    return decide_microlens(PSPLFit(**cut["fit"]), cut["feats"], probs)


def build_frame(rows: list[dict], model) -> pd.DataFrame:
    """Plan kolonlu tablo. Statüler `status_tr`; boş kesit ve hatalı satır için None.
    Öznitelik listesi satırların sürümünden (karışık sürüm ValueError)."""
    names = FEATURE_NAMES_BY_VERSION[feature_version(rows)]
    probs: dict[tuple[int, str], dict] = {}
    for name in CUT_NAMES:
        idx = [i for i, r in enumerate(rows)
               if r.get("error") is None and (r.get("cuts") or {}).get(name)]
        if idx:
            P = predict_proba(model, _features([rows[i]["cuts"][name] for i in idx], names))
            for i, (_, pr) in zip(idx, P.iterrows()):
                probs[(i, name)] = {MLClass(c): float(pr[c]) for c in P.columns}
    out = []
    for i, r in enumerate(rows):
        rec = {"event_id": r["event_id"], "split": r.get("split"), "truth_cls": r.get("truth_cls"),
               "group": r.get("group"),
               "runtime_s": r.get("runtime_s"), "error": r.get("error"), "probs_full": None,
               "t0_fit": None, "tE_fit": None, "delta_chi2": None}
        for name in CUT_NAMES:
            col = f"status_{name}"
            rec[col] = None
            if (i, name) in probs:
                d = decide_cut(r["cuts"][name], probs[(i, name)])
                rec[col] = d["status_tr"]
                if name == "full":
                    fit = PSPLFit(**r["cuts"]["full"]["fit"])
                    rec.update(probs_full=d["probs"], t0_fit=fit.t0, tE_fit=fit.tE,
                               delta_chi2=fit.delta_chi2)
        out.append(rec)
    return pd.DataFrame(out, columns=COLUMNS)


def _git_sha() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                              check=True, cwd=Path(__file__).resolve().parents[3]).stdout.strip()
    except Exception:  # noqa: BLE001
        return "unknown"


def append_dev_log(path: Path, split: str) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(LOG_HEADER, encoding="utf-8")
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")
    with open(path, "a", encoding="utf-8") as f:
        f.write(f"- {stamp} split={split} git={_git_sha()}\n")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="Ucuz geçiş: eğit, statü üret, skorla.")
    ap.add_argument("--rows", type=Path, nargs="+", required=True)
    ap.add_argument("--split", choices=["train", "dev", "test", "ext2018"], required=True)
    ap.add_argument("--final", action="store_true", help="test / ext2018 için zorunlu")
    ap.add_argument("--model-out", type=Path, default=None,
                    help="modeli joblib dosyası olarak yazar; yanına microlens_meta.json de yazılır")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    if a.split in FINAL_ONLY and not a.final:
        sys.exit(f"--split {a.split} yalnızca --final ile çalışır (son ölçüm; her koşu günlüğe yazılır).")
    if a.final:   # bakış, skor çökse bile iz bıraksın diye satırlar okunmadan önce yazılır
        append_dev_log(DEV_LOG, a.split)
    rows = load_rows(a.rows)
    try:   # yalnız kullanılan satırların sürüm alanı okunur (eğitim + skorlanan bölüm)
        feature_version([r for r in rows if r.get("split") in ("train", a.split)])
    except ValueError as e:
        sys.exit(str(e))
    model = train_model(rows, seed=a.seed)
    if a.model_out:
        classify.save(model, a.model_out)
    df = build_frame([r for r in rows if r.get("split") == a.split], model)
    result = score(df)
    text = json.dumps(result, ensure_ascii=False, indent=2)
    print(text)
    (a.rows[0].parent / f"{a.rows[0].stem}_{a.split}_score.json").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
