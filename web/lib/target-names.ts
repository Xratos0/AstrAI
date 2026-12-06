// TS counterpart of target_names.py. Both must give identical results; the test cases are shared.

const CATALOGUE = /^(kepler|wasp|koi|toi|tic|k2|hat-p|hd|gj)\s*[-_ ]\s*(\d+)(.*)$/i;

/** "kepler 10" -> "Kepler-10", "wasp 12" -> "WASP-12". */
export function normalizeTargetName(name: string | null | undefined): string {
  if (!name) return "";
  return String(name)
    .trim()
    .replace(CATALOGUE, (_all, prefix: string, num: string, rest: string) => {
      const p = prefix.toLowerCase();
      return `${p === "kepler" ? "Kepler" : p.toUpperCase()}-${num}${rest}`;
    });
}

/** Directory name of a live analysis package: "kepler 5" -> "live-kepler-5". */
export function liveSlug(name: string): string {
  return "live-" + normalizeTargetName(name).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
}
