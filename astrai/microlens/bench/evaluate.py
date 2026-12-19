"""Ucuz geçiş: ağır JSONL'lerden model eğitir, kesit başına olasılık ve statü üretir, skorlar.

Model yalnız `train` bölümünün tam-kesit özniteliklerinden eğitilir (etiket = gerçek sınıf).
`--split test` ve `--split ext2018` yalnızca `--final` ile çalışır ve her çalıştırma
benchmark/microlens_dev_log.md'ye bir satır ekler.

`--final` önce yapısal bir ön kontrol yapar (`preflight`): satırlardan yalnız `event_id`, `split`,
`error` ve `feat_version` okunur (etiket ve öznitelik okunmaz); hedef tablosundan (`--targets`)
yalnız `event_id` ve `split`. Skorlanan bölümün ve train'in olay kümesi hedef tablosundakiyle
birebir aynı olmalı, hatalı ve yırtık satır olmamalı, tüm satırlar güncel öznitelik sürümünde
(features.FEATURE_VERSION) olmalı. Kontrol geçmezse sıfırdan farklı çıkış kodu ve Türkçe ileti;
günlüğe satır yazılmaz (bakış harcanmaz). Geçerse günlük satırı satır dosyalarının yolu ve
sha256'sı, hedef tablosunun sha256'sı, git HEAD ve izlenen dosyalarda değişiklik olup olmadığıyla
(tree=clean/dirty) yazılır, sonra skorlanır.

`--rowgroup-map` (isteğe bağlı; bkz. bench/rowgroups.py): olay → üst kaynak row group vekili
eşlemesiyle aynı oranlar için ek bir küme bootstrap aralığı (`rowgroup_ci`). Eşlemede olmayan
olaylar (yanlış pozitifler) kendi `group` anahtarıyla kümelenir.

Öznitelik sürümü: satırın `feat_version` alanı (yoksa 1). Bir koşudaki satırlar tek sürümde
olmalı (karışık sürüm reddedilir); öznitelik listesi sürüme göre seçilir
(features.FEATURE_NAMES_BY_VERSION). Eski v1 JSONL'leri böylece aynen yeniden skorlanır.

    python -m astrai.microlens.bench.evaluate --rows a.jsonl b.jsonl --split dev
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from astrai.microlens import classify
from astrai.microlens.bench.metrics import rowgroup_ci, score
from astrai.microlens.classify import predict_proba, train
from astrai.microlens.console import utf8_console
from astrai.microlens.features import FEATURE_NAMES_BY_VERSION, FEATURE_VERSION
from astrai.microlens.fit import PSPLFit
from astrai.microlens.schema import MLClass
from astrai.microlens.vetting import decide_microlens

CUT_NAMES = ("full", "m5", "0", "p5")
FINAL_ONLY = ("test", "ext2018")
REPO = Path(__file__).resolve().parents[3]
DEV_LOG = REPO / "benchmark" / "microlens_dev_log.md"
# Sınıf başına 5000 olaylık v2 benchmark'ının hedef tablosu (train 8918 / dev 2997 / test 3085).
DEFAULT_TARGETS = REPO / "benchmark" / "microlens_targets_v2.csv"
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


def _git(*args: str) -> str | None:
    try:
        return subprocess.run(["git", *args], capture_output=True, text=True, check=True,
                              cwd=REPO).stdout
    except Exception:  # noqa: BLE001
        return None


def _git_sha() -> str:
    out = _git("rev-parse", "--short", "HEAD")
    return out.strip() if out else "unknown"


def _git_tree_state() -> str:
    """İzlenen dosyalarda kaydedilmemiş değişiklik var mı: "clean" / "dirty" / "unknown".
    İzlenmeyen dosyalar (sonuç JSONL'leri vb.) sayılmaz."""
    out = _git("status", "--porcelain", "--untracked-files=no")
    if out is None:
        return "unknown"
    return "clean" if not out.strip() else "dirty"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def append_dev_log(path: Path, split: str, extra: str | None = None) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(LOG_HEADER, encoding="utf-8")
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")
    tail = f" {extra}" if extra else ""
    with open(path, "a", encoding="utf-8") as f:
        f.write(f"- {stamp} split={split} git={_git_sha()}{tail}\n")


class PreflightError(ValueError):
    """--final öncesi yapısal ön kontrol başarısız."""


def _scan_rows(paths) -> tuple[dict[str, dict], int, list[tuple[Path, str]]]:
    """Ön kontrol taraması: satır başına yalnız event_id, split, error, feat_version tutulur
    (tekrarlanan event_id'de sonuncusu, load_rows ile aynı). Dönüş: (event_id → alanlar,
    yırtık satır sayısı, [(yol, sha256)]). sha256 aynı okumada, ham baytlardan hesaplanır."""
    by_id: dict[str, dict] = {}
    torn = 0
    hashes = []
    for p in paths:
        p = Path(p)
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for raw in f:
                h.update(raw)
                if not raw.strip():
                    continue
                try:
                    row = json.loads(raw)
                    by_id[str(row["event_id"])] = {"split": row.get("split"), "error": row.get("error"),
                                                   "feat_version": int(row.get("feat_version", 1))}
                except (ValueError, KeyError, TypeError, AttributeError):
                    torn += 1
        hashes.append((p, h.hexdigest()))
    return by_id, torn, hashes


def preflight(paths, split: str, targets: Path, feat_version: int = FEATURE_VERSION) -> dict:
    """--final için yapısal ön kontrol; etiket ve öznitelik okunmaz.

    Satırlardan yalnız event_id / split / error / feat_version, hedef tablosundan yalnız
    event_id / split okunur. Skorlanan bölüm ve train için: olay kümesi hedef tablosundaki o
    bölümün kümesine birebir eşit (eksik ya da fazla yok), hatalı satır 0, tüm satırlar
    `feat_version` sürümünde (alan yoksa 1). Dosyada yırtık satır olmamalı. ext2018 hedef
    tablosunda olmadığı için onda küme karşılaştırması yerine "boş değil" aranır.
    Sorun varsa hepsini sayan bir PreflightError; yoksa özet sözlüğü."""
    try:
        by_id, torn, hashes = _scan_rows(paths)
    except OSError as e:
        raise PreflightError(f"Satır dosyası okunamadı: {e}") from e
    targets = Path(targets)
    try:
        t = pd.read_csv(targets, usecols=["event_id", "split"], dtype=str)
        t_hash = _sha256(targets)
    except (OSError, ValueError) as e:
        raise PreflightError(f"Hedef tablosu okunamadı ({targets}): {e}") from e
    problems = []
    if torn:
        problems.append(f"{torn} yırtık ya da ayrıştırılamayan satır (yazım sürüyor olabilir)")
    counts = {}
    for s in ["train"] + ([split] if split != "train" else []):
        ids = {eid for eid, r in by_id.items() if r["split"] == s}
        counts[s] = len(ids)
        if s == "ext2018":
            if not ids:
                problems.append("ext2018: satır yok")
        else:
            expected = set(t.loc[t["split"] == s, "event_id"])
            if not expected:
                problems.append(f"{s}: hedef tablosunda bu bölümde olay yok")
            missing, extra = expected - ids, ids - expected
            if missing:
                problems.append(f"{s}: {len(missing)} olay eksik ({len(ids & expected)}/{len(expected)} "
                                "hedef olayı var)")
            if extra:
                problems.append(f"{s}: hedef tablosunda bu bölümde olmayan {len(extra)} satır")
        n_err = sum(by_id[eid]["error"] is not None for eid in ids)
        if n_err:
            problems.append(f"{s}: {n_err} hatalı satır")
        versions = sorted({by_id[eid]["feat_version"] for eid in ids})
        if ids and versions != [feat_version]:
            problems.append(f"{s}: öznitelik sürümleri {versions}, beklenen yalnız {feat_version}")
    if problems:
        raise PreflightError("; ".join(problems))
    return {"counts": counts, "rows": hashes, "targets": (targets, t_hash), "feat_version": feat_version}


def _final_log_extra(info: dict, tree: str) -> str:
    rows = " ".join(f"rows={p.as_posix()}:sha256={h}" for p, h in info["rows"])
    tp, th = info["targets"]
    counts = " ".join(f"n_{k}={v}" for k, v in info["counts"].items())
    return (f"tree={tree} feat_version={info['feat_version']} {counts} {rows} "
            f"targets={tp.as_posix()}:sha256={th}")


def load_rowgroup_map(path: Path) -> dict[str, str]:
    """CSV (event_id, rowgroup) → sözlük. Boş ya da kolonsuz dosya ValueError."""
    m = pd.read_csv(path, usecols=["event_id", "rowgroup"], dtype=str)
    if m.empty:
        raise ValueError(f"Row group eşlemesi boş: {path}")
    return dict(zip(m["event_id"], m["rowgroup"]))


def main(argv=None) -> None:
    utf8_console()
    ap = argparse.ArgumentParser(description="Ucuz geçiş: eğit, statü üret, skorla.")
    ap.add_argument("--rows", type=Path, nargs="+", required=True)
    ap.add_argument("--split", choices=["train", "dev", "test", "ext2018"], required=True)
    ap.add_argument("--final", action="store_true", help="test / ext2018 için zorunlu")
    ap.add_argument("--targets", type=Path, default=DEFAULT_TARGETS,
                    help="--final ön kontrolünün beklenen olay kümeleri (yalnız event_id, split "
                         "okunur; varsayılan: benchmark/microlens_targets_v2.csv)")
    ap.add_argument("--rowgroup-map", type=Path, default=None,
                    help="isteğe bağlı event_id,rowgroup CSV'si (bench/rowgroups.py); verilirse "
                         "row group vekiline göre ek bir küme bootstrap aralığı (rowgroup_ci)")
    ap.add_argument("--model-out", type=Path, default=None,
                    help="modeli joblib dosyası olarak yazar; yanına microlens_meta.json de yazılır")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    if a.split in FINAL_ONLY and not a.final:
        sys.exit(f"--split {a.split} yalnızca --final ile çalışır (son ölçüm; her koşu günlüğe yazılır).")
    rg_map = None
    if a.rowgroup_map:
        try:
            rg_map = load_rowgroup_map(a.rowgroup_map)
        except (OSError, ValueError) as e:
            sys.exit(f"Row group eşlemesi okunamadı ({a.rowgroup_map}): {e}")
    if a.final:
        try:
            info = preflight(a.rows, a.split, a.targets)
        except PreflightError as e:
            sys.exit(f"Ön kontrol başarısız; skorlanmadı, günlüğe yazılmadı: {e}")
        tree = _git_tree_state()   # günlüğe yazmadan önce: yazmak izlenen günlüğü değiştirir
        # bakış, skor çökse bile iz bıraksın diye satırlar skorlanmadan önce yazılır
        append_dev_log(DEV_LOG, a.split, _final_log_extra(info, tree))
    rows = load_rows(a.rows)
    try:   # yalnız kullanılan satırların sürüm alanı okunur (eğitim + skorlanan bölüm)
        version = feature_version([r for r in rows if r.get("split") in ("train", a.split)])
    except ValueError as e:
        sys.exit(str(e))
    model = train_model(rows, seed=a.seed)
    df = build_frame([r for r in rows if r.get("split") == a.split], model)
    result = score(df)
    if rg_map is not None:
        result["rowgroup_ci"] = rowgroup_ci(df, rg_map, seed=a.seed)
    if a.model_out:
        _save_model(model, a.model_out, a.rows, a.split, version, result)
    text = json.dumps(result, ensure_ascii=False, indent=2)
    print(text)
    (a.rows[0].parent / f"{a.rows[0].stem}_{a.split}_score.json").write_text(text, encoding="utf-8")


def _save_model(model, path: Path, rows_paths, split: str, version: int, result: dict) -> None:
    """Model + meta: veri revizyonu (RGES-PIT ML / FP revizyonları, satır dosyalarının sha256'sı),
    öznitelik sürümü ve modelin skorlandığı bölümün ölçütleri."""
    from astrai.microlens.data import rgespit
    rows = ",".join(f"{Path(p).name}:{_sha256(Path(p))}" for p in rows_paths)
    revision = (f"rgespit_ml={rgespit.REVISION} rgespit_fp={rgespit.REVISION_FP} "
                f"feat_version={version} rows={rows}")
    keys = ("n", "n_errors", "n_empty", "anomaly_recall", "planetary_recall", "single_false_anomaly",
            "variable_catch", "early_anomaly_rate", "ece", "ci", "ci_method", "n_groups")
    metrics = {"split": split, "feat_version": version, "git": _git_sha(),
               **{k: result.get(k) for k in keys}}
    classify.save(model, path, data_revision=revision, metrics=metrics)


if __name__ == "__main__":
    main()
