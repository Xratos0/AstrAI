import io
import re
import sys
import urllib.parse
import numpy as np
import pandas as pd
import requests

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def normalize_target_name(name):
    if not name:
        return ""
    clean = str(name).strip()
    # "kepler 10" -> "Kepler-10", "wasp 12" -> "WASP-12", "koi 72" -> "KOI-72", "toi 700" -> "TOI-700"
    clean = re.sub(
        r'^(kepler|wasp|koi|toi|tic|k2|hat-p|hd|gj)\s*[-_ ]\s*(\d+)(.*)$',
        lambda m: f"{m.group(1).title() if m.group(1).lower() == 'kepler' else m.group(1).upper()}-{m.group(2)}{m.group(3)}",
        clean,
        flags=re.IGNORECASE
    )
    return clean


def query_tic(name):
    """TESS Input Catalog'dan (Kepler alanını da kapsar) en yakın yıldızın parametreleri. Bulunamazsa None."""
    try:
        from astroquery.mast import Catalogs
        tab = Catalogs.query_object(name, catalog="TIC", radius=0.0006)  # ~2 yay saniyesi
        if tab is None or len(tab) == 0:
            return None
        df = tab.to_pandas().sort_values("dstArcSec")
        row = df.iloc[0]
        teff = float(row.get("Teff")) if pd.notna(row.get("Teff")) else None
        if not teff or teff < 2000:
            return None
        rad = float(row["rad"]) if pd.notna(row.get("rad")) and float(row["rad"]) > 0.05 else None
        logg = float(row["logg"]) if pd.notna(row.get("logg")) else None
        mass = float(row["mass"]) if pd.notna(row.get("mass")) and float(row["mass"]) > 0.05 else None
        if mass is None and logg is not None and rad is not None:
            mass = float(np.clip((10.0 ** (logg - 4.437)) * rad ** 2, 0.08, 10.0))
        return {"teff_k": teff, "radius_srad": rad, "mass_smass": mass, "logg": logg, "tic_id": str(row.get("ID"))}
    except Exception as e:
        print(f"[!] TIC sorgu uyarısı ({e}).")
        return None


def _apply_tic(stellar_info, name):
    tic = query_tic(name)
    if not tic:
        return False
    for key in ("teff_k", "radius_srad", "mass_smass", "logg"):
        if tic.get(key):
            stellar_info[key] = float(tic[key])
    stellar_info["source"] = f"TESS Input Catalog (TIC {tic.get('tic_id')})"
    stellar_info["is_fallback"] = False
    print(f"-> TIC'ten alındı: Teff = {stellar_info['teff_k']:.0f} K | R* = {stellar_info['radius_srad']:.3f} R_sun")
    return True


