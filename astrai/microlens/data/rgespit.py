"""RGES-PIT veri adaptörü.

Kolon adları, birimler ve etiket eşlemesi docs/microlens-data-schema.md'de
belgelenmiştir. Tüm okumalar sabit commit hash'leriyle yapılır. Tam gözlem
tablosu (174 GB) asla indirilmez: yalnızca seçilen olayların row group'ları ve
yalnızca gerekli kolonlar okunur.
"""
from __future__ import annotations

import json
import logging
import os
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
from huggingface_hub import HfApi, HfFileSystem, hf_hub_download

from astrai.microlens.schema import MLClass, MLLabel, MLLightCurve, class_from_lens

log = logging.getLogger(__name__)

REPO_ML = "RGES-PIT/MachineLearning"
REPO_FP = "RGES-PIT/FalsePositives"
REVISION = "a338d5bab441b5caf551d2fea9469aadfdc81ec1"
REVISION_FP = "d0354dcc2f9ed498e6eb62341e894614fac286e1"

OBS_FILE = "RMDC26_ML_Data_obs.parquet"
META_FILE = "RMDC26_ML_Data_meta.parquet"
EPOCH_FILE = "RMDC26_ML_Data_epoch.parquet"
FP_META_FILE = "meta.parquet"

TIME_OFFSET = 2450000.0  # iç zaman = (H/B)JD − 2450000
AB_ZP_UJY = 23.9  # mag_AB = 23.9 − 2.5·log10(akı / μJy)
_MAG_ERR_K = 2.5 / np.log(10.0)

COLUMN_MAP: dict = {
    "obs": {"event_key": "event_id", "epoch_key": "epoch_id", "band": "filt",
            "flux": "flux_uJy", "flux_err": "flux_err_uJy", "saturated": "saturation_flag"},
    "epoch": {"epoch_key": "epoch_id", "time": "bjd"},
    "meta": {"event_key": "event_id", "event_id": "name", "label": "sim_label",
             "t0": "t0lens1", "u0": "u0lens1", "tE": "tE_helio", "rho": "rho",
             "q": "Planet_q", "s": "Planet_s", "anomaly_chi2": "ObsGroup_0_chi2",
             "out_of_season": "is_out_of_season", "source_binary": "Source_Is_Binary",
             "weight": "final_weight"},
    "fp_obs": {"event_id": "name", "time": "JD", "mag": "mag", "mag_err": "mag_error",
               "band": "filter"},
    "fp_meta": {"event_id": "name", "label": "vartype"},
}

# Nominal sınıf. İki mercekli etiketlerde gerçek sınıfı class_from_lens(2, q)
# belirler. Bu revizyonda tüm q < 0.03 olduğundan sonuç PLANETARY_ANOMALY'dir.
LABEL_MAP: dict[str, MLClass] = {
    "RMDC26_1S1L_ML": MLClass.SINGLE_LENS,
    "RMDC26_1S2L_ML": MLClass.PLANETARY_ANOMALY,
    "RMDC26_2S2L_ML": MLClass.PLANETARY_ANOMALY,
}
N_LENSES: dict[str, int] = {"RMDC26_1S1L_ML": 1, "RMDC26_1S2L_ML": 2, "RMDC26_2S2L_ML": 2}

# FalsePositives: meta'daki vartype → eğri dosyası.
FP_FILES: dict[str, str] = {
    "fl": "fl.parquet", "cv_dn": "cv.parquet", "ell": "ell.parquet",
    "dsct": "dsct.parquet", "ecl": "ecl.parquet", "rrlyrae": "rrlyr.parquet",
    "lpv": "lpv.parquet", "t2cep": "t2cep.parquet", "hb": "hb.parquet",
    "cep": "cep.parquet",
}

# Seçim izin listesi (bkz. şema belgesi, "load_subset seçim izin listesi").
ANOMALY_CHI2_MIN = 160.0
EXCLUDE_BINARY_SOURCE = True

# true_flux_uJy yer gerçeğidir ve asla okunmaz.
OBS_COLUMNS = ["event_id", "epoch_id", "filt", "flux_uJy", "flux_err_uJy", "saturation_flag"]
META_COLUMNS = ["name", "event_id", "sim_label", "t0lens1", "u0lens1", "tE_helio", "rho",
                "Planet_q", "Planet_s", "ObsGroup_0_chi2", "is_out_of_season",
                "Source_Is_Binary", "final_weight"]
FP_COLUMNS = ["name", "JD", "mag", "mag_error", "filter"]

