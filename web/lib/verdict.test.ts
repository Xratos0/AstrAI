import { describe, expect, it } from "vitest";
import { DEMO_SLUGS, demoPackage, fixture } from "@/test/packages";
import type { Check } from "./types";
import { determiningCheck, verdictSentence } from "./verdict";

const check = (c: Partial<Check> & Pick<Check, "code" | "result" | "effect">): Check => ({
  value: null,
  threshold: null,
  unit: null,
  ...c,
});

describe("determiningCheck", () => {
  it("prefers fp over suspect over cap failures, then untested", () => {
    const checks = [
      check({ code: "snr", result: "fail", effect: "cap" }),
      check({ code: "centroid", result: "fail", effect: "suspect" }),
      check({ code: "odd_even", result: "fail", effect: "fp" }),
    ];
    expect(determiningCheck(checks)?.code).toBe("odd_even");
    expect(determiningCheck(checks.slice(0, 2))?.code).toBe("centroid");
    expect(
      determiningCheck([
        check({ code: "secondary", result: "untested", effect: "cap" }),
        check({ code: "snr", result: "fail", effect: "cap" }),
      ])?.code,
    ).toBe("snr");
    expect(determiningCheck([check({ code: "secondary", result: "untested", effect: "cap" })])?.code).toBe(
      "secondary",
    );
    expect(determiningCheck([check({ code: "odd_even", result: "pass", effect: "fp" })])).toBeNull();
  });
});

describe("verdictSentence", () => {
  it("names the source offset for a difference-image centroid failure", () => {
    expect(verdictSentence(fixture("fp-suspect-centroid"), "en")).toBe(
      "The transit signal comes from a source 4.3″ away from the target star.",
    );
  });

  it("uses the matched planet for a known planet", () => {
    expect(verdictSentence(fixture("known"), "en")).toContain("Kepler-10 b");
  });

  it("states the detection threshold when there is no signal", () => {
    expect(verdictSentence(fixture("no-signal"), "en")).toContain("SNR ≥ 7.1");
  });

  it("produces a sentence for every real demo package in both languages", () => {
    const expected: Record<string, RegExp> = {
      "kepler-10": /Kepler-10 b/,
      "kepler-7": /Kepler-7 b/,
      "kepler-22": /Kepler-22 b/,
      "koi-754": /odd and even/i,
      "koi-1811": /4\.3″/,
      "k08030": /classifier/i,
    };
    for (const slug of DEMO_SLUGS) {
      const pkg = demoPackage(slug);
      expect(verdictSentence(pkg, "en"), slug).toMatch(expected[slug]);
      expect(verdictSentence(pkg, "tr").length, slug).toBeGreaterThan(10);
      expect(verdictSentence(pkg, "en"), slug).not.toMatch(/confirm/i);
    }
  });
});
