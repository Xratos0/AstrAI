"""RGES-PIT veri adaptörü.

Kolon adları, birimler ve etiket eşlemesi docs/microlens-data-schema.md'de
belgelenmiştir. Tüm okumalar sabit commit hash'leriyle yapılır. Tam gözlem
tablosu (174 GB) asla indirilmez: yalnızca seçilen olayların row group'ları ve
yalnızca gerekli kolonlar okunur.
"""
from __future__ import annotations

import hashlib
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
BUILD_BATCH = 16  # parti başına row group (bellek sınırı)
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

def event_id_for(name: str) -> str:
    """Kaynak adından opak olay kimliği.

    Ham adlar sınıfı ele verir: ML kimlik aralıkları simülasyona göre ayrıdır,
    FP adları değişen türünü içerir. Bu yüzden `MLLightCurve.event_id` ve
    `MLLabel.event_id` opaktır. Ada dönüş gerçek tablosundadır (`load_truth`).
    ML ve FP aynı öneki kullanır, kimlik kaynağı da ele vermez.
    """
    return "ev-" + hashlib.sha1(str(name).encode("utf-8")).hexdigest()[:16]


# lc.meta yalnızca sınıfı ele vermeyen köken bilgisi taşır.
LC_META_KEYS = frozenset({"n_dropped_saturated", "n_dropped_nonpositive"})


def to_internal(obs: pd.DataFrame, meta: pd.DataFrame) -> tuple[list[MLLightCurve], list[MLLabel]]:
    """ML tablolarını iç şemaya çevirir.

    `obs` gözlem satırlarıdır ve epoch tablosuyla önceden birleştirilmiş olmalıdır
    (`bjd` kolonu). Doymuş ve akısı ≤ 0 olan noktalar atılır. Gözlemi olmayan meta
    satırları atlanır. Haritada olmayan `sim_label` ValueError fırlatır.
    Olay kimlikleri opaktır (`event_id_for`). Simülasyon gerçeği `ml_truth` ile
    ayrı üretilir, `lc.meta`'ya girmez.
    """
    co, cm = COLUMN_MAP["obs"], COLUMN_MAP["meta"]
    t_col = COLUMN_MAP["epoch"]["time"]
    _require(obs, [co["event_key"], co["band"], co["flux"], co["flux_err"], co["saturated"], t_col], "obs")
    _require(meta, [cm[k] for k in ("event_key", "event_id", "label", "t0", "u0", "tE", "rho",
                                     "q", "s")], "meta")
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
        eid = event_id_for(r[cm["event_id"]])
        lcs.append(MLLightCurve(
            event_id=eid,
            t=t_all[idx][keep] - TIME_OFFSET,
            mag=AB_ZP_UJY - 2.5 * np.log10(f),
            mag_err=_MAG_ERR_K * err_all[idx][keep] / f,
            band=band_all[idx][keep],
            meta={"n_dropped_saturated": int(sat.sum()),
                  "n_dropped_nonpositive": int(nonpos.sum())},
        ))
        t0 = _opt(r[cm["t0"]])
        two = N_LENSES[label] == 2
        labels.append(MLLabel(
            event_id=eid, cls=cls,
            t0=None if t0 is None else t0 - TIME_OFFSET,
            u0=_opt(r[cm["u0"]]), tE=_opt(r[cm["tE"]]),
            q=q if two else None, s=_opt(r[cm["s"]]) if two else None,
            rho=_opt(r[cm["rho"]]), source=f"rgespit:{label}",
        ))
    return lcs, labels


def ml_truth(meta: pd.DataFrame) -> dict[str, dict]:
    """Olay başına simülasyon gerçeği ve kimlik (yalnızca değerlendirme için)."""
    cm = COLUMN_MAP["meta"]
    _require(meta, [cm[k] for k in ("event_key", "event_id", "label", "anomaly_chi2",
                                     "out_of_season")], "meta")
    out = {}
    for row in meta.itertuples(index=False):
        r = row._asdict()
        name = str(r[cm["event_id"]])
        out[event_id_for(name)] = {
            "name": name,
            "rgespit_event_id": int(r[cm["event_key"]]),
            "sim_label": r[cm["label"]],
            "is_out_of_season": bool(r[cm["out_of_season"]]),
            "obsgroup0_chi2": _opt(r[cm["anomaly_chi2"]]),
            "final_weight": _opt(r.get(cm["weight"])),
            "source_is_binary": _opt(r.get(cm["source_binary"])),
        }
    return out


