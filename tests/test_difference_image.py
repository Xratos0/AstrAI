"""Fark görüntüsü (difference image) centroid testi: sentetik piksel küpleri, ağ yok."""
import os
from types import SimpleNamespace

import numpy as np
import pytest

import transit_analyzer as ta
import vetting
from synth import make_lc, make_tpf_cubes, with_centroids

P, T0, DUR = 3.0, 1.3, 3.0 / 24.0
SUN = {"teff_k": 5778.0, "radius_srad": 1.0, "mass_smass": 1.0, "logg": 4.44, "is_fallback": False}


def _run(cubes, mission="Kepler"):
    return ta.difference_image_test(cubes, P, T0, DUR, mission)


# ---------- algoritma ----------

def test_background_eclipse_is_flagged():
    res = _run(make_tpf_cubes(on="neighbor", depth_total=1e-3))
    assert res["status"].startswith("ŞÜPHELİ")
    assert res["offset_arcsec"] == pytest.approx(8.0, abs=1.5)  # 2 px × 3.98"
    assert res["z"] > 5
    assert res["quarters_used"] == 4
    assert res["method"] == "difference_image"


def test_planet_on_target_is_clean():
    res = _run(make_tpf_cubes(on="target", depth_total=1e-3))
    assert res["status"].startswith("TEMİZ")
    assert res["offset_arcsec"] < 1.0
    assert res["quarters_used"] == 4


def test_low_snr_is_untested():
    # Geçiş-içi kadans yok (veri geçişi kapsamıyor) ya da hiç küp yok -> karar verilemez.
    # Not: sabit 3σ kapısı 121 pikselin maksimumuna uygulandığından saf gürültü bile genelde
    # snr_q ≥ 3 verir; bu yüzden "sığ geçiş" dalı TEST EDİLEMEDİ değil TEMİZ döner (aşağıdaki test).
    cubes = make_tpf_cubes(on="target", depth_total=1e-3, baseline=1.0)
    cubes = [cubes[0], cubes[2], cubes[3]]  # 1 günlük küpler; geçişler (t=1.3, 4.3) yalnızca 2. küpte
    res = _run(cubes)
    assert res["status"].startswith("TEST EDİLEMEDİ")
    assert res["offset_arcsec"] is None and res["z"] is None and res["quarters_used"] == 0
    assert _run([])["status"].startswith("TEST EDİLEMEDİ")


@pytest.mark.parametrize("seed", range(4))
def test_very_shallow_transit_is_not_flagged(seed):
    res = _run(make_tpf_cubes(on="target", depth_total=1e-7, seed=seed))
    assert not res["status"].startswith("ŞÜPHELİ")


def test_rotating_offsets_do_not_cancel():
    # Komşu her çeyrekte farklı yönde: işaretli (vektörel) ortalama sıfıra yaklaşır, büyüklük ortalaması yaklaşmaz
    cubes = make_tpf_cubes(on="neighbor", depth_total=1e-3)
    singles = [_run([c])["offset_arcsec"] for c in cubes]
    assert all(s > 6.0 for s in singles)
    res = _run(cubes)
    assert res["offset_arcsec"] > 6.0
    assert res["status"].startswith("ŞÜPHELİ")


def test_tess_uses_tess_scale():
    res = _run(make_tpf_cubes(on="neighbor", depth_total=1e-3), mission="TESS")
    assert res["offset_arcsec"] == pytest.approx(2.0 * 21.0, rel=0.2)
    assert res["status"].startswith("ŞÜPHELİ")


def test_nan_pixels_and_frames_are_tolerated():
    cubes = make_tpf_cubes(on="neighbor", depth_total=1e-3)
    for c in cubes:
        c["flux"][:, 0, :] = np.nan  # ölü sütun/satır
        c["flux"][::50] = np.nan     # boş kareler
        c["time"] = c["time"].copy()
        c["time"][::97] = np.nan
    res = _run(cubes)
    assert res["status"].startswith("ŞÜPHELİ")


# ---------- analyze_segments entegrasyonu ----------

def _hj():
    return with_centroids(make_lc(3.0, 0.01, 3.0, seed=1), period=3.0)


def test_provider_suspect_overrides_light_curve_centroid():
    calls = []

    def provider(period, t0, duration):
        calls.append((period, t0, duration))
        return {"status": "ŞÜPHELİ (Fark görüntüsü ofseti 8.0\")", "offset_arcsec": 8.0, "z": 40.0,
                "quarters_used": 4, "method": "difference_image"}

    res = ta.analyze_segments([_hj()], "Kepler", "SYN", dict(SUN), fast=True, centroid_provider=provider)
    assert len(calls) == 1 and calls[0][0] == pytest.approx(3.0, rel=1e-3)
    assert res["centroid_status"].startswith("ŞÜPHELİ")
    assert res["centroid_method"] == "difference_image"
    assert res["centroid_offset_arcsec"] == 8.0 and res["centroid_z"] == 40.0
    ml = {"planet_prob": 95.0, "estimated_radius_earth": 11.0}
    assert vetting.decide(res, ml)["status"] == "SAHTE POZİTİF ŞÜPHESİ"


