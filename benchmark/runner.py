"""Kör ölçüt çalıştırıcısı: hedef başına bir JSONL satırı, devam edebilir."""
import argparse
import json
import os
import tempfile
import time
from pathlib import Path

import numpy as np
import pandas as pd

import vetting
from benchmark.lc_store import get_segments
from catalog_engine import get_stellar_parameters
from ml_validator import evaluate_exoplanet_signal
from transit_analyzer import (analyze_segments, diff_image_verdict, difference_image_test, load_tpf_cubes,
                              remove_dir)

DEV_CACHE_DIR = Path(__file__).resolve().parent / "cache"
TARGETS_CSV = Path(__file__).resolve().parent / "targets.csv"

FIELDS = ["kepid", "kepoi_name", "split", "truth_class", "detected", "status", "period_days", "depth_ppm",
          "rp_rs", "rp_earth", "duration_hours", "impact_b", "impact_b_err", "inclination_deg", "snr",
          "ml_prob_physical", "ml_prob_legacy", "odd_even_verdict", "secondary_verdict", "centroid_status",
          "additional_periods", "star_is_fallback", "runtime_s", "error",
          # tur 1+: sonraki turların çevrimdışı puanlanabilmesi için (eski satırlarda yok; metrics bağımlı değil)
          "t0", "a_rs", "a_rs_prior", "centroid_offset_arcsec", "centroid_z", "centroid_method", "n_transits",
          "ses_mes", "centroid_error"]
DIFFIMG_CACHE_VERSION = 2  # v1: tur 1'in hatalı (pul merkezine sapan) algoritması; yok sayılır
DIFFIMG_RAW_KEYS = ("offset_arcsec", "z", "quarters_used")


def _clean(v):
    """JSON'a uygun hale getirir: numpy -> python, NaN/inf -> None."""
    if isinstance(v, (list, tuple, np.ndarray)):
        return [_clean(x) for x in v]
    if isinstance(v, (np.bool_, bool)):
        return bool(v)
    if isinstance(v, (np.integer, int)):
        return int(v)
    if isinstance(v, (np.floating, float)):
        v = float(v)
        return v if np.isfinite(v) else None
    return v


def _num(d, key, scale=1.0):
    v = d.get(key)
    if v is None:
        return None
    try:
        v = float(v) * scale
    except (TypeError, ValueError):
        return None
    return v if np.isfinite(v) else None


def _read_json(path: Path) -> dict:
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_json_atomic(path: Path, data: dict) -> None:
    fd, tmp = tempfile.mkstemp(suffix=".tmp", prefix=path.stem + "_", dir=path.parent)
    os.close(fd)
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def _centroid_provider(kepid: int, mission: str, cache_dir: Path | None):
    """Fark görüntüsü sağlayıcısı. dev (cache_dir verilmiş): ölçüm efemerise göre JSON'da önbelleklenir.

    Önbellekte yalnızca ham ölçüm (offset_arcsec, z, quarters_used) durur; status her okumada
    diff_image_verdict ile hesaplanır, eşik değişince önbellek bayatlamaz.
    Iskada piksel küpleri geçici klasöre iner, ölçülür ve klasör silinir; küpler asla kalıcı diske yazılmaz.
    İndirme hatası önbelleğe yazılmaz (istisna analyze_segments'e çıkar, orada centroid_error olarak kaydedilir).
    """
    path = Path(cache_dir) / f"KIC{kepid}_diffimg_v{DIFFIMG_CACHE_VERSION}.json" if cache_dir is not None else None

    def provider(period, t0, duration):
        key = str((round(float(period), 5), round(float(t0), 3), round(float(duration), 3)))
        cache = _read_json(path) if path is not None and path.exists() else {}
        raw = cache.get(key)
        if not isinstance(raw, dict) or any(k not in raw for k in DIFFIMG_RAW_KEYS):
            tmp = tempfile.mkdtemp(prefix="astrai_tpf_")
            try:
                cubes = load_tpf_cubes(f"KIC {kepid}", mission, download_dir=tmp)
                res = difference_image_test(cubes, period, t0, duration, mission)
            finally:
                remove_dir(tmp)
            raw = {k: _clean(res.get(k)) for k in DIFFIMG_RAW_KEYS}
            if path is not None:
                path.parent.mkdir(parents=True, exist_ok=True)
                cache = _read_json(path) if path.exists() else {}
                cache[key] = raw
                _write_json_atomic(path, cache)
        return {"status": diff_image_verdict(raw["offset_arcsec"], raw["z"], raw["quarters_used"], mission),
                **raw, "method": "difference_image"}

    return provider