def fp_to_internal(obs: pd.DataFrame, meta: pd.DataFrame) -> tuple[list[MLLightCurve], list[MLLabel]]:
    """FalsePositives eğrilerini iç şemaya çevirir. Hepsi VARIABLE_OR_ARTIFACT.
    Kimlikler opaktır, ad ve tür `fp_truth` ile ayrı tutulur."""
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
        eid = event_id_for(name)
        lcs.append(MLLightCurve(
            event_id=eid, t=t_all[idx] - TIME_OFFSET, mag=mag_all[idx],
            mag_err=err_all[idx], band=band_all[idx], meta={},
        ))
        labels.append(MLLabel(event_id=eid, cls=MLClass.VARIABLE_OR_ARTIFACT,
                              t0=None, u0=None, tE=None, q=None, s=None, rho=None,
                              source=f"rgespit-fp:{vartype}"))
    return lcs, labels


def fp_truth(meta: pd.DataFrame) -> dict[str, dict]:
    cm = COLUMN_MAP["fp_meta"]
    return {event_id_for(n): {"name": str(n), "vartype": v}
            for n, v in zip(meta[cm["event_id"]], meta[cm["label"]])}


# --------------------------------------------------------------------------- #
# Seçim ve row group bulma
# --------------------------------------------------------------------------- #

def _check_labels(values, allowed) -> None:
    unknown = sorted({str(v) for v in pd.unique(pd.Series(values)) if v not in allowed})
    if unknown:
        raise ValueError(f"Bilinmeyen etiket: {unknown[0]!r}"
                         + (f" (+{len(unknown) - 1} başka)" if len(unknown) > 1 else ""))


def select_events(meta: pd.DataFrame, n_per_class: int, seed: int) -> pd.DataFrame:
    """İzin listesindeki adaylardan sınıf başına en çok n_per_class olay seçer (seed'li).

    Haritada olmayan bir `sim_label` varsa hiçbir süzme yapılmadan ValueError
    fırlatılır (veri sürümü değişmiş demektir). Sonra yalnızca fizik kuralları
    uygulanır. Dışarıda kalan sayılar `result.attrs["excluded"]` içindedir.
    Dönen tabloda meta kolonlarına ek olarak `cls` (MLClass) vardır.
    """
    cm = COLUMN_MAP["meta"]
    _check_labels(meta[cm["label"]], LABEL_MAP)
    m = meta.copy()
    two = m[cm["label"]].map(N_LENSES).to_numpy() == 2
    q_ok = np.isfinite(m[cm["q"]].to_numpy(dtype=float))
    chi2_ok = m[cm["anomaly_chi2"]].to_numpy(dtype=float) > ANOMALY_CHI2_MIN
    single_src = m[cm["source_binary"]].fillna(0.0).to_numpy(dtype=float) == 0
    excluded = {"two_lens_nan_q": int((two & ~q_ok).sum())}
    keep = ~two | q_ok
    excluded["two_lens_chi2_le_min"] = int((keep & two & ~chi2_ok).sum())
    keep &= ~two | chi2_ok
    if EXCLUDE_BINARY_SOURCE:
        excluded["binary_source"] = int((keep & two & ~single_src).sum())
        keep &= ~two | single_src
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
    out = pd.concat(parts, ignore_index=True) if parts else m.iloc[0:0].copy()
    out.attrs["excluded"] = excluded
    return out


def select_false_positives(meta: pd.DataFrame, n: int, seed: int) -> pd.DataFrame:
    """FP meta'sından n nesne seçer (seed'li). Bilinmeyen `vartype` ValueError."""
    cm = COLUMN_MAP["fp_meta"]
    _check_labels(meta[cm["label"]], FP_FILES)
    pool = meta.sort_values(cm["event_id"])
    k = min(int(n), len(pool))
    pick = np.sort(np.random.default_rng(seed).choice(len(pool), size=k, replace=False))
    return pool.iloc[pick].reset_index(drop=True)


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