def test_provider_untested_keeps_light_curve_centroid():
    def provider(period, t0, duration):
        return {"status": "TEST EDİLEMEDİ (piksel verisi yok)", "offset_arcsec": None, "z": None,
                "quarters_used": 0, "method": "difference_image"}

    res = ta.analyze_segments([_hj()], "Kepler", "SYN", dict(SUN), fast=True, centroid_provider=provider)
    assert res["centroid_status"].startswith("TEMİZ")  # ışık eğrisi sonucu korunur
    assert res["centroid_method"] == "light_curve"
    assert res["centroid_offset_arcsec"] is None and res["centroid_z"] is None
    # JSONL için yeni alanlar
    assert res["t0"] == pytest.approx(1.3, abs=0.01)
    assert res["a_rs"] > 1 and res["a_rs_prior"] > 1
    assert 0 < res["ses_mes"] < 1
    assert res["n_transits"] >= 100


def test_provider_exception_does_not_crash_analysis():
    def provider(period, t0, duration):
        raise RuntimeError("MAST zaman aşımı")

    res = ta.analyze_segments([_hj()], "Kepler", "SYN", dict(SUN), fast=True, centroid_provider=provider)
    assert res["detected"]
    assert res["centroid_status"].startswith("TEMİZ")
    assert res["centroid_method"] == "light_curve"


# ---------- load_tpf_cubes (sahte lightkurve, ağ yok) ----------

class _FakeTPF:
    def __init__(self, q, path):
        self.path = path
        self.time = SimpleNamespace(value=np.arange(20.0) + 100.0 * q)
        self.flux = SimpleNamespace(value=np.ones((20, 3, 4)))
        self.wcs = SimpleNamespace(all_world2pix=lambda coords, origin: np.array([[1.5, 2.0]]))
        self.ra, self.dec = 290.0, 44.0
        self.hdu = SimpleNamespace(close=lambda: None)


class _FakeSearch:
    def __init__(self, quarters, rec):
        self.table = {"sequence_number": np.array(quarters)}
        self.rows = [SimpleNamespace(download=self._downloader(q, rec)) for q in quarters]

    @staticmethod
    def _downloader(q, rec):
        def download(quality_bitmask="default", download_dir=None, **kw):
            rec["downloads"].append((q, quality_bitmask))
            os.makedirs(download_dir, exist_ok=True)
            path = os.path.join(download_dir, f"kplr_q{q}.fits")
            with open(path, "wb") as fh:
                fh.write(b"x")
            rec["paths"].append(path)
            return _FakeTPF(q, path)
        return download

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, i):
        return self.rows[i]


@pytest.fixture
def fake_lk(monkeypatch):
    rec = {"downloads": [], "paths": [], "search": []}

    def install(quarters):
        def search(target, **kw):
            rec["search"].append((target, kw))
            return _FakeSearch(quarters, rec)
        monkeypatch.setattr(ta.lk, "search_targetpixelfile", search)
        return rec
    return install


def test_load_tpf_cubes_one_quarter_per_season_and_files_deleted(fake_lk, tmp_path):
    rec = fake_lk([1, 9, 2, 3, 6, 4, 5, 17])
    cubes = ta.load_tpf_cubes("KIC 1", "Kepler", download_dir=str(tmp_path))
    assert [q for q, _ in rec["downloads"]] == [2, 3, 4, 5]  # Q1 yok; her mevsimden (q % 4) ilk çeyrek
    assert all(bm == "default" for _, bm in rec["downloads"])
    assert rec["search"][0][1].get("cadence") == "long"
    assert len(cubes) == 4
    assert cubes[0]["flux"].shape == (20, 3, 4) and cubes[0]["target_xy"] == pytest.approx((1.5, 2.0))
    assert not any(os.path.exists(p) for p in rec["paths"])  # küpe çevrilince silindi


def test_load_tpf_cubes_own_temp_dir_is_removed(fake_lk, tmp_path, monkeypatch):
    rec = fake_lk([2, 6, 10, 3])
    own = tmp_path / "own"
    monkeypatch.setattr(ta.tempfile, "mkdtemp", lambda *a, **k: (own.mkdir(), str(own))[1])
    cubes = ta.load_tpf_cubes("KIC 1", "Kepler")
    assert [q for q, _ in rec["downloads"]] == [2, 3]  # yalnızca iki mevsim mevcut
    assert len(cubes) == 2
    assert not own.exists()


def test_load_tpf_cubes_tess_first_four_sectors(fake_lk, tmp_path):
    rec = fake_lk([14, 15, 40, 41, 54, 55])
    cubes = ta.load_tpf_cubes("TIC 1", "TESS", download_dir=str(tmp_path))
    assert [q for q, _ in rec["downloads"]] == [14, 15, 40, 41]
    assert len(cubes) == 4


def test_sequence_numbers_fall_back_to_mission_name():
    # Gerçek MAST Kepler sonuçlarında sequence_number maskeli gelir
    search = _FakeSearch([0, 0, 0], {"downloads": [], "paths": []})
    search.table = {"sequence_number": np.ma.masked_all(3, dtype=int),
                    "mission": ["Kepler Quarter 01", "Kepler Quarter 05", "Kepler Quarter 17"]}
    assert ta._sequence_numbers(search) == [1, 5, 17]