FETCH_WORKERS = 16
_BLOCK = 1 << 20

LAST_FETCH_STATS: dict = {}


def _opt(x) -> float | None:
    if x is None:
        return None
    x = float(x)
    return None if not np.isfinite(x) else x


def _ml_class(label: str, q: float | None) -> MLClass:
    if label not in LABEL_MAP:
        raise ValueError(f"Bilinmeyen etiket: {label!r}")
    n = N_LENSES[label]
    if n == 2:
        if q is None:
            raise ValueError(f"İki mercekli olayda q eksik ({label!r}); sınıf belirlenemez")
        return class_from_lens(2, q, False)
    return class_from_lens(n, None, False)


def _require(df: pd.DataFrame, cols, what: str) -> None:
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise ValueError(f"{what} tablosunda eksik kolon: {missing}")


def _groups(df: pd.DataFrame, key: str) -> dict:
    return {k: idx for k, idx in df.groupby(key, sort=False).indices.items()}


# --------------------------------------------------------------------------- #
# Çeviri
# --------------------------------------------------------------------------- #

def to_internal(obs: pd.DataFrame, meta: pd.DataFrame) -> tuple[list[MLLightCurve], list[MLLabel]]:
    """ML tablolarını iç şemaya çevirir.

    `obs` gözlem satırlarıdır ve epoch tablosuyla önceden birleştirilmiş olmalıdır
    (`bjd` kolonu). Doymuş ve akısı ≤ 0 olan noktalar atılır. Gözlemi olmayan meta
    satırları atlanır. Haritada olmayan `sim_label` ValueError fırlatır.
    """
    co, cm = COLUMN_MAP["obs"], COLUMN_MAP["meta"]
    t_col = COLUMN_MAP["epoch"]["time"]
    _require(obs, [co["event_key"], co["band"], co["flux"], co["flux_err"], co["saturated"], t_col], "obs")
    _require(meta, [cm[k] for k in ("event_key", "event_id", "label", "t0", "u0", "tE", "rho",
                                     "q", "s", "anomaly_chi2", "out_of_season")], "meta")
    groups = _groups(obs, co["event_key"])
    flux_all = obs[co["flux"]].to_numpy(dtype=float)
    err_all = obs[co["flux_err"]].to_numpy(dtype=float)
    sat_all = obs[co["saturated"]].to_numpy() == 1
    t_all = obs[t_col].to_numpy(dtype=float)
    band_all = obs[co["band"]].astype(str).to_numpy()

    lcs: list[MLLightCurve] = []
    labels: list[MLLabel] = []
    for row in meta.itertuples(index=False):
        r = row._asdict()
        label = r[cm["label"]]
        q = _opt(r[cm["q"]])
        cls = _ml_class(label, q)
        idx = groups.get(r[cm["event_key"]])
        if idx is None:
            continue
        flux, sat = flux_all[idx], sat_all[idx]
        nonpos = ~sat & ~(flux > 0)
        keep = ~sat & (flux > 0)
        f = flux[keep]
        name = str(r[cm["event_id"]])
        sim = {
            "sim_label": label,
            "is_out_of_season": bool(r[cm["out_of_season"]]),
            "obsgroup0_chi2": _opt(r[cm["anomaly_chi2"]]),
            "final_weight": _opt(r.get(cm["weight"])),
            "source_is_binary": _opt(r.get(cm["source_binary"])),
        }
        lcs.append(MLLightCurve(
            event_id=name,
            t=t_all[idx][keep] - TIME_OFFSET,
            mag=AB_ZP_UJY - 2.5 * np.log10(f),
            mag_err=_MAG_ERR_K * err_all[idx][keep] / f,
            band=band_all[idx][keep],
            meta={"name": name, "rgespit_event_id": int(r[cm["event_key"]]),
                  "n_dropped_saturated": int(sat.sum()),
                  "n_dropped_nonpositive": int(nonpos.sum()), "sim": sim},
        ))
        t0 = _opt(r[cm["t0"]])
        two = N_LENSES[label] == 2
        labels.append(MLLabel(
            event_id=name, cls=cls,
            t0=None if t0 is None else t0 - TIME_OFFSET,
            u0=_opt(r[cm["u0"]]), tE=_opt(r[cm["tE"]]),
            q=q if two else None, s=_opt(r[cm["s"]]) if two else None,
            rho=_opt(r[cm["rho"]]), source=f"rgespit:{label}",
        ))
    return lcs, labels


