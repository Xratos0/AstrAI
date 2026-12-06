"""Demo hedefleri için gerçek hattı bir kez çalıştırıp `demo/<slug>/` paketlerini üretir.

Kullanım: python -m scripts.build_demo [--only SLUG ...] [--force] [--with-llm]
Betik devam ettirilebilir: package.json zaten varsa hedef atlanır (Gemini kotası boşa gitmesin).
Dil modeli metni varsayılan olarak üretilmez (paket `llm=null` yazılır); `--with-llm` ile açılır.
"""
import argparse
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from api.package import build_package, to_json

DEMO_DIR = Path(__file__).resolve().parent.parent / "demo"

DEMO_TARGETS = [
    {"slug": "kepler-10", "query": "Kepler-10", "role": "small_rocky", "expect": {"known_planet"}},
    {"slug": "kepler-7", "query": "Kepler-7", "role": "hot_jupiter", "expect": {"known_planet"}},
    {"slug": "kepler-22", "query": "Kepler-22", "role": "long_period", "expect": {"known_planet"}},
    {"slug": "koi-754", "query": "KIC 10848459", "role": "eclipsing_binary",
     "expect": {"false_positive", "fp_suspect"}},
    {"slug": "koi-1811", "query": "KIC 3966262", "role": "background_source",
     "expect": {"fp_suspect", "false_positive"}},
    {"slug": "k08030", "query": "KIC 10730250", "role": "candidate", "expect": {"candidate"}},
]


def _run_pipeline(query):
    """Gerçek hat; app.run_astrai_pipeline ile aynı sıra, Gradio'suz. LLM burada çağrılmaz."""
    # Ağır modüller tembel içe aktarılır (birim testler hızlı ve ağsız kalsın)
    from catalog_engine import get_stellar_parameters, normalize_target_name
    from transit_analyzer import analyze_target
    from ml_validator import evaluate_exoplanet_signal
    from vetting import decide
    from paper_generator import generate_pdf_report

    clean_target = normalize_target_name(query)  # app.py ile aynı ad temizliği
    stellar = get_stellar_parameters(clean_target)
    transit = analyze_target(clean_target, stellar_data=stellar)
    if not transit.get("detected", True):
        return transit, stellar, None, None, None, None
    ml = evaluate_exoplanet_signal(transit, stellar, output_dir=transit["output_dir"])
    verdict = decide(transit, ml, known_planets=stellar.get("known_planets"))
    pdf, tex = generate_pdf_report(clean_target, transit, stellar, ml, transit["output_dir"], verdict=verdict)
    return transit, stellar, ml, verdict, pdf, tex


def _default_llm(transit, stellar, ml, verdict):
    from astro_agent import generate_astrophysics_report

    transit["ml_decision"] = ml["decision"]
    transit["ml_confidence"] = ml["planet_prob"]
    return generate_astrophysics_report(transit, ml_results=ml, stellar_data=stellar, verdict=verdict)


def _code_commit():
    try:
        r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                           cwd=Path(__file__).resolve().parent.parent, timeout=10)
        return r.stdout.strip() or None if r.returncode == 0 else None
    except Exception:
        return None


def _now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_one(spec, out_root, run=_run_pipeline, with_llm=False, llm_fn=_default_llm, force=False):
    """Tek hedefi üretir; package.json en son yazılır, varlığı hedefin tamam olduğunu gösterir."""
    out_root = Path(out_root)
    slug = spec["slug"]
    target_dir = out_root / slug
    pkg_path = target_dir / "package.json"

    if pkg_path.exists() and not force:
        pkg = json.loads(pkg_path.read_text(encoding="utf-8"))
        code = pkg["verdict"]["status_code"]
        return {"slug": slug, "status_code": code, "expected": code in spec["expect"], "skipped": True}

    transit, stellar, ml, verdict, pdf, tex = run(spec["query"])

    llm = None
    if with_llm and transit.get("detected", True):
        try:
            llm = {"text": llm_fn(transit, stellar, ml, verdict), "lang": "tr", "model": None}
        except Exception as e:
            print(f"UYARI: {slug} için LLM üretimi başarısız, paket llm=null ile yazılıyor: {e}")

    target_dir.mkdir(parents=True, exist_ok=True)
    files = {"pdf": None, "tex": None}
    for key, src in (("pdf", pdf), ("tex", tex)):
        if src and Path(src).exists():
            name = f"note.{key}"
            shutil.copyfile(src, target_dir / name)
            files[key] = name

    meta = {"slug": slug, "generated_at": _now(), "code_commit": _code_commit()}
    pkg = build_package(transit, stellar, ml, llm, meta, files=files)
    pkg_path.write_text(to_json(pkg), encoding="utf-8")  # en son: devam ettirme işareti
    code = pkg["verdict"]["status_code"]
    return {"slug": slug, "status_code": code, "expected": code in spec["expect"], "skipped": False}


def write_index(out_root):
    """out_root/*/package.json dosyalarından index.json üretir (DEMO_TARGETS sırası, bilinmeyenler sonda)."""
    out_root = Path(out_root)
    order = {t["slug"]: i for i, t in enumerate(DEMO_TARGETS)}
    roles = {t["slug"]: t["role"] for t in DEMO_TARGETS}
    entries = []
    for p in out_root.glob("*/package.json"):
        pkg = json.loads(p.read_text(encoding="utf-8"))
        slug = p.parent.name
        entries.append({"slug": slug, "target": pkg["meta"]["target"], "mission": pkg["meta"]["mission"],
                        "role": roles.get(slug), "status_code": pkg["verdict"]["status_code"],
                        "generated_at": pkg["meta"]["generated_at"]})
    entries.sort(key=lambda e: (order.get(e["slug"], len(order)), e["slug"]))
    (out_root / "index.json").write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")
    return entries


def main(argv=None):
    ap = argparse.ArgumentParser(description="Demo analiz paketlerini üretir.")
    ap.add_argument("--only", nargs="+", metavar="SLUG", help="yalnızca bu slug'ları üret")
    ap.add_argument("--force", action="store_true", help="var olan paketlerin üzerine yaz")
    ap.add_argument("--with-llm", action="store_true", help="LLM raporunu da üret (varsayılan: üretme)")
    args = ap.parse_args(argv)

    specs = [t for t in DEMO_TARGETS if not args.only or t["slug"] in args.only]
    unknown = set(args.only or []) - {t["slug"] for t in DEMO_TARGETS}
    if unknown:
        print(f"Bilinmeyen slug: {', '.join(sorted(unknown))}")
        return 2

    DEMO_DIR.mkdir(parents=True, exist_ok=True)
    results = []
    for spec in specs:
        print(f"== {spec['slug']} ({spec['query']})")
        results.append(build_one(spec, DEMO_DIR, with_llm=args.with_llm, force=args.force))
    write_index(DEMO_DIR)

    print(f"\n{'slug':<12}{'status_code':<16}{'beklenen':<10}atlandı")
    for r in results:
        print(f"{r['slug']:<12}{r['status_code']:<16}{'evet' if r['expected'] else 'hayır':<10}"
              f"{'evet' if r['skipped'] else 'hayır'}")
    bad = [r["slug"] for r in results if not r["expected"]]
    if bad:
        print(f"\nBeklenmeyen statü: {', '.join(bad)}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