def cluster_select(pool: pd.DataFrame, emin, emax, n_per_class: int,
                   seed: int) -> tuple[pd.DataFrame, dict[str, list[int]]]:
    """Seed'li küme örneklemesi.

    `pool`, `select_events` ile süzülmüş aday tablosudur (`cls` kolonu ile).
    Her sınıf için, o sınıfın adaylarını taşıyan row group'lar seed'li rastgele
    sırayla dolaşılır. Her row group'taki (henüz alınmamış) adayların hepsi
    alınır. Son row group kotayı aşarsa içinden seed'li alt örnek çekilir.
    İki row group'a bölünmüş (sınır) olaylar alınmaz: örneklenmemiş komşu row
    group'u da okutarak baytı ikiye katlarlar. Sınır satır sayısıyla belirlendiği
    için hangi olayın bölündüğü fiziksel olarak rastgeledir.
    Dönüş: seçilen satırlar ve sınıf başına örneklenen row group kimlikleri.
    """
    key = COLUMN_MAP["meta"]["event_key"]
    rng = np.random.default_rng(seed)
    parts, sampled = [], {}
    for cls in MLClass:
        sub = pool[pool["cls"] == cls]
        if sub.empty or n_per_class <= 0:
            continue
        by_rg = locate_row_groups(sub[key], emin, emax)
        n_rg: dict[int, int] = defaultdict(int)
        for ids in by_rg.values():
            for x in ids:
                n_rg[x] += 1
        by_rg = {rg: {x for x in ids if n_rg[x] == 1} for rg, ids in by_rg.items()}
        order = rng.permutation(np.array(sorted(by_rg), dtype=np.int64))
        taken: list[int] = []
        seen: set[int] = set()
        used: list[int] = []
        for rg in order:
            ids = sorted(by_rg[int(rg)] - seen)
            if not ids:
                continue
            room = int(n_per_class) - len(taken)
            if len(ids) > room:
                ids = sorted(int(x) for x in rng.choice(ids, size=room, replace=False))
            taken += ids
            seen.update(ids)
            used.append(int(rg))
            if len(taken) >= n_per_class:
                break
        sampled[cls.value] = used
        parts.append(sub[sub[key].isin(taken)].sort_values(key))
    if not parts:
        return pool.iloc[0:0], sampled
    return pd.concat(parts, ignore_index=True), sampled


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


def _planned_bytes(md, rgs, columns) -> int:
    names = md.schema.to_arrow_schema().names
    idx = [names.index(c) for c in columns]
    return int(sum(md.row_group(r).column(j).total_compressed_size for r in rgs for j in idx))


def _read_rg(fs, path: str, md, rg: int, keys, columns: list[str], key: str):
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


def _stream_fetch(fs, path: str, md, wanted: dict[int, set], columns: list[str], key: str,
                  on_events, workers: int = FETCH_WORKERS, batch: int = BUILD_BATCH) -> int:
    """Row group'ları parti parti okur. Bir olayın tüm row group'ları okununca
    satırlarını `on_events(pa.Table)` ile teslim eder (sınırı aşan olaylar bekletilir).
    Bellekte en çok bir parti + bekleyen olaylar tutulur. Okunan bayt sayısını döndürür."""
    need: dict = defaultdict(set)
    for rg, keys in wanted.items():
        for k in keys:
            need[k].add(rg)
    rgs = sorted(wanted)
    pending: pa.Table | None = None
    pending_keys: set = set()
    nbytes = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for b in range(0, len(rgs), batch):
            chunk = rgs[b:b + batch]
            res = list(ex.map(lambda rg: _read_rg(fs, path, md, rg, wanted[rg], columns, key), chunk))
            nbytes += sum(r[1] for r in res)
            keys = set(pending_keys)
            for rg in chunk:
                keys |= wanted[rg]
                for k in wanted[rg]:
                    need[k].discard(rg)
            done = sorted(k for k in keys if not need[k])
            pending_keys = keys - set(done)
            tables = ([pending] if pending is not None else []) + [r[0] for r in res]
            tbl = pa.concat_tables(tables)
            del res, tables
            if done:
                mask = pc.is_in(tbl[key], value_set=pa.array(done, type=tbl.schema.field(key).type))
                on_events(tbl.filter(mask), done)
                tbl = tbl.filter(pc.invert(mask))
            pending = tbl if tbl.num_rows else None
            log.info("row group %d/%d okundu, %.1f MB", min(b + batch, len(rgs)), len(rgs), nbytes / 1e6)
    if pending_keys:
        raise RuntimeError(f"Tamamlanamayan olaylar: {sorted(pending_keys)[:10]}")
    return nbytes