def fp_to_internal(obs: pd.DataFrame, meta: pd.DataFrame) -> tuple[list[MLLightCurve], list[MLLabel]]:
    """FalsePositives eğrilerini iç şemaya çevirir. Hepsi VARIABLE_OR_ARTIFACT."""
    co, cm = COLUMN_MAP["fp_obs"], COLUMN_MAP["fp_meta"]
    _require(obs, list(co.values()), "fp obs")
    _require(meta, list(cm.values()), "fp meta")
    groups = _groups(obs, co["event_id"])
    t_all = obs[co["time"]].to_numpy(dtype=float)
    mag_all = obs[co["mag"]].to_numpy(dtype=float)
    err_all = obs[co["mag_err"]].to_numpy(dtype=float)
    band_all = obs[co["band"]].astype(str).to_numpy()
    lcs, labels = [], []
    for name, vartype in zip(meta[cm["event_id"]], meta[cm["label"]]):
        if vartype not in FP_FILES:
            raise ValueError(f"Bilinmeyen etiket: {vartype!r}")
        idx = groups.get(name)
        if idx is None:
            continue
        name = str(name)
        lcs.append(MLLightCurve(
            event_id=name, t=t_all[idx] - TIME_OFFSET, mag=mag_all[idx],
            mag_err=err_all[idx], band=band_all[idx],
            meta={"name": name, "vartype": vartype},
        ))
        labels.append(MLLabel(event_id=name, cls=MLClass.VARIABLE_OR_ARTIFACT,
                              t0=None, u0=None, tE=None, q=None, s=None, rho=None,
                              source=f"rgespit-fp:{vartype}"))
    return lcs, labels


# --------------------------------------------------------------------------- #
# Seçim ve row group bulma
# --------------------------------------------------------------------------- #

def select_events(meta: pd.DataFrame, n_per_class: int, seed: int) -> pd.DataFrame:
    """İzin listesindeki adaylardan sınıf başına en çok n_per_class olay seçer (seed'li).

    Dönen tabloda meta kolonlarına ek olarak `cls` (MLClass) vardır.
    """
    cm = COLUMN_MAP["meta"]
    m = meta[meta[cm["label"]].isin(list(LABEL_MAP))].copy()
    two = m[cm["label"]].map(N_LENSES).to_numpy() == 2
    q = m[cm["q"]].to_numpy(dtype=float)
    keep = ~two | np.isfinite(q)
    keep &= ~two | (m[cm["anomaly_chi2"]].to_numpy(dtype=float) > ANOMALY_CHI2_MIN)
    if EXCLUDE_BINARY_SOURCE:
        keep &= ~two | (m[cm["source_binary"]].fillna(0.0).to_numpy(dtype=float) == 0)
    m = m[keep]
    m["cls"] = [_ml_class(lab, _opt(qq)) for lab, qq in zip(m[cm["label"]], m[cm["q"]])]
    rng = np.random.default_rng(seed)
    parts = []
    for cls in MLClass:
        pool = m[m["cls"] == cls].sort_values(cm["event_key"])
        k = min(int(n_per_class), len(pool))
        if k == 0:
            continue
        pick = np.sort(rng.choice(len(pool), size=k, replace=False))
        parts.append(pool.iloc[pick])
    if not parts:
        return m.iloc[0:0]
    return pd.concat(parts, ignore_index=True)


def locate_row_groups(event_ids, emin, emax) -> dict[int, set[int]]:
    """Footer istatistiklerinden her olayın bulunduğu row group'ları bulur.

    Gözlem dosyası `event_id` sırasıyla yazılmış ardışık geçişlerden oluşur (geçiş
    başlangıcında min düşer). Geçişteki tüm row group sınırları aynı kalanı
    (mod geçiş sayısı) taşıyorsa olay yalnızca kendi kalanının geçişinde aranır.
    Komşu row group'lar sınır olayını paylaşabilir, ikisi de döner.
    Hiçbir row group'ta bulunamayan olay ValueError fırlatır.
    """
    emin = np.asarray(emin, dtype=np.int64)
    emax = np.asarray(emax, dtype=np.int64)
    starts = [0, *(np.where(np.diff(emin) < 0)[0] + 1).tolist(), len(emin)]
    modulus = len(starts) - 1
    ids = np.unique(np.asarray(list(event_ids), dtype=np.int64))
    found = np.zeros(len(ids), dtype=bool)
    out: dict[int, set[int]] = defaultdict(set)
    for p in range(modulus):
        s, e = starts[p], starts[p + 1]
        pm, px = emin[s:e], emax[s:e]
        residues = set((pm % modulus).tolist()) | set((px % modulus).tolist())
        cand = np.arange(len(ids))
        if modulus > 1 and len(residues) == 1:
            cand = cand[ids % modulus == residues.pop()]
        for i in cand:
            ev = ids[i]
            k = int(np.searchsorted(pm, ev, side="right")) - 1
            while k >= 0 and px[k] >= ev:
                out[s + k].add(int(ev))
                found[i] = True
                k -= 1
    if not found.all():
        raise ValueError(f"Row group bulunamayan olaylar: {ids[~found][:10].tolist()}")
    return dict(out)


