// @vitest-environment jsdom
import { screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { benchmarkFixture, demoBenchmark } from "@/test/benchmark";
import { renderWithI18n } from "@/test/render";
import { KpiGrid } from "./kpi-grid";

function kpi(name: RegExp) {
  return screen.getByRole("group", { name });
}

describe("KpiGrid", () => {
  it("shows the held-out test second look as the headline, with its CI and the first look below", () => {
    renderWithI18n(<KpiGrid summary={benchmarkFixture()} />);
    expect(screen.getByRole("heading", { level: 2, name: "Held-out test half, second look" })).toBeInTheDocument();

    const period = within(kpi(/Period matches the catalogue/));
    expect(period.getByText("92.2%")).toBeInTheDocument();
    expect(period.getByText("95% CI 87.2–97.2%")).toBeInTheDocument();
    expect(period.getByText("First look: 82.2%")).toBeInTheDocument();

    expect(within(kpi(/Planets detected/)).getByText("91.1%")).toBeInTheDocument();
    expect(within(kpi(/False positives caught/)).getByText("73.3%")).toBeInTheDocument();
    const wrong = within(kpi(/Planets called false positive/));
    expect(wrong.getByText("4.4%")).toBeInTheDocument();
    expect(wrong.getByText("Lower is better")).toBeInTheDocument();
  });

  it("never shows a dev round value", () => {
    const { container } = renderWithI18n(<KpiGrid summary={benchmarkFixture()} />);
    // dev_r5 in the fixture: detection 100.0%, period 97.7%, FP caught 51.1%, planets called FP 1.2%
    for (const v of ["100.0%", "97.7%", "51.1%", "1.2%"]) expect(container).not.toHaveTextContent(v);
  });

  it("on the real summary: 92.9% period match from test_v2 with counts, and no 100% dev detection", () => {
    const { container } = renderWithI18n(<KpiGrid summary={demoBenchmark()} />);
    const period = within(kpi(/Period matches the catalogue/));
    expect(period.getByText("92.9%")).toBeInTheDocument();
    expect(period.getByText("52 of 56")).toBeInTheDocument();
    expect(within(kpi(/Planets detected/)).getByText("56 of 60")).toBeInTheDocument();
    expect(within(kpi(/False positives caught/)).getByText("72.5%")).toBeInTheDocument();
    expect(within(kpi(/False positives caught/)).getByText("First look: 75.0%")).toBeInTheDocument();
    expect(container).not.toHaveTextContent("100.0%");
  });

  it("renders in Turkish", () => {
    renderWithI18n(<KpiGrid summary={benchmarkFixture()} />, "tr");
    expect(screen.getByRole("heading", { level: 2, name: "Ayrılmış test yarısı, ikinci bakış" })).toBeInTheDocument();
    expect(screen.getByText("İlk bakış: 82.2%")).toBeInTheDocument();
  });
});
