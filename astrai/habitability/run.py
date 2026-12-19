"""Çalıştırıcı: katalog -> JWST birleştirme -> seviyeler -> Parquet + Markdown.

    python -m astrai.habitability.run [--refresh] [--seed 0] [--out data/habitability]
                                      [--cache data/habitability/pscomppars.csv]

``--out`` yalnızca çıktıların (tiers.parquet, tiers_summary.md) klasörüdür; katalog önbelleği
``--cache`` ile ayrıca verilir (varsayılan data/habitability/pscomppars.csv).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from astrai.habitability.catalog import DEFAULT_CACHE, fetch_pscomppars
from astrai.habitability.jwst import load_jwst
from astrai.habitability.tiers import Tier, assess

JWST_YAML = Path("data/jwst_atmosphere_results.yaml")

WARNING = ("Bu seviyeler atmosfer karakterizasyonu önceliğidir; hiçbir gezegen için yüzey koşulu "
           "ya da biyolojik bir sonuç ifade etmez.")

NOTES = [
    "Hata payı olmayan girdilerden (nokta değer; `no_uncertainty:<sütun>` etiketi) hesaplanan "
    "0.00 ya da 1.00 olasılıklar bir basamak fonksiyonunun sonucudur; kesinlik anlamına gelmez.",
    "Arşivin kendi hesapladığı değerler ölçüm sayılmaz: hesaplanmış yarıçap (`rade_calculated`), "
    "sınır değerli yarıçap (`rade_limit`), üst/alt sınır kütle (`mass_upper_limit`, "
    "`mass_lower_limit`) ve kütle-yarıçap ilişkisinden gelen kütle (`mass_from_mr`) kullanılmaz.",
    "TSM ve ESM yalnızca geçiş yapan gezegenler için hesaplanır; geçiş yapmayanlar "
    "`non_transiting` etiketi taşır ve `jwst_observable` olamaz.",
]


def run_all(df: pd.DataFrame, jwst: dict, seed: int = 0) -> pd.DataFrame:
    """Her satır için ``assess``; sonuç tablosu girdi sırasını korur."""
    rows = []
    for _, row in df.iterrows():
        a = assess(row, jwst.get(str(row["pl_name"])), seed=seed)
        rows.append({
            "pl_name": a.pl_name,
            "tier": a.tier.code,
            "tier_tr": a.tier.tr,
            "p_hz_cons": a.p_hz_cons,
            "p_hz_opt": a.p_hz_opt,
            "p_rocky": a.p_rocky,
            "p_subneptune": a.p_subneptune,
            "tsm": a.tsm,
            "esm": a.esm,
            "jwst_observable": bool(a.jwst_observable),
            "jwst_result": None if a.jwst is None else a.jwst.get("result"),
            "jwst_verified": None if a.jwst is None else a.jwst.get("verified"),
            "flags": ";".join(sorted(a.flags)),
            "reasons": " | ".join(a.reasons),
            "checks": json.dumps([c.to_dict() for c in a.checks], ensure_ascii=False),
        })
    return pd.DataFrame(rows)


def _num(x, nd=2) -> str:
    return "ölçülmedi" if x is None or pd.isna(x) else f"{x:.{nd}f}"


def _cell(s) -> str:
    return str(s).replace("|", "/").replace("\n", " ")


def _table(sub: pd.DataFrame) -> list[str]:
    if sub.empty:
        return ["(yok)", ""]
    lines = ["| Ad | P(HZ muhafazakâr) | P(kayalık) | TSM | ESM | Etiketler | Gerekçe |",
             "| --- | --- | --- | --- | --- | --- | --- |"]
    for _, r in sub.iterrows():
        lines.append(f"| {_cell(r["pl_name"])} | {_num(r["p_hz_cons"])} | {_num(r["p_rocky"])} | "
                     f"{_num(r["tsm"], 1)} | {_num(r["esm"], 1)} | {_cell(r["flags"])} | {_cell(r["reasons"])} |")
    return [*lines, ""]


def build_summary(out: pd.DataFrame, fetched_at: str | None, unverified: list[dict]) -> str:
    lines = ["# Atmosfer karakterizasyonu önceliği: özet", "",
             f"Katalog çekme tarihi: {fetched_at or 'bilinmiyor'}", "",
             WARNING, "", *[f"- {n}" for n in NOTES], "", f"Toplam gezegen: {len(out)}", "", "## Seviye sayıları", "",
             "| Seviye | Anlam | Sayı |", "| --- | --- | --- |"]
    counts = out["tier"].value_counts()
    for t in Tier:
        lines.append(f"| {t.code} | {t.tr} | {int(counts.get(t.code, 0))} |")
    lines += ["", "## T3: Kayalık HZ adayı", ""]
    lines += _table(out[out["tier"] == "T3"])
    lines += ["## T4: JWST atmosfer kısıtı mevcut", ""]
    lines += _table(out[out["tier"] == "T4"])
    lines += ["## Kaynağı doğrulanmamış JWST kayıtları", "",
              "Bu kayıtlar ayrıca listelenir ve T4 seviyesini belirlemez.", ""]
    if unverified:
        for rec in unverified:
            lines.append(f"- {_cell(rec['planet'])}: {_cell(rec.get('note', ''))}")
    else:
        lines.append("(yok)")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--refresh", action="store_true", help="kataloğu arşivden yeniden çek")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", type=Path, default=Path("data/habitability"),
                    help="çıktı klasörü (tiers.parquet, tiers_summary.md)")
    ap.add_argument("--cache", type=Path, default=DEFAULT_CACHE,
                    help="katalog önbelleği (CSV); --out bunu değiştirmez")
    ap.add_argument("--jwst", type=Path, default=JWST_YAML)
    args = ap.parse_args(argv)

    cache = args.cache
    df = fetch_pscomppars(cache=cache, refresh=args.refresh)
    jwst = load_jwst(args.jwst, df["pl_name"])
    out = run_all(df, jwst, seed=args.seed)

    args.out.mkdir(parents=True, exist_ok=True)
    parquet_path = args.out / "tiers.parquet"
    summary_path = args.out / "tiers_summary.md"
    out.to_parquet(parquet_path, index=False)
    meta_path = cache.with_suffix(".meta.json")
    fetched = json.loads(meta_path.read_text(encoding="utf-8")).get("fetched_at") if meta_path.exists() else None
    unverified = [r for r in jwst.values() if r.get("verified") is not True]
    summary_path.write_text(build_summary(out, fetched, unverified), encoding="utf-8")
    print(out["tier"].value_counts().sort_index().to_string())
    print(f"katalog: {cache}\nyazıldı: {parquet_path}\nyazıldı: {summary_path}")


if __name__ == "__main__":
    main()