# --------------------------------------------------------------------------- #
# Uzak okuma
# --------------------------------------------------------------------------- #

class _Counter:
    def __init__(self):
        self.n = 0


def _open_counted(fs, path: str, counter: _Counter):
    f = fs.open(path, "rb", block_size=_BLOCK, cache_type="none")
    raw_read = f.read

    def read(n=-1):
        b = raw_read(n)
        counter.n += len(b)
        return b

    f.read = read
    return f


def _hf_path(repo_id: str, revision: str, filename: str) -> str:
    return f"datasets/{repo_id}@{revision}/{filename}"


def _read_footer(fs, path: str):
    c = _Counter()
    with _open_counted(fs, path, c) as f:
        md = pq.ParquetFile(f).metadata
    return md, c.n


def _rg_stats(md, col: str):
    j = md.schema.to_arrow_schema().get_field_index(col)
    lo, hi = [], []
    for i in range(md.num_row_groups):
        st = md.row_group(i).column(j).statistics
        if st is None or not st.has_min_max:
            raise ValueError(f"Row group {i} için {col} istatistiği yok")
        lo.append(st.min)
        hi.append(st.max)
    return lo, hi


def _fetch_row_groups(fs, path: str, md, wanted: dict[int, set], columns: list[str],
                      key: str, workers: int = FETCH_WORKERS) -> tuple[pa.Table, int]:
    def one(item):
        rg, keys = item
        last = None
        for attempt in range(3):
            c = _Counter()
            try:
                with _open_counted(fs, path, c) as f:
                    t = pq.ParquetFile(f, metadata=md, pre_buffer=True).read_row_group(rg, columns=columns)
                mask = pc.is_in(t[key], value_set=pa.array(sorted(keys), type=t.schema.field(key).type))
                return t.filter(mask), c.n
            except Exception as exc:  # ağ hatası: kısa bekleyip yeniden dene
                last = exc
                time.sleep(2.0 * (attempt + 1))
        raise RuntimeError(f"Row group {rg} okunamadı: {last}") from last

    items = sorted(wanted.items())
    with ThreadPoolExecutor(max_workers=workers) as ex:
        res = list(ex.map(one, items))
    if not res:
        return pa.table({c: [] for c in columns}), 0
    return pa.concat_tables([r[0] for r in res]), sum(r[1] for r in res)


# --------------------------------------------------------------------------- #
# Önbellek
# --------------------------------------------------------------------------- #

def subset_cache_path(cache_dir: Path, revision: str, n: int, seed: int) -> Path:
    return Path(cache_dir) / f"subset_{revision[:8]}_{n}_{seed}.parquet"


def fp_cache_path(cache_dir: Path, revision: str, n: int, seed: int) -> Path:
    return Path(cache_dir) / f"fp_{revision[:8]}_{n}_{seed}.parquet"


def _label_to_dict(lb: MLLabel) -> dict:
    return {"event_id": lb.event_id, "cls": lb.cls.value, "t0": lb.t0, "u0": lb.u0,
            "tE": lb.tE, "q": lb.q, "s": lb.s, "rho": lb.rho, "source": lb.source}