def run_target(row: pd.Series, cache_dir: Path | None) -> dict:
    t0 = time.time()
    kepid = int(row["kepid"])
    out = {k: None for k in FIELDS}
    out.update(kepid=kepid, kepoi_name=row.get("kepoi_name"), split=row.get("split"),
               truth_class=row.get("koi_disposition"), detected=False, additional_periods=[])
    try:
        segments, mission = get_segments(kepid, cache_dir)
        target = f"KIC {kepid}"
        stellar = get_stellar_parameters(target, blind=True)
        out["star_is_fallback"] = stellar.get("is_fallback")
        transit = analyze_segments(segments, mission, target, stellar, fast=True,
                                   centroid_provider=_centroid_provider(kepid, mission, cache_dir))
        detected = bool(transit.get("detected"))
        out["detected"] = detected
        out["snr"] = _num(transit, "snr")
        ml = None
        if detected:
            ml_phys = evaluate_exoplanet_signal(transit, stellar, model="physical")
            ml_leg = evaluate_exoplanet_signal(transit, stellar, model="legacy")
            ml = ml_phys
            out["ml_prob_physical"] = _num(ml_phys, "planet_prob")
            out["ml_prob_legacy"] = _num(ml_leg, "planet_prob")
            out["rp_earth"] = _num(ml_phys, "estimated_radius_earth")
            out.update(
                period_days=_num(transit, "period_days"),
                depth_ppm=_num(transit, "transit_depth_percent", 1e4),
                rp_rs=_num(transit, "rp_rs_ratio"),
                duration_hours=_num(transit, "transit_duration_hours"),
                impact_b=_num(transit, "impact_param_b"),
                impact_b_err=transit.get("impact_param_b_err"),
                inclination_deg=_num(transit, "inclination_deg"),
                odd_even_verdict=transit.get("odd_even_verdict"),
                secondary_verdict=transit.get("secondary_verdict"),
                centroid_status=transit.get("centroid_status"),
                t0=_num(transit, "t0"),
                a_rs=_num(transit, "a_rs"),
                a_rs_prior=_num(transit, "a_rs_prior"),
                centroid_offset_arcsec=_num(transit, "centroid_offset_arcsec"),
                centroid_z=_num(transit, "centroid_z"),
                centroid_method=transit.get("centroid_method"),
                ses_mes=_num(transit, "ses_mes"),
                n_transits=transit.get("n_transits"),
                centroid_error=transit.get("centroid_error"),
                additional_periods=[v for v in (_num(s, "period_days") for s in (transit.get("additional_signals") or []))
                                    if v is not None],
            )
        out["status"] = vetting.decide(transit, ml, known_planets=None)["status"]
    except KeyboardInterrupt:
        raise
    except Exception as e:
        out.update({k: None for k in FIELDS if k not in ("kepid", "kepoi_name", "split", "truth_class")})
        out.update(detected=False, additional_periods=[], error=f"{type(e).__name__}: {e}"[:300])
    out["runtime_s"] = round(time.time() - t0, 1)
    return {k: _clean(out[k]) for k in FIELDS}


def _prune_results(path: Path) -> set:
    """Dosyayı atomik olarak yeniden yazar: yalnızca geçerli JSON ve error=None satırlar kalır.
    Yırtık ve hatalı satırlar düşer (hatalı hedefler yeniden denenir). Tamamlanmış kepid kümesini döndürür."""
    if not path.exists():
        return set()
    kept, done = [], set()
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                row = json.loads(line)
                kid = int(row["kepid"])
            except (ValueError, KeyError, TypeError):
                continue
            if not isinstance(row, dict) or row.get("error") is not None or kid in done:
                continue
            done.add(kid)
            kept.append(json.dumps(row, ensure_ascii=False) + "\n")
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.writelines(kept)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    return done


def _append_row(out_jsonl: Path, res: dict, n: int, total: int) -> None:
    line = json.dumps(res, ensure_ascii=False) + "\n"
    with open(out_jsonl, "a", encoding="utf-8") as f:
        f.write(line)
        f.flush()
        os.fsync(f.fileno())
    print(f"[{n}/{total}] KIC {res['kepid']} detected={res.get('detected')} "
          f"status={str(res.get('status')).encode('ascii', 'replace').decode()} "
          f"err={res.get('error') is not None} {res.get('runtime_s')}s", flush=True)


def run_benchmark(targets_csv: Path, split: str, out_jsonl: Path, limit: int | None = None,
                  workers: int = 1, target_fn=None) -> None:
    """workers > 1: hedefler ayrı süreçlerde paralel işlenir (MCMC/BLS CPU-bağımlı; lightkurve'ün stdout
    değiş tokuşu iş parçacığı güvenli değil). Satırlar bitiş sırasıyla, yalnızca ana süreçten yazılır.
    target_fn: süreçler arası taşınabilir (modül düzeyinde) hedef fonksiyonu; varsayılan run_target."""
    target_fn = target_fn or run_target
    df = pd.read_csv(targets_csv)
    df = df[df["split"] == split]
    if df.empty:
        raise SystemExit(f"Bu bölümde hedef yok: {split} ({targets_csv})")
    if limit is not None:
        df = df.head(limit)
    cache_dir = DEV_CACHE_DIR if split == "dev" else None
    out_jsonl = Path(out_jsonl)
    out_jsonl.parent.mkdir(parents=True, exist_ok=True)
    done = _prune_results(out_jsonl)
    total = len(df)
    todo = [row for _, row in df.iterrows() if int(row["kepid"]) not in done]
    n = total - len(todo)

    if workers <= 1:
        for row in todo:
            n += 1
            _append_row(out_jsonl, target_fn(row, cache_dir), n, total)
        return

    from concurrent.futures import ProcessPoolExecutor, as_completed
    with ProcessPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(target_fn, row, cache_dir): row for row in todo}
        try:
            for fut in as_completed(futs):
                row = futs[fut]
                try:
                    res = fut.result()
                except Exception as e:  # işçi süreç çöktü: hata satırı yaz, sonraki çalıştırmada yeniden denenir
                    res = {"kepid": int(row["kepid"]), "kepoi_name": row.get("kepoi_name"), "detected": None,
                           "status": None, "runtime_s": None, "error": f"işçi süreç hatası: {e!r}"}
                n += 1
                _append_row(out_jsonl, res, n, total)
        except KeyboardInterrupt:
            ex.shutdown(wait=False, cancel_futures=True)
            raise


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", required=True, choices=["dev", "test", "test2"])
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--targets", type=Path, default=TARGETS_CSV)
    ap.add_argument("--workers", type=int, default=1, help="paralel hedef sayısı (ayrı süreçler)")
    a = ap.parse_args()
    run_benchmark(a.targets, a.split, a.out, a.limit, workers=a.workers)


if __name__ == "__main__":
    main()
