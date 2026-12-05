import { describe, expect, it } from "vitest";
import { en } from "./i18n/en";
import { tr } from "./i18n/tr";
import { getDict, parseLang } from "./i18n";

type Tree = { [key: string]: string | Tree };

function shape(tree: Tree): unknown {
  return Object.fromEntries(
    Object.keys(tree)
      .sort()
      .map((k) => [k, typeof tree[k] === "string" ? "string" : shape(tree[k] as Tree)]),
  );
}

function leaves(tree: Tree, prefix = ""): [string, string][] {
  return Object.entries(tree).flatMap(([k, v]) =>
    typeof v === "string" ? [[`${prefix}${k}`, v] as [string, string]] : leaves(v, `${prefix}${k}.`),
  );
}

describe("dictionaries", () => {
  it("en and tr have identical key trees", () => {
    expect(shape(tr as Tree)).toEqual(shape(en as Tree));
  });

  for (const [name, dict] of [["en", en], ["tr", tr]] as const) {
    it(`${name}: no empty values, no emoji, no em dash`, () => {
      for (const [key, value] of leaves(dict as Tree)) {
        expect(value.trim(), key).not.toBe("");
        expect(value, key).not.toMatch(/\p{Extended_Pictographic}/u);
        expect(value, key).not.toContain(String.fromCodePoint(0x2014)); // em dash (antislop R-02)
      }
    });

    it(`${name}: status labels never claim a confirmation`, () => {
      for (const [key, value] of leaves(dict.status as Tree)) {
        expect(value, key).not.toMatch(/confirm|onayl|doğrulan/i);
      }
    });
  }

  it("covers every status code", () => {
    expect(Object.keys(en.status).sort()).toEqual(
      ["candidate", "error", "false_positive", "fp_suspect", "known_planet", "no_signal", "strong_candidate"],
    );
  });
});

describe("language selection", () => {
  it("defaults to en", () => {
    expect(parseLang(undefined)).toBe("en");
    expect(parseLang("de")).toBe("en");
    expect(parseLang("tr")).toBe("tr");
  });

  it("returns the matching dictionary", () => {
    expect(getDict("tr")).toBe(tr);
    expect(getDict("en")).toBe(en);
  });
});
