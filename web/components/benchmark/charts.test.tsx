// @vitest-environment jsdom
import { screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { benchmarkFixture, demoBenchmark } from "@/test/benchmark";
import { renderWithI18n } from "@/test/render";
import { PeriodAccuracyChart } from "./period-accuracy-chart";
import { RoundsChart } from "./rounds-chart";

const instances: { opts: { series: { label?: string }[] }; data: (number | null)[][] }[] = [];

vi.mock("uplot", () => ({
  default: class {
    scales = { x: { min: 0, max: 1 } };
    setScale = vi.fn();
    setSize = vi.fn();
    destroy = vi.fn();
    constructor(
      public opts: { series: { label?: string }[] },
      public data: (number | null)[][],
    ) {
      instances.push(this);
    }
  },
}));
vi.mock("uplot/dist/uPlot.min.css", () => ({}));

describe("RoundsChart", () => {
  it("plots three rates over dev rounds, a gap, and the two test looks, with no zoom control", async () => {
    instances.length = 0;
    renderWithI18n(<RoundsChart rounds={benchmarkFixture().rounds} />);
    expect(screen.getByRole("heading", { level: 3, name: "Round by round" })).toBeInTheDocument();
    expect(screen.getByText("Hollow marker: dev only, in-sample")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Reset zoom" })).toBeNull();
    await waitFor(() => expect(instances).toHaveLength(1));
    expect(instances[0].data[0]).toEqual([0, 1, 2, 3, 4, 5, 6, 7]);
    expect(instances[0].opts.series.slice(1).map((s) => s.label)).toEqual([
      "Period match",
      "FP caught",
      "Planets called FP",
    ]);
    expect(instances[0].data[1][7]).toBe(0.922);
  });
});

describe("PeriodAccuracyChart", () => {
  it("describes what it plots with the real counts", async () => {
    instances.length = 0;
    renderWithI18n(<PeriodAccuracyChart rows={demoBenchmark().targets} />);
    expect(screen.getByRole("heading", { level: 3, name: "Found period against the catalogue" })).toBeInTheDocument();
    expect(screen.getByText(/56 detected confirmed planets in the test half/)).toBeInTheDocument();
    expect(screen.getByText(/60 in the development half/)).toBeInTheDocument();
    await waitFor(() => expect(instances).toHaveLength(1));
    expect(instances[0].data).toHaveLength(3);
  });
});
