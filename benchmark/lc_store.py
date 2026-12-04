"""Akış modu: ham MAST indirmesini hemen siler; yalnızca dev yarısı sıkıştırılmış dizi olarak önbelleğe alınır."""
import gc
import os
import shutil
import tempfile
import time
import warnings
from pathlib import Path

import lightkurve as lk
import numpy as np
from astropy.utils.masked import Masked

from transit_analyzer import fetch_light_curves

CACHE_VERSION = 1
RMTREE_RETRIES = 5
RMTREE_WAIT = 0.2


def _arr(x, dtype, n):
    """Quantity/Masked/maskeli diziyi düz ndarray'e çevirir; maskeli değerler NaN olur. None -> NaN dizisi."""
    if x is None:
        return np.full(n, np.nan, dtype=dtype)
    x = getattr(x, "value", x)
    mask = None
    if isinstance(x, Masked):
        mask = np.asarray(x.mask)
        x = x.unmasked
    elif np.ma.isMaskedArray(x):
        mask = np.ma.getmaskarray(x)
        x = x.data
    out = np.array(getattr(x, "value", x), dtype=dtype)
    if mask is not None and mask.any():
        out[mask] = np.nan
    return out


def _column(seg, name, n):
    try:
        return _arr(seg[name], np.float32, n)
    except Exception:
        return np.full(n, np.nan, dtype=np.float32)


def _pack(segments, mission):
    """Segmentleri düz dizilere indirger (önbellek biçimi). Taze ve önbellekli yol aynı biçimden geçer."""
    times, fluxes, errs, cols, rows, ids = [], [], [], [], [], []
    for i, seg in enumerate(segments):
        t = _arr(seg.time, np.float64, 0)
        n = t.size
        times.append(t)
        fluxes.append(_arr(seg.flux, np.float32, n))
        errs.append(_arr(getattr(seg, "flux_err", None), np.float32, n))
        cols.append(_column(seg, "centroid_col", n))
        rows.append(_column(seg, "centroid_row", n))
        ids.append(np.full(n, i, dtype=np.int16))
    cat = lambda parts, dt: np.concatenate(parts).astype(dt) if parts else np.empty(0, dt)
    return dict(
        time=cat(times, np.float64), flux=cat(fluxes, np.float32), flux_err=cat(errs, np.float32),
        centroid_col=cat(cols, np.float32), centroid_row=cat(rows, np.float32),
        segment=cat(ids, np.int16), mission=np.array(mission),
    )


def _unpack(data):
    segments = []
    for sid in np.unique(data["segment"]):
        m = data["segment"] == sid
        lc = lk.LightCurve(time=data["time"][m], flux=data["flux"][m].astype(np.float64),
                           flux_err=data["flux_err"][m].astype(np.float64))
        lc["centroid_col"] = data["centroid_col"][m].astype(np.float64)
        lc["centroid_row"] = data["centroid_row"][m].astype(np.float64)
        segments.append(lc)
    return segments, str(data["mission"])


def _save(path: Path, data):
    fd, tmp = tempfile.mkstemp(suffix=".tmp", prefix=path.stem + "_", dir=path.parent)
    os.close(fd)
    try:
        with open(tmp, "wb") as fh:
            np.savez_compressed(fh, **data)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def _load(path: Path):
    with np.load(path, allow_pickle=False) as z:
        return {k: z[k] for k in z.files}


def _remove_tree(path):
    """Ham indirme klasörünü siler; Windows'ta açık tutamaçlar için yeniden dener, olmazsa uyarır."""
    err = None
    for attempt in range(RMTREE_RETRIES):
        try:
            shutil.rmtree(path)
            return
        except FileNotFoundError:
            return
        except OSError as e:
            err = e
            gc.collect()
            time.sleep(RMTREE_WAIT)
    warnings.warn(f"Ham indirme klasörü silinemedi, elle silin: {path} ({err})")


def get_segments(kepid: int, cache_dir: Path | None):
    """(segmentler, misyon). Önbellek varsa oradan; yoksa geçici klasöre indirir ve klasörü her durumda siler.

    Her iki yol da aynı normalleştirilmiş (dizilerden yeniden kurulmuş) segmentleri döndürür.
    """
    path = None
    if cache_dir is not None:
        cache_dir = Path(cache_dir)
        path = cache_dir / f"KIC{kepid}_v{CACHE_VERSION}.npz"
        if path.exists():
            return _unpack(_load(path))
    tmp = tempfile.mkdtemp()
    try:
        segments, mission = fetch_light_curves(f"KIC {kepid}", download_dir=tmp)
        data = _pack(segments, mission)
        if path is not None:
            cache_dir.mkdir(parents=True, exist_ok=True)
            _save(path, data)
        # önbellek yazıldıktan sonra yeniden yüklenmiş biçimle birebir aynı olsun
        return _unpack(data)
    finally:
        _remove_tree(tmp)
