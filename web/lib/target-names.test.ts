import { describe, expect, it } from "vitest";
import { liveSlug, normalizeTargetName } from "./target-names";

// Same cases as target_names.py / tests/test_progress_events.py::test_live_slug.
describe("liveSlug", () => {
  it("matches the Python live_slug", () => {
    expect(liveSlug("kepler 5")).toBe("live-kepler-5");
    expect(liveSlug("KIC 8191672")).toBe("live-kic-8191672");
    expect(liveSlug("TOI-700 d")).toBe("live-toi-700-d");
  });
});

describe("normalizeTargetName", () => {
  it("rewrites catalogue prefixes the way Python does", () => {
    expect(normalizeTargetName("kepler 10")).toBe("Kepler-10");
    expect(normalizeTargetName("wasp 12")).toBe("WASP-12");
    expect(normalizeTargetName("koi_72")).toBe("KOI-72");
    expect(normalizeTargetName("toi 700 d")).toBe("TOI-700 d");
    expect(normalizeTargetName("  hat-p 7 ")).toBe("HAT-P-7");
    expect(normalizeTargetName("k2 18")).toBe("K2-18");
  });
  it("leaves other names alone and handles empty input", () => {
    expect(normalizeTargetName("KIC 8191672")).toBe("KIC 8191672");
    expect(normalizeTargetName("")).toBe("");
    expect(normalizeTargetName("  ")).toBe("");
  });
});