# --------------------------------------------------------------------------- #
# Önbellek
# --------------------------------------------------------------------------- #

CACHE_FORMAT = "3"  # t float64, mag/mag_err float32, zstd, opak kimlik + gerçek tablosu
_CACHE_SCHEMA = pa.schema([("event_id", pa.string()), ("t", pa.float64()), ("mag", pa.float32()),
                           ("mag_err", pa.float32()), ("band", pa.string())])


def subset_cache_path(cache_dir: Path, revision: str, n: int, seed: int) -> Path:
    return Path(cache_dir) / f"subset_{revision[:8]}_{n}_{seed}.parquet"


def fp_cache_path(cache_dir: Path, revision: str, n: int, seed: int) -> Path:
    return Path(cache_dir) / f"fp_{revision[:8]}_{n}_{seed}.parquet"


def _label_to_dict(lb: MLLabel) -> dict:
    return {"event_id": lb.event_id, "cls": lb.cls.value, "t0": lb.t0, "u0": lb.u0,
            "tE": lb.tE, "q": lb.q, "s": lb.s, "rho": lb.rho, "source": lb.source}


class _CacheWriter:
    """İç şemayı olay olay Parquet'e ekler. Etiketler, lc.meta ve gerçek tablosu
    (kimlik + simülasyon gerçeği) footer'a JSON yazılır. lc.meta yalnızca
    LC_META_KEYS içerebilir. Dosya önce .tmp olarak yazılır, kapanışta yerine taşınır."""

    def __init__(self, path: Path, row_group_size: int | None = None):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.tmp = self.path.with_name(self.path.name + ".tmp")
        self.writer = pq.ParquetWriter(self.tmp, _CACHE_SCHEMA, compression="zstd")
        self.row_group_size = row_group_size
        self.ids: list[str] = []
        self.lens: list[int] = []
        self.metas: list[dict] = []
        self.labels: list[dict] = []
        self.truth: dict[str, dict] = {}

    def add(self, lcs: list[MLLightCurve], labels: list[MLLabel],
            truth: dict[str, dict] | None = None) -> None:
        if not lcs:
            return
        for lc in lcs:
            extra_keys = set(lc.meta) - LC_META_KEYS
            if extra_keys:
                raise ValueError(f"lc.meta yalnızca köken bilgisi taşıyabilir, fazla anahtar: {sorted(extra_keys)}")
        lens = [len(lc.t) for lc in lcs]
        table = pa.table({
            "event_id": pa.array(np.repeat([lc.event_id for lc in lcs], lens).astype(object), pa.string()),
            "t": pa.array(np.concatenate([lc.t for lc in lcs]).astype(np.float64)),
            "mag": pa.array(np.concatenate([lc.mag for lc in lcs]).astype(np.float32)),
            "mag_err": pa.array(np.concatenate([lc.mag_err for lc in lcs]).astype(np.float32)),
            "band": pa.array(np.concatenate([lc.band.astype(str) for lc in lcs]).astype(object), pa.string()),
        }, schema=_CACHE_SCHEMA)
        self.writer.write_table(table, row_group_size=self.row_group_size)
        self.ids += [lc.event_id for lc in lcs]
        self.lens += lens
        self.metas += [lc.meta for lc in lcs]
        self.labels += [_label_to_dict(lb) for lb in labels]
        if truth:
            for lc in lcs:
                if lc.event_id in truth:
                    self.truth[lc.event_id] = truth[lc.event_id]

    def close(self, extra: dict | None = None) -> None:
        kv = {
            "astrai.format": CACHE_FORMAT,
            "astrai.event_ids": json.dumps(self.ids),
            "astrai.lengths": json.dumps(self.lens),
            "astrai.lc_meta": json.dumps(self.metas),
            "astrai.labels": json.dumps(self.labels),
            "astrai.truth": json.dumps(self.truth),
        }
        for k, v in (extra or {}).items():
            kv[f"astrai.{k}"] = json.dumps(v)
        self.writer.add_key_value_metadata(kv)
        self.writer.close()
        os.replace(self.tmp, self.path)

    def abort(self) -> None:
        try:
            self.writer.close()
        finally:
            self.tmp.unlink(missing_ok=True)


