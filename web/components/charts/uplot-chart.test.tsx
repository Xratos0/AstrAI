// @vitest-environment jsdom
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { renderWithI18n } from "@/test/render";
import { FoldedChart } from "./folded-chart";
import { LightcurveChart } from "./lightcurve-chart";

type LegendValue = (u: unknown, v: number | null, seriesIdx: number, dataIdx: number | null) => string;
type RecordedOpts = {
  series: { label?: string; value?: LegendValue }[];
  axes: { label?: string }[];
};

const instances: { opts: RecordedOpts; data: number[][]; setScale: ReturnType<typeof vi.fn>; destroy: ReturnType<typeof vi.fn> }[] = [];

// uPlot needs a real canvas; a stand-in records what the wrapper hands it.
vi.mock("uplot", () => ({
  default: class {
    data: number[][];
    scales = { x: { min: 1, max: 5 } };
    setScale = vi.fn();
    setSize = vi.fn();
    redraw = vi.fn();
    destroy = vi.fn();
    constructor(public opts: unknown, data: number[][]) {
      this.data = data;
      instances.push(this as never);
    }
  },
}));
vi.mock("uplot/dist/uPlot.min.css", () => ({}));

const lc = { t: [1, 3], f: [1, 1], transit_t: [2], transit_f: [0.99], transit_times: [2, 4] };

describe("LightcurveChart", () => {
  it("has a heading, a description with the counts and a keyboard-reachable reset button", async () => {
    instances.length = 0;
    renderWithI18n(<LightcurveChart lightcurve={lc} mission="Kepler" />);
    expect(screen.getByRole("heading", { level: 3, name: "Brightness over time" })).toBeInTheDocument();
    const plot = screen.getByRole("img", { name: "Brightness over time" });
    const description = plot.getAttribute("aria-describedby");
    expect(document.getElementById(description!)).toHaveTextContent("2 binned out-of-transit points and 1 full-resolution points");
    expect(document.getElementById(description!)).toHaveTextContent("2 transit centres");
    await waitFor(() => expect(instances).toHaveLength(1));
    expect(instances[0].data[0]).toEqual([1, 2, 3]);

    await userEvent.tab();
    const reset = screen.getByRole("button", { name: "Reset zoom" });
    expect(reset).toHaveFocus();
    await userEvent.keyboard("{Enter}");
    expect(instances[0].setScale).toHaveBeenCalledWith("x", { min: 1, max: 3 });
  });

  it("uses the mission's time system on the axis, in the legend and in the description", async () => {
    instances.length = 0;
    const { unmount } = renderWithI18n(<LightcurveChart lightcurve={lc} mission="Kepler" />);
    expect(screen.getByText(/against time \(BKJD\): 2 binned/)).toBeInTheDocument();
    await waitFor(() => expect(instances).toHaveLength(1));
    expect(instances[0].opts.axes[0].label).toBe("Time (BKJD)");
    expect(instances[0].opts.series[0].label).toBe("BKJD");
    unmount();

    instances.length = 0;
    renderWithI18n(<LightcurveChart lightcurve={lc} mission="TESS" />, "tr");
    expect(screen.getByText(/zamana \(BTJD\) karşı/)).toBeInTheDocument();
    expect(screen.queryByText(/BKJD/)).toBeNull();
    await waitFor(() => expect(instances).toHaveLength(1));
    expect(instances[0].opts.axes[0].label).toBe("Zaman (BTJD)");
    expect(instances[0].opts.series[0].label).toBe("BTJD");
  });

  it("leaves every legend value empty until the cursor is on a point (no -- placeholders)", async () => {
    instances.length = 0;
    renderWithI18n(<LightcurveChart lightcurve={lc} mission="Kepler" />);
    await waitFor(() => expect(instances).toHaveLength(1));
    const series = instances[0].opts.series;
    expect(series).toHaveLength(3);
    series.forEach((s, i) => {
      expect(s.value, s.label).toBeTypeOf("function");
      expect(s.value!(null, null, i, null)).toBe("");
      expect(s.value!(null, null, i, 1)).toBe(""); // this series has no point at the hovered x
    });
    expect(series[0].value!(null, 131.51234567, 0, 1)).toBe("131.5123");
    expect(series[1].value!(null, 0.999876543, 1, 1)).toBe("0.99988");
  });

  it("leaves transit marks out of the description when there are none", () => {
    renderWithI18n(<LightcurveChart lightcurve={{ ...lc, transit_t: [], transit_f: [], transit_times: [] }} mission="Kepler" />);
    expect(screen.getByText(/2 binned points/)).toBeInTheDocument();
    expect(screen.queryByText(/transit centres/)).toBeNull();
  });
});

describe("FoldedChart", () => {
  const folded = { t: [0.1, -0.1], f: [1, 0.99], model_t: [-0.1, 0, 0.1], model_f: [1, 0.98, 1], binned: true };

  it("labels phase-binned data, plots hours and exposes the period", async () => {
    instances.length = 0;
    renderWithI18n(<FoldedChart folded={folded} periodDays={0.83749} />);
    expect(screen.getByRole("heading", { level: 3 })).toHaveTextContent("Folded on the period (binned in phase)");
    expect(screen.getByText(/0\.83749 d period: 2 points/)).toBeInTheDocument();
    await waitFor(() => expect(instances).toHaveLength(1));
    instances[0].data[0].forEach((v, i) => expect(v).toBeCloseTo([-2.4, 0, 2.4][i], 9));
  });

  it("leaves every legend value empty until the cursor is on a point (no -- placeholders)", async () => {
    instances.length = 0;
    renderWithI18n(<FoldedChart folded={folded} periodDays={0.83749} />);
    await waitFor(() => expect(instances).toHaveLength(1));
    const series = instances[0].opts.series;
    expect(series).toHaveLength(3);
    series.forEach((s, i) => expect(s.value!(null, null, i, null)).toBe(""));
    expect(series[0].value!(null, -1.23456, 0, 0)).toBe("-1.23");
    expect(series[2].value!(null, 0.98, 2, 1)).toBe("0.98000");
  });

  it("omits the binned note for unbinned data and renders in Turkish", () => {
    renderWithI18n(<FoldedChart folded={{ ...folded, binned: false }} periodDays={289.9} />, "tr");
    expect(screen.getByRole("heading", { level: 3 })).toHaveTextContent(/^Periyoda katlanmış$/);
    expect(screen.getByRole("button", { name: "Yakınlaştırmayı sıfırla" })).toBeInTheDocument();
  });
});
