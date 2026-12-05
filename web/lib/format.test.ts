import { describe, expect, it } from "vitest";
import { formatCI, formatPct, formatSignedPct, formatValue, formatWithError } from "./format";

describe("formatValue", () => {
  it("returns null for missing or non-finite values", () => {
    expect(formatValue(null, 2)).toBeNull();
    expect(formatValue(NaN, 2)).toBeNull();
    expect(formatValue(Infinity, 2)).toBeNull();
  });

  it("formats with fixed digits", () => {
    expect(formatValue(0.83749, 3)).toBe("0.837");
    expect(formatValue(152, 0)).toBe("152");
  });

  it("never prints a negative zero", () => {
    expect(formatValue(-0.0004, 3)).toBe("0.000");
    expect(formatValue(-0, 1)).toBe("0.0");
    expect(formatValue(-0.0006, 3)).toBe("-0.001");
  });
});

describe("formatWithError", () => {
  it("formats value and both error sides", () => {
    expect(formatWithError(1.2346, [0.01, 0.02], 3)).toEqual({
      value: "1.235",
      minus: "0.010",
      plus: "0.020",
    });
  });

  it("never shows an error that rounds to zero as 0", () => {
    expect(formatWithError(1.2346, [0.00001, 0.02], 3)).toEqual({
      value: "1.235",
      minus: "<0.001",
      plus: "0.020",
    });
    expect(formatWithError(12.4, [0.2, 0.4], 0)).toEqual({ value: "12", minus: "<1", plus: "<1" });
  });

  it("keeps a missing error side as null", () => {
    expect(formatWithError(4.9, [0.2, null], 1)).toEqual({ value: "4.9", minus: "0.2", plus: null });
  });

  it("returns value only when there is no error", () => {
    expect(formatWithError(4.9, null, 1)).toEqual({ value: "4.9", minus: null, plus: null });
  });

  it("returns null when the value is missing", () => {
    expect(formatWithError(null, [0.1, 0.1], 2)).toBeNull();
    expect(formatWithError(NaN, null, 2)).toBeNull();
  });
});

describe("formatPct and formatCI", () => {
  it("formats a rate as a percentage", () => {
    expect(formatPct(0.929)).toBe("92.9%");
    expect(formatPct(0.05, 0)).toBe("5%");
    expect(formatPct(null)).toBeNull();
  });

  it("formats a confidence interval", () => {
    expect(formatCI([0.857, 0.983])).toBe("85.7–98.3%");
    expect(formatCI(null)).toBeNull();
  });
});

describe("negative zero in percentages", () => {
  it("formatPct and formatCI never print -0.0%", () => {
    expect(formatPct(-0.0004)).toBe("0.0%");
    expect(formatCI([-0.0001, 0.111])).toBe("0.0–11.1%");
  });

  it("formatSignedPct shows an explicit sign, and none for zero", () => {
    expect(formatSignedPct(0.0189)).toBe("+1.9%");
    expect(formatSignedPct(-0.0062)).toBe("-0.6%");
    expect(formatSignedPct(-0.0004)).toBe("0.0%");
    expect(formatSignedPct(null)).toBeNull();
  });
});