def _save_cache(path: Path, lcs: list[MLLightCurve], labels: list[MLLabel],
                extra: dict | None = None, row_group_size: int | None = None,
                truth: dict[str, dict] | None = None) -> None:
    w = _CacheWriter(path, row_group_size=row_group_size)
    w.add(lcs, labels, truth)
    w.close(extra)


def cache_info(path: Path) -> dict:
    """Önbellek footer'ındaki astrai.* anahtarları (JSON çözülmüş)."""
    kv = pq.read_metadata(path).metadata or {}
    out = {}
    for k, v in kv.items():
        k = k.decode()
        if k.startswith("astrai."):
            out[k[len("astrai."):]] = v.decode() if k == "astrai.format" else json.loads(v)
    return out


def load_truth(cache_path: Path) -> dict[str, dict]:
    """Önbellekteki olayların gerçek tablosu: opak event_id → {name, ...}.

    ML için: name, rgespit_event_id, sim_label, is_out_of_season,
    obsgroup0_chi2, final_weight, source_is_binary. FP için: name, vartype.
    Yalnızca değerlendirme ve analiz içindir. Fit ya da öznitelik koduna verilmez.
    """
    info = cache_info(cache_path)
    if info.get("format") != CACHE_FORMAT:
        raise ValueError(f"Önbellek biçimi desteklenmiyor: {cache_path}")
    return info.get("truth", {})


def _cache_ok(path: Path) -> bool:
    if not Path(path).exists():
        return False
    try:
        return cache_info(path).get("format") == CACHE_FORMAT
    except Exception:
        return False


def iter_cached(path: Path):
    """Önbellekteki olayları tek tek (MLLightCurve, MLLabel) olarak verir.
    Bellekte en çok bir Parquet row group'u ve bir olay tutulur."""
    info = cache_info(path)
    if info.get("format") != CACHE_FORMAT:
        raise ValueError(f"Önbellek biçimi desteklenmiyor: {path}")
    ids, lens, metas, raw_labels = info["event_ids"], info["lengths"], info["lc_meta"], info["labels"]
    pf = pq.ParquetFile(path)
    cols = ("t", "mag", "mag_err", "band")
    buf = {c: [] for c in cols}
    n_buf = 0
    i = 0

    def take(n):
        nonlocal n_buf
        out = {}
        for c in cols:
            arr = np.concatenate(buf[c]) if len(buf[c]) > 1 else (buf[c][0] if buf[c] else np.array([]))
            out[c] = arr[:n]
            buf[c] = [arr[n:]] if len(arr) > n else []
        n_buf -= n
        return out

    def emit(arrs):
        d = raw_labels[i]
        return (MLLightCurve(event_id=ids[i], t=arrs["t"], mag=arrs["mag"], mag_err=arrs["mag_err"],
                             band=arrs["band"], meta=metas[i]),
                MLLabel(**{**d, "cls": MLClass(d["cls"])}))

    for rg in range(pf.num_row_groups):
        t = pf.read_row_group(rg, columns=list(cols))
        for c in cols:
            buf[c].append(t.column(c).to_numpy(zero_copy_only=False))
        n_buf += t.num_rows
        del t
        while i < len(lens) and n_buf >= lens[i]:
            yield emit(take(lens[i]))
            i += 1
    while i < len(lens) and lens[i] == 0:
        yield emit({c: np.array([]) for c in cols})
        i += 1
    if i != len(lens):
        raise ValueError(f"Önbellek eksik: {i}/{len(lens)} olay okundu ({path})")


def _load_cache(path: Path) -> tuple[list[MLLightCurve], list[MLLabel]]:
    lcs, labels = [], []
    for lc, lb in iter_cached(path):
        lcs.append(lc)
        labels.append(lb)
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


def _peak_rss() -> int | None:
    try:
        import psutil
        mi = psutil.Process().memory_info()
        return int(getattr(mi, "peak_wset", 0) or mi.rss)
    except Exception:
        return None


