import json

import pandas as pd
import pytest

from astrai.habitability import catalog
from astrai.habitability.catalog import COLUMNS, fetch_pscomppars


def test_reads_cache_without_network(tmp_path, monkeypatch):
    cache = tmp_path / "pscomppars.csv"
    row = {c: 1.0 for c in COLUMNS}
    row["pl_name"] = "A b"
    pd.DataFrame([row]).to_csv(cache, index=False)

    def boom(*a, **k):
        raise AssertionError("ağ çağrısı yapılmamalı")

    monkeypatch.setattr(catalog.requests, "get", boom)
    df = fetch_pscomppars(cache=cache)
    assert list(df["pl_name"]) == ["A b"]


def test_old_cache_missing_columns_raises_with_refresh_hint(tmp_path, monkeypatch):
    # Yeni sütunlardan önce yazılmış önbellek sessizce okunmamalı (row.get -> None hatası)
    cache = tmp_path / "pscomppars.csv"
    old = [c for c in COLUMNS if c not in ("tran_flag", "pl_rade_reflink", "pl_radelim", "pl_bmasselim")]
    pd.DataFrame([{c: 1.0 for c in old}]).to_csv(cache, index=False)
    monkeypatch.setattr(catalog.requests, "get",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("ağ yok")))
    with pytest.raises(ValueError, match="--refresh") as e:
        fetch_pscomppars(cache=cache)
    assert "tran_flag" in str(e.value)


def test_fetch_writes_cache_and_meta(tmp_path, monkeypatch):
    cache = tmp_path / "sub" / "pscomppars.csv"

    class Resp:
        text = ",".join(COLUMNS) + "\n" + ",".join(
            "Msini" if c == "pl_bmassprov" else "1" for c in COLUMNS) + "\n"

        def raise_for_status(self):
            pass

    monkeypatch.setattr(catalog.requests, "get", lambda *a, **k: Resp())
    df = fetch_pscomppars(cache=cache)
    assert df.loc[0, "pl_bmassprov"] == "Msini"
    meta = json.loads(cache.with_suffix(".meta.json").read_text(encoding="utf-8"))
    assert "fetched_at" in meta and meta["rows"] == 1


def test_columns_listed():
    assert COLUMNS[0] == "pl_name" and COLUMNS[-1] == "disc_facility"
    assert len(COLUMNS) == 36
    assert {"tran_flag", "pl_rade_reflink", "pl_radelim", "pl_bmasselim"} <= set(COLUMNS)


@pytest.mark.live
def test_fetch_has_columns(tmp_path):
    df = fetch_pscomppars(cache=tmp_path / "p.csv", refresh=True)
    assert set(COLUMNS) <= set(df.columns)
    assert len(df) > 5000


class _Resp:
    def __init__(self, text):
        self.text = text

    def raise_for_status(self):
        pass


@pytest.mark.parametrize("body", [
    "<html><body>Error</body></html>",
    "",
    "pl_name,pl_rade\n",
    "pl_name,pl_rade\nA b,1.0\n",  # sütunlar eksik
])
def test_bad_body_raises_and_leaves_no_files(tmp_path, monkeypatch, body):
    monkeypatch.setattr(catalog.requests, "get", lambda *a, **k: _Resp(body))
    cache = tmp_path / "pscomppars.csv"
    with pytest.raises(ValueError):
        fetch_pscomppars(cache=cache)
    assert list(tmp_path.iterdir()) == []


def test_http_error_propagates_no_files(tmp_path, monkeypatch):
    class Bad(_Resp):
        def raise_for_status(self):
            raise catalog.requests.HTTPError("500")

    monkeypatch.setattr(catalog.requests, "get", lambda *a, **k: Bad(""))
    with pytest.raises(catalog.requests.HTTPError):
        fetch_pscomppars(cache=tmp_path / "pscomppars.csv")
    assert list(tmp_path.iterdir()) == []


def test_request_params(tmp_path, monkeypatch):
    seen = {}
    header = ",".join(COLUMNS)

    def fake(url, params=None, **k):
        seen.update(url=url, params=params)
        return _Resp(header + "\n" + ",".join(["1"] * len(COLUMNS)) + "\n")

    monkeypatch.setattr(catalog.requests, "get", fake)
    fetch_pscomppars(cache=tmp_path / "p.csv")
    assert "from pscomppars" in seen["params"]["query"]
    assert seen["params"]["format"] == "csv"
    assert seen["url"].endswith("/TAP/sync")
