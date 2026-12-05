import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import type { Package } from "@/lib/types";

// Vitest runs from web/ (import.meta.url is not a file URL under jsdom).
const WEB = process.cwd();

function load(path: string): Package {
  return JSON.parse(readFileSync(path, "utf8")) as Package;
}

/** Hand-written fixtures in test/fixtures (small, package schema 1). */
export function fixture(name: "known" | "fp-suspect-centroid" | "no-signal"): Package {
  return load(resolve(WEB, "test/fixtures", `${name}.json`));
}

export const DEMO_SLUGS = ["kepler-10", "kepler-7", "kepler-22", "koi-754", "koi-1811", "k08030"] as const;

/** The real recorded packages committed under demo/ at the repo root. */
export function demoPackage(slug: (typeof DEMO_SLUGS)[number]): Package {
  return load(resolve(WEB, "..", "demo", slug, "package.json"));
}