def _build_subset(out_path: Path, n_per_class: int, seed: int, cache_dir: Path,
                  repo_id: str, revision: str) -> None:
    t_start = time.time()
    raw = cache_dir / "raw" / revision[:8]
    meta_path = hf_hub_download(repo_id, META_FILE, repo_type="dataset", revision=revision, local_dir=raw)
    epoch_path = hf_hub_download(repo_id, EPOCH_FILE, repo_type="dataset", revision=revision, local_dir=raw)
    meta = pq.read_table(meta_path, columns=META_COLUMNS).to_pandas()
    pool = select_events(meta, 10**12, 0)  # izin listesindeki tüm adaylar
    excluded = dict(pool.attrs.get("excluded", {}))
    log.info("İzin listesi dışında kalanlar: %s", excluded)
    del meta

    fs = HfFileSystem()
    path = _hf_path(repo_id, revision, OBS_FILE)
    md, footer_bytes = _read_footer(fs, path)
    key = COLUMN_MAP["obs"]["event_key"]
    mkey = COLUMN_MAP["meta"]["event_key"]
    emin, emax = _rg_stats(md, key)
    sel, sampled = cluster_select(pool, emin, emax, n_per_class, seed)
    del pool
    log.info("Seçilen olaylar: %s", sel["cls"].value_counts().to_dict())
    wanted = locate_row_groups(sel[mkey], emin, emax)
    planned = _planned_bytes(md, wanted, OBS_COLUMNS)
    log.info("Okunacak row group: %d, tahmini %.1f MB", len(wanted), planned / 1e6)

    ec = COLUMN_MAP["epoch"]
    ep = pq.read_table(epoch_path, columns=[ec["epoch_key"], ec["time"]]).to_pandas()
    bjd = np.full(int(ep[ec["epoch_key"]].max()) + 1, np.nan)
    bjd[ep[ec["epoch_key"]].to_numpy()] = ep[ec["time"]].to_numpy()
    sel_by_id = sel.set_index(mkey, drop=False)

    writer = _CacheWriter(out_path)
    written = [0]

    def on_events(tbl: pa.Table, done):
        obs = tbl.to_pandas()
        obs[ec["time"]] = bjd[obs[COLUMN_MAP["obs"]["epoch_key"]].to_numpy()]
        sub = sel_by_id.loc[done].reset_index(drop=True)
        lcs, labels = to_internal(obs, sub)
        written[0] += len(lcs)
        writer.add(lcs, labels, ml_truth(sub))

    t_fetch = time.time()
    try:
        obs_bytes = _stream_fetch(fs, path, md, wanted, OBS_COLUMNS, key, on_events)
        if written[0] != len(sel):
            raise RuntimeError(f"Gözlemi okunamayan olay var: {written[0]}/{len(sel)}")
        writer.close({"sampling": "cluster_row_groups", "seed": seed, "n_per_class": n_per_class,
                      "revision": revision, "excluded": excluded, "sampled_row_groups": sampled,
                      "fetched_row_groups": sorted(int(r) for r in wanted)})
    except BaseException:
        writer.abort()
        raise
    LAST_FETCH_STATS.clear()
    LAST_FETCH_STATS.update({
        "kind": "subset", "n_events": written[0],
        "class_counts": {k.value: int(v) for k, v in sel["cls"].value_counts().items()},
        "excluded": excluded,
        "n_row_groups": len(wanted), "planned_bytes": planned, "obs_bytes": int(obs_bytes),
        "footer_bytes": int(footer_bytes), "fetch_seconds": time.time() - t_fetch,
        "meta_bytes": os.path.getsize(meta_path) + os.path.getsize(epoch_path),
        "cache_bytes": os.path.getsize(out_path), "total_seconds": time.time() - t_start,
        "peak_rss_bytes": _peak_rss(),
    })
    log.info("load_subset ölçümü: %s", LAST_FETCH_STATS)


