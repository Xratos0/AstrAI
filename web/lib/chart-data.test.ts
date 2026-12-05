import { describe, expect, it } from "vitest";
import { mergeSeries, sortedPairs, thinMarks, toHours } from "./chart-data";

describe("mergeSeries", () => {
  it("returns a strictly increasing x with both y series the same length", () => {
    const [x, a, b] = mergeSeries([3, 1, 5], [30, 10, 50], [2, 4, 4.5], [20, 40, 45]);
    expect(x).toEqual([1, 2, 3, 4, 4.5, 5]);
    expect(a).toHaveLength(x.length);
    expect(b).toHaveLength(x.length);
    for (let i = 1; i < x.length; i++) expect(x[i]).toBeGreaterThan(x[i - 1]);
  });

  it("puts every input point in exactly one series and fills the rest with null", () => {
    const [x, a, b] = mergeSeries([1, 3], [10, 30], [2], [20]);
    expect(x).toEqual([1, 2, 3]);
    expect(a).toEqual([10, null, 30]);
    expect(b).toEqual([null, 20, null]);
  });

  it("shares one column when both series have a point at the same time", () => {
    const [x, a, b] = mergeSeries([1, 2], [10, 20], [2], [99]);
    expect(x).toEqual([1, 2]);
    expect(a).toEqual([10, 20]);
    expect(b).toEqual([null, 99]);
  });

  it("keeps repeated times of one series as separate, still strictly increasing, columns", () => {
    const [x, a] = mergeSeries([1, 1, 1], [10, 11, 12], [], []);
    expect(a).toEqual([10, 11, 12]);
    for (let i = 1; i < x.length; i++) expect(x[i]).toBeGreaterThan(x[i - 1]);
  });

  it("drops points whose time or flux is missing", () => {
    const [x, a, b] = mergeSeries([1, null, 3], [10, 20, null], [2], [null]);
    expect(x).toEqual([1]);
    expect(a).toEqual([10]);
    expect(b).toEqual([null]);
  });

  it("handles empty input", () => {
    expect(mergeSeries([], [], [], [])).toEqual([[], [], []]);
  });
});

describe("sortedPairs", () => {
  it("sorts by x and drops nulls", () => {
    expect(sortedPairs([3, 1, null, 2], [30, 10, 0, null])).toEqual([[1, 3], [10, 30]]);
  });
});

describe("toHours", () => {
  it("converts days to hours", () => {
    expect(toHours([0.5])).toEqual([12]);
    expect(toHours([-0.25, 0])).toEqual([-6, 0]);
  });
  it("keeps null as null", () => {
    expect(toHours([null, 1])).toEqual([null, 24]);
  });
});

describe("thinMarks", () => {
  const times = Array.from({ length: 1000 }, (_, i) => i);
  it("keeps all marks when they are sparse enough", () => {
    expect(thinMarks(times, 0, 1000, 3000)).toHaveLength(1000);
  });
  it("drops marks inside the window that would be closer than minPx", () => {
    const kept = thinMarks(times, 0, 1000, 300, 3);
    expect(kept.length).toBeLessThanOrEqual(100);
    expect(kept.length).toBeGreaterThan(50);
  });
  it("ignores marks outside the window", () => {
    expect(thinMarks(times, 10, 20, 1000)).toEqual([10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20]);
  });
});