def _save_cache(path: Path, lcs: list[MLLightCurve], labels: list[MLLabel]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lens = [len(lc.t) for lc in lcs]
    cat = (lambda xs, dt: np.concatenate(xs).astype(dt) if xs else np.array([], dtype=dt))
    table = pa.table({
        "event_id": pa.array(np.repeat([lc.event_id for lc in lcs], lens).astype(object), pa.string()),
        "t": pa.array(cat([lc.t for lc in lcs], np.float64)),
        "mag": pa.array(cat([lc.mag for lc in lcs], np.float64)),
        "mag_err": pa.array(cat([lc.mag_err for lc in lcs], np.float64)),
        "band": pa.array(cat([lc.band.astype(str) for lc in lcs], object), pa.string()),
    })
    meta = {
        b"astrai.format": b"1",
        b"astrai.lengths": json.dumps(lens).encode(),
        b"astrai.lc_meta": json.dumps([lc.meta for lc in lcs]).encode(),
        b"astrai.labels": json.dumps([_label_to_dict(lb) for lb in labels]).encode(),
    }
    table = table.replace_schema_metadata(meta)
    tmp = path.with_name(path.name + ".tmp")
    pq.write_table(table, tmp, compression="zstd")
    os.replace(tmp, path)


def _load_cache(path: Path) -> tuple[list[MLLightCurve], list[MLLabel]]:
    table = pq.read_table(path)
    md = table.schema.metadata
    lens = json.loads(md[b"astrai.lengths"])
    metas = json.loads(md[b"astrai.lc_meta"])
    raw_labels = json.loads(md[b"astrai.labels"])
    cuts = np.cumsum(lens)[:-1]
    ids = table.column("event_id").to_numpy(zero_copy_only=False)
    cols = {c: np.split(table.column(c).to_numpy(zero_copy_only=False), cuts)
            for c in ("t", "mag", "mag_err", "band")}
    starts = np.concatenate([[0], np.cumsum(lens)[:-1]]).astype(int)
    lcs = [MLLightCurve(event_id=str(ids[s]) if n else metas[i].get("name", ""),
                        t=cols["t"][i], mag=cols["mag"][i], mag_err=cols["mag_err"][i],
                        band=cols["band"][i], meta=metas[i])
           for i, (s, n) in enumerate(zip(starts, lens))]
    labels = [MLLabel(**{**d, "cls": MLClass(d["cls"])}) for d in raw_labels]
    return lcs, labels


# --------------------------------------------------------------------------- #
# Genel arayüz
# --------------------------------------------------------------------------- #

def inspect_schema(repo_id: str, revision: str) -> dict[str, list[str]]:
    """Dosya listesi ve her Parquet dosyasının kolonları. Yalnızca footer okunur."""
    files = sorted(HfApi().list_repo_files(repo_id, repo_type="dataset", revision=revision))
    out: dict[str, list[str]] = {"__files__": files}
    fs = HfFileSystem()
    for name in files:
        if name.endswith(".parquet"):
            with fs.open(_hf_path(repo_id, revision, name), "rb", block_size=_BLOCK) as f:
                out[name] = pq.read_schema(f).names
    return out


def load_subset(n_per_class: int = 5000, seed: int = 0,
                cache_dir: Path = Path("data/microlens/cache"),
                repo_id: str = REPO_ML, revision: str = REVISION,
                ) -> tuple[list[MLLightCurve], list[MLLabel]]:
    """Metadata'dan sınıf başına n_per_class olay seçer, yalnızca onların gözlem
    satırlarını row group düzeyinde okur, iç şemayı önbelleğe yazar.

    Önbellek varsa ağ kullanılmaz. Bu revizyonda BINARY_STAR adayı yoktur.
    """
    cache_dir = Path(cache_dir)
    out_path = subset_cache_path(cache_dir, revision, n_per_class, seed)
    if out_path.exists():
        return _load_cache(out_path)

    t_start = time.time()
    raw = cache_dir / "raw" / revision[:8]
    meta_path = hf_hub_download(repo_id, META_FILE, repo_type="dataset", revision=revision, local_dir=raw)
    epoch_path = hf_hub_download(repo_id, EPOCH_FILE, repo_type="dataset", revision=revision, local_dir=raw)
    meta = pq.read_table(meta_path, columns=META_COLUMNS).to_pandas()
    sel = select_events(meta, n_per_class, seed)
    log.info("Seçilen olaylar: %s", sel["cls"].value_counts().to_dict())

    fs = HfFileSystem()
    path = _hf_path(repo_id, revision, OBS_FILE)
    md, footer_bytes = _read_footer(fs, path)
    emin, emax = _rg_stats(md, COLUMN_MAP["obs"]["event_key"])
    wanted = locate_row_groups(sel[COLUMN_MAP["meta"]["event_key"]], emin, emax)
    t_fetch = time.time()
    obs_tbl, obs_bytes = _fetch_row_groups(fs, path, md, wanted, OBS_COLUMNS,
                                           COLUMN_MAP["obs"]["event_key"])
    fetch_s = time.time() - t_fetch
    obs = obs_tbl.to_pandas()
    ec = COLUMN_MAP["epoch"]
    epochs = pq.read_table(epoch_path, columns=[ec["epoch_key"], ec["time"]]).to_pandas()
    obs = obs.merge(epochs, left_on=COLUMN_MAP["obs"]["epoch_key"], right_on=ec["epoch_key"], how="left")
    missing = set(sel[COLUMN_MAP["meta"]["event_key"]]) - set(obs[COLUMN_MAP["obs"]["event_key"]])
    if missing:
        raise RuntimeError(f"Gözlemi okunamayan olaylar: {sorted(missing)[:10]}")

    lcs, labels = to_internal(obs, sel)
    _save_cache(out_path, lcs, labels)
    LAST_FETCH_STATS.clear()
    LAST_FETCH_STATS.update({
        "kind": "subset", "n_events": len(lcs), "n_obs_rows": int(len(obs)),
        "n_row_groups": len(wanted), "obs_bytes": int(obs_bytes),
        "footer_bytes": int(footer_bytes), "fetch_seconds": fetch_s,
        "meta_bytes": os.path.getsize(meta_path) + os.path.getsize(epoch_path),
        "cache_bytes": os.path.getsize(out_path), "total_seconds": time.time() - t_start,
    })
    log.info("load_subset ölçümü: %s", LAST_FETCH_STATS)
    return lcs, labels


def load_false_positives(n: int, seed: int,
                         cache_dir: Path = Path("data/microlens/cache"),
                         repo_id: str = REPO_FP, revision: str = REVISION_FP,
                         ) -> tuple[list[MLLightCurve], list[MLLabel]]:
    """FalsePositives'ten n eğri seçer (seed'li), yalnızca onların row group'larını
    okur. Hepsi VARIABLE_OR_ARTIFACT. Önbellek varsa ağ kullanılmaz."""
    cache_dir = Path(cache_dir)
    out_path = fp_cache_path(cache_dir, revision, n, seed)
    if out_path.exists():
        return _load_cache(out_path)

    t_start = time.time()
    cm = COLUMN_MAP["fp_meta"]
    raw = cache_dir / "raw" / f"fp_{revision[:8]}"
    meta_path = hf_hub_download(repo_id, FP_META_FILE, repo_type="dataset", revision=revision, local_dir=raw)
    meta = pq.read_table(meta_path).to_pandas()
    pool = meta[meta[cm["label"]].isin(list(FP_FILES))].sort_values(cm["event_id"])
    k = min(int(n), len(pool))
    pick = np.sort(np.random.default_rng(seed).choice(len(pool), size=k, replace=False))
    sel = pool.iloc[pick].reset_index(drop=True)

    fs = HfFileSystem()
    key = COLUMN_MAP["fp_obs"]["event_id"]
    tables, obs_bytes, footer_bytes, n_rg = [], 0, 0, 0
    t_fetch = time.time()
    for vartype, names in sel.groupby(cm["label"])[cm["event_id"]]:
        path = _hf_path(repo_id, revision, FP_FILES[vartype])
        md, fb = _read_footer(fs, path)
        footer_bytes += fb
        lo, hi = _rg_stats(md, key)
        wanted: dict[int, set] = defaultdict(set)
        for name in names:
            for i, (a, b) in enumerate(zip(lo, hi)):
                if a <= name <= b:
                    wanted[i].add(name)
        tbl, nb = _fetch_row_groups(fs, path, md, dict(wanted), FP_COLUMNS, key)
        tables.append(tbl)
        obs_bytes += nb
        n_rg += len(wanted)
    fetch_s = time.time() - t_fetch
    obs = pa.concat_tables(tables).to_pandas() if tables else pd.DataFrame(columns=FP_COLUMNS)
    missing = set(sel[cm["event_id"]]) - set(obs[key])
    if missing:
        raise RuntimeError(f"Eğrisi okunamayan nesneler: {sorted(missing)[:10]}")

    lcs, labels = fp_to_internal(obs, sel)
    _save_cache(out_path, lcs, labels)
    LAST_FETCH_STATS.clear()
    LAST_FETCH_STATS.update({
        "kind": "false_positives", "n_events": len(lcs), "n_obs_rows": int(len(obs)),
        "n_row_groups": n_rg, "obs_bytes": int(obs_bytes), "footer_bytes": int(footer_bytes),
        "fetch_seconds": fetch_s, "meta_bytes": os.path.getsize(meta_path),
        "cache_bytes": os.path.getsize(out_path), "total_seconds": time.time() - t_start,
    })
    log.info("load_false_positives ölçümü: %s", LAST_FETCH_STATS)
    return lcs, labels