def _build_false_positives(out_path: Path, n: int, seed: int, cache_dir: Path,
                           repo_id: str, revision: str) -> None:
    t_start = time.time()
    cm = COLUMN_MAP["fp_meta"]
    raw = cache_dir / "raw" / f"fp_{revision[:8]}"
    meta_path = hf_hub_download(repo_id, FP_META_FILE, repo_type="dataset", revision=revision, local_dir=raw)
    meta = pq.read_table(meta_path).to_pandas()
    sel = select_false_positives(meta, n, seed)
    sel_by_name = sel.set_index(cm["event_id"], drop=False)

    fs = HfFileSystem()
    key = COLUMN_MAP["fp_obs"]["event_id"]
    writer = _CacheWriter(out_path)
    written = [0]

    def on_events(tbl: pa.Table, done):
        sub = sel_by_name.loc[done].reset_index(drop=True)
        lcs, labels = fp_to_internal(tbl.to_pandas(), sub)
        written[0] += len(lcs)
        writer.add(lcs, labels, fp_truth(sub))

    obs_bytes = footer_bytes = n_rg = planned = 0
    fetched: dict[str, list[int]] = {}
    t_fetch = time.time()
    try:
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
            wanted = dict(wanted)
            planned += _planned_bytes(md, wanted, FP_COLUMNS)
            obs_bytes += _stream_fetch(fs, path, md, wanted, FP_COLUMNS, key, on_events)
            n_rg += len(wanted)
            fetched[vartype] = sorted(wanted)
        if written[0] != len(sel):
            raise RuntimeError(f"Eğrisi okunamayan nesne var: {written[0]}/{len(sel)}")
        writer.close({"sampling": "random_objects", "seed": seed, "n": n, "revision": revision,
                      "fetched_row_groups": fetched})
    except BaseException:
        writer.abort()
        raise
    LAST_FETCH_STATS.clear()
    LAST_FETCH_STATS.update({
        "kind": "false_positives", "n_events": written[0],
        "vartype_counts": sel[cm["label"]].value_counts().to_dict(),
        "n_row_groups": n_rg, "planned_bytes": int(planned), "obs_bytes": int(obs_bytes),
        "footer_bytes": int(footer_bytes), "fetch_seconds": time.time() - t_fetch,
        "meta_bytes": os.path.getsize(meta_path), "cache_bytes": os.path.getsize(out_path),
        "total_seconds": time.time() - t_start, "peak_rss_bytes": _peak_rss(),
    })
    log.info("load_false_positives ölçümü: %s", LAST_FETCH_STATS)


def _ensure_subset(n_per_class, seed, cache_dir, repo_id, revision) -> Path:
    cache_dir = Path(cache_dir)
    out = subset_cache_path(cache_dir, revision, n_per_class, seed)
    if not _cache_ok(out):
        _build_subset(out, n_per_class, seed, cache_dir, repo_id, revision)
    return out


def _ensure_false_positives(n, seed, cache_dir, repo_id, revision) -> Path:
    cache_dir = Path(cache_dir)
    out = fp_cache_path(cache_dir, revision, n, seed)
    if not _cache_ok(out):
        _build_false_positives(out, n, seed, cache_dir, repo_id, revision)
    return out


def load_subset(n_per_class: int = 1500, seed: int = 0,
                cache_dir: Path = Path("data/microlens/cache"),
                repo_id: str = REPO_ML, revision: str = REVISION,
                ) -> tuple[list[MLLightCurve], list[MLLabel]]:
    """Sınıf başına n_per_class olayı küme örneklemesiyle seçer, yalnızca örneklenen
    row group'ları okur, iç şemayı önbelleğe yazar ve listeler olarak döndürür.

    Önbellek varsa ağ kullanılmaz. Bu revizyonda BINARY_STAR adayı yoktur.
    Büyük n için `iter_subset` kullanın (tüm eğrileri belleğe almaz).
    """
    return _load_cache(_ensure_subset(n_per_class, seed, cache_dir, repo_id, revision))


def iter_subset(n_per_class: int = 1500, seed: int = 0,
                cache_dir: Path = Path("data/microlens/cache"),
                repo_id: str = REPO_ML, revision: str = REVISION):
    """`load_subset` ile aynı alt küme. Olayları tek tek (MLLightCurve, MLLabel) verir."""
    yield from iter_cached(_ensure_subset(n_per_class, seed, cache_dir, repo_id, revision))


def load_false_positives(n: int = 1500, seed: int = 0,
                         cache_dir: Path = Path("data/microlens/cache"),
                         repo_id: str = REPO_FP, revision: str = REVISION_FP,
                         ) -> tuple[list[MLLightCurve], list[MLLabel]]:
    """FalsePositives'ten n eğri seçer (seed'li), yalnızca onların row group'larını
    okur. Hepsi VARIABLE_OR_ARTIFACT. Önbellek varsa ağ kullanılmaz."""
    return _load_cache(_ensure_false_positives(n, seed, cache_dir, repo_id, revision))


def iter_false_positives(n: int = 1500, seed: int = 0,
                         cache_dir: Path = Path("data/microlens/cache"),
                         repo_id: str = REPO_FP, revision: str = REVISION_FP):
    """`load_false_positives` ile aynı küme. Eğrileri tek tek verir."""
    yield from iter_cached(_ensure_false_positives(n, seed, cache_dir, repo_id, revision))