def get_stellar_parameters(target_name="Kepler-10", blind=False):
    """
    Hedef yıldızın parametrelerini (Teff, R*, log g, M*) NASA Exoplanet Archive
    pscomppars (Composite Parameters) tablosundan dinamik olarak çeker.
    Eksik sütunları filtreler ve fallback durumunu açık bir bayrakla (is_fallback) bildirir.
    blind=True: ölçüt (benchmark) modu. pscomppars (onaylı gezegen tablosu) hiç sorgulanmaz,
    doğrudan TESS Input Catalog kullanılır; known_planets her zaman [] kalır.
    """
    clean_name = normalize_target_name(target_name)
    # Eğer kullanıcı gezegen harfiyle girdiyse (örn. "Kepler-10 b"), yıldız adını da ayıkla
    base_host = re.sub(r'\s+[b-zB-Z]$', '', clean_name).strip()

    print(f"\n[NASA/ESA API] Hedef yıldız parametreleri taranıyor: {clean_name} (Kök: {base_host})...")

    stellar_info = {
        "source": "Standart Güneş Modeli (Fallback - Katalogda Bulunamadı)",
        "star_name": base_host,
        "teff_k": 5778.0,
        "radius_srad": 1.0,
        "mass_smass": 1.0,
        "logg": 4.44,
        "parallax_mas": 10.0,
        "is_fallback": True,
        "known_planets": [],
    }

    headers = {"User-Agent": "AstrAI-Research/2.0 (Autonomous Exoplanet Lab)"}

    if blind:
        print("-> [KÖR MOD] pscomppars atlandı; yalnızca TESS Input Catalog kullanılıyor.")
        try:
            if not _apply_tic(stellar_info, clean_name):
                print("-> [UYARI] TIC'te bulunamadı. Standart Güneş referansı (Fallback) devrede.")
        except Exception as e:
            print(f"[!] TIC sorgu uyarısı ({e}). Standart Güneş referansı (Fallback) devrede.")
        return stellar_info

    try:
        safe_host = base_host.replace("'", "''")
        alt_host = safe_host.replace("-", " ") if "-" in safe_host else safe_host.replace(" ", "-")

        # 1. Öncelik: pscomppars (Konsensüs Birleştirilmiş Tablo - NaN oranı çok daha düşüktür)
        query = (
            f"select pl_name, hostname, pl_orbper, st_teff, st_rad, st_mass, st_logg, sy_plx "
            f"from pscomppars "
            f"where lower(hostname) = '{safe_host.lower()}' "
            f"or lower(hostname) = '{alt_host.lower()}' "
            f"or lower(pl_name) = '{clean_name.lower()}' "
            f"or lower(pl_name) like '{safe_host.lower()} %'"
        )
        encoded_query = urllib.parse.quote(query)
        url = f"https://exoplanetarchive.ipac.caltech.edu/TAP/sync?query={encoded_query}&format=csv"

        resp = requests.get(url, headers=headers, timeout=12)

        if resp.status_code == 200 and len(resp.text.strip()) > 0:
            df = pd.read_csv(io.StringIO(resp.text))
            if len(df) > 0:
                # Tam eşleşen satırları filtrele ve en az NaN içeren satırı seç
                lower_host = base_host.lower()
                lower_alt = alt_host.lower()
                exact_mask = (
                    (df['hostname'].astype(str).str.lower() == lower_host) |
                    (df['hostname'].astype(str).str.lower() == lower_alt)
                )
                sub_df = df[exact_mask].copy() if exact_mask.any() else df.copy()
                if "pl_orbper" in sub_df.columns:
                    stellar_info["known_planets"] = [
                        {"pl_name": str(r["pl_name"]), "pl_orbper": float(r["pl_orbper"])}
                        for _, r in sub_df.iterrows() if pd.notna(r.get("pl_orbper"))
                    ]

                # st_teff ve st_rad dolu olan satırlara öncelik ver
                sub_df['valid_score'] = (
                    sub_df['st_teff'].notna().astype(int) +
                    sub_df['st_rad'].notna().astype(int) +
                    sub_df['st_logg'].notna().astype(int) +
                    sub_df['st_mass'].notna().astype(int)
                )
                sub_df = sub_df.sort_values(by='valid_score', ascending=False)
                row = sub_df.iloc[0]

                if pd.notna(row.get('st_teff')) and float(row['st_teff']) > 1000:
                    stellar_info["teff_k"] = float(row['st_teff'])
                if pd.notna(row.get('st_rad')) and float(row['st_rad']) > 0.05:
                    stellar_info["radius_srad"] = float(row['st_rad'])
                if pd.notna(row.get('st_logg')) and float(row['st_logg']) > 0.5:
                    stellar_info["logg"] = float(row['st_logg'])
                if pd.notna(row.get('st_mass')) and float(row['st_mass']) > 0.05:
                    stellar_info["mass_smass"] = float(row['st_mass'])
                else:
                    # Kütle yoksa logg ve R* üzerinden hesapla: M = 10^(logg - 4.437) * R^2
                    calc_m = (10.0 ** (stellar_info["logg"] - 4.437)) * (stellar_info["radius_srad"] ** 2)
                    stellar_info["mass_smass"] = float(np.clip(calc_m, 0.08, 10.0))

                if pd.notna(row.get('sy_plx')) and float(row['sy_plx']) > 0:
                    stellar_info["parallax_mas"] = float(row['sy_plx'])

                stellar_info["star_name"] = str(row.get('hostname', base_host))
                stellar_info["source"] = f"NASA Exoplanet Archive ({stellar_info['star_name']})"
                stellar_info["is_fallback"] = False

                print(
                    f"-> NASA Kataloğundan Doğrulandı: Teff = {stellar_info['teff_k']:.0f} K | "
                    f"R* = {stellar_info['radius_srad']:.3f} R_sun | "
                    f"M* = {stellar_info['mass_smass']:.3f} M_sun | logg = {stellar_info['logg']:.2f}"
                )
                return stellar_info

        print("-> Hedef NASA pscomppars (onaylı gezegen) tablosunda yok. TESS Input Catalog deneniyor...")
        if not _apply_tic(stellar_info, clean_name):
            print("-> [UYARI] TIC'te de bulunamadı. Standart Güneş referansı (Fallback) devrede.")
        return stellar_info

    except Exception as e:
        print(f"[!] NASA API sorgu uyarısı ({e}). TESS Input Catalog deneniyor...")
        if not _apply_tic(stellar_info, clean_name):
            print("-> [UYARI] Standart Güneş referansı (Fallback) devrede.")
        return stellar_info


if __name__ == "__main__":
    print(get_stellar_parameters("kepler 10"))
    print(get_stellar_parameters("WASP-12"))