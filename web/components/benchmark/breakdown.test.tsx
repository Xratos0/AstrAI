// @vitest-environment jsdom
import { screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { benchmarkFixture, demoBenchmark } from "@/test/benchmark";
import { renderWithI18n } from "@/test/render";
import { Breakdown } from "./breakdown";

const rowOf = (text: string) => screen.getByText(text).closest("tr")!;

describe("Breakdown", () => {
  it("names the KOI false-positive flags and shows each catch rate", () => {
    renderWithI18n(<Breakdown headline={demoBenchmark().headline} />);
    expect(within(rowOf("Stellar eclipse (ss)")).getByText("92.0%")).toBeInTheDocument();
    expect(within(rowOf("Centroid offset (co)")).getByText("57.9%")).toBeInTheDocument();
    expect(within(rowOf("Not transit-like (nt)")).getByText("66.7%")).toBeInTheDocument();
    expect(within(rowOf("Ephemeris match, contamination (ec)")).getByText("66.7%")).toBeInTheDocument();
  });

  it("shows signed relative errors, never a negative zero, and Not measured for a missing median", () => {
    renderWithI18n(<Breakdown headline={benchmarkFixture().headline} />);
    expect(within(rowOf("Transit depth")).getByText("0.0%")).toBeInTheDocument();
    expect(within(rowOf("Planet radius Rp")).getByText("+1.9%")).toBeInTheDocument();
    expect(within(rowOf("Planet radius Rp")).getByText("-12.2% to +18.4%")).toBeInTheDocument();
    expect(within(rowOf("Duration T14")).getAllByText("Not measured")).toHaveLength(2);
    expect(within(rowOf("Ephemeris match, contamination (ec)")).getByText("Not measured")).toBeInTheDocument();
    expect(document.body.textContent).not.toContain("-0.0%");
  });

  it("counts AstrAI statuses per catalogue class with totals", () => {
    renderWithI18n(<Breakdown headline={demoBenchmark().headline} />);
    const table = screen.getByRole("table", { name: "AstrAI status by catalogue class" });
    const strong = within(table).getByText("Strong candidate").closest("tr")!;
    expect(strong).toHaveTextContent(/Strong candidate\s*38\s*2/);
    expect(within(table).getByText("Total").closest("tr")).toHaveTextContent(/Total\s*60\s*40/);
    expect(within(table).getByRole("columnheader", { name: "KOI catalogue class" })).toBeInTheDocument();
    expect(within(table).getByRole("columnheader", { name: "Confirmed" })).toBeInTheDocument();
  });
});
