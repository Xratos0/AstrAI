// @vitest-environment jsdom
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { renderWithI18n } from "@/test/render";
import { FoldedChart } from "./folded-chart";
import { LightcurveChart } from "./lightcurve-chart";

const instances: { opts: unknown; data: number[][]; setScale: ReturnType<typeof vi.fn>; destroy: ReturnType<typeof vi.fn> }[] = [];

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
    renderWithI18n(<LightcurveChart lightcurve={lc} />);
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

  it("leaves transit marks out of the description when there are none", () => {
    renderWithI18n(<LightcurveChart lightcurve={{ ...lc, transit_t: [], transit_f: [], transit_times: [] }} />);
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

  it("omits the binned note for unbinned data and renders in Turkish", () => {
    renderWithI18n(<FoldedChart folded={{ ...folded, binned: false }} periodDays={289.9} />, "tr");
    expect(screen.getByRole("heading", { level: 3 })).toHaveTextContent(/^Periyoda katlanmış$/);
    expect(screen.getByRole("button", { name: "Yakınlaştırmayı sıfırla" })).toBeInTheDocument();
  });
});
