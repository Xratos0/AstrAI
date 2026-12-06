import { describe, expect, it } from "vitest";
import { CHECK_CODES, CHECK_COPY, VERDICT_COPY } from "./check-copy";

const EM_DASH = String.fromCodePoint(0x2014);

function strings(tree: unknown): string[] {
  if (typeof tree === "string") return [tree];
  if (tree && typeof tree === "object") return Object.values(tree).flatMap(strings);
  return [];
}

describe("check copy", () => {
  it("has a name and a why-it-matters sentence in en and tr for every check code", () => {
    expect(CHECK_CODES).toHaveLength(10);
    for (const code of CHECK_CODES) {
      for (const lang of ["en", "tr"] as const) {
        expect(CHECK_COPY[code][lang].name.trim(), `${code}.${lang}.name`).not.toBe("");
        expect(CHECK_COPY[code][lang].why.trim(), `${code}.${lang}.why`).not.toBe("");
      }
    }
  });

  it("each why-it-matters text is one sentence", () => {
    for (const code of CHECK_CODES) {
      for (const lang of ["en", "tr"] as const) {
        const why = CHECK_COPY[code][lang].why;
        expect(why, `${code}.${lang}`).toMatch(/\.$/);
        // a sentence break is ". " followed by a capital letter (decimals like 0.5 do not count)
        expect(why, `${code}.${lang}`).not.toMatch(/\.\s+\p{Lu}/u);
      }
    }
  });

  it("never uses emoji, em dash or a confirmation claim", () => {
    for (const text of [...strings(CHECK_COPY), ...strings(VERDICT_COPY)]) {
      expect(text).not.toMatch(/\p{Extended_Pictographic}/u);
      expect(text).not.toContain(EM_DASH);
      expect(text).not.toMatch(/confirm|onayl|doğrulan/i);
    }
  });

  it("states measurements and rules, never an inference", () => {
    for (const text of [...strings(CHECK_COPY), ...strings(VERDICT_COPY)]) {
      expect(text).not.toMatch(/points to|suggests|a sign of|likely|probably|büyük olasılıkla|işaret eder/i);
    }
  });

  it("verdict templates exist in both languages with the same keys", () => {
    expect(Object.keys(VERDICT_COPY.tr).sort()).toEqual(Object.keys(VERDICT_COPY.en).sort());
  });

  it("uses the reviewed Turkish wording", () => {
    expect(CHECK_COPY.half_period.tr.why).toContain("yalnızca yarısında görünüp görünmediğini");
    expect(VERDICT_COPY.tr.half_period).toContain("yalnızca yarısında görülüyor");
    expect(VERDICT_COPY.tr.ml_prob).toMatch(/^Hiçbir sahte pozitif testi başarısız olmadı/);
    expect(VERDICT_COPY.en.radius).toContain("estimated planet radius");
  });
});
