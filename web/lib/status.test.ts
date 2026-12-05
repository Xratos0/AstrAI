import { describe, expect, it } from "vitest";
import type { Check } from "./types";
import { checkTone, statusTone } from "./status";

const check = (result: Check["result"], effect: Check["effect"]): Check => ({
  code: "odd_even", result, effect, value: null, threshold: null, unit: null,
});

describe("checkTone", () => {
  it("colours a failure by what it does to the status", () => {
    expect(checkTone(check("fail", "fp"))).toBe("fail");
    expect(checkTone(check("fail", "suspect"))).toBe("suspect");
    expect(checkTone(check("fail", "cap"))).toBe("cap");
  });

  it("maps pass, untested and not applicable", () => {
    expect(checkTone(check("pass", "fp"))).toBe("pass");
    expect(checkTone(check("untested", "cap"))).toBe("untested");
    expect(checkTone(check("not_applicable", "suspect"))).toBe("neutral");
    expect(checkTone(check("pass", "info"))).toBe("neutral");
  });
});

describe("statusTone", () => {
  it("keeps known planet distinct from strong candidate", () => {
    expect(statusTone("strong_candidate")).toBe("pass");
    expect(statusTone("known_planet")).toBe("known");
  });

  it("maps the remaining codes", () => {
    expect(statusTone("false_positive")).toBe("fail");
    expect(statusTone("fp_suspect")).toBe("suspect");
    expect(statusTone("candidate")).toBe("neutral");
    expect(statusTone("no_signal")).toBe("untested");
    expect(statusTone("error")).toBe("untested");
  });
});
