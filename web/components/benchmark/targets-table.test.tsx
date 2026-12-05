// @vitest-environment jsdom
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { benchmarkFixture, demoBenchmark } from "@/test/benchmark";
import { renderWithI18n } from "@/test/render";
import { TargetsTable } from "./targets-table";

const bodyRows = () => within(screen.getByRole("table")).getAllByRole("row").slice(1);

describe("TargetsTable", () => {
  it("lists all 200 targets and filters to the 100 test rows", async () => {
    renderWithI18n(<TargetsTable rows={demoBenchmark().targets} />);
    expect(bodyRows()).toHaveLength(200);
    expect(screen.getByText("Showing 200 of 200")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("radio", { name: "Test" }));
    expect(bodyRows()).toHaveLength(100);
    expect(screen.getByText("Showing 100 of 200")).toBeInTheDocument();
    expect(bodyRows().every((r) => within(r).queryByText("Test") !== null)).toBe(true);
  });

  it("filters by catalogue class and status through the selects", async () => {
    renderWithI18n(<TargetsTable rows={demoBenchmark().targets} />);
    await userEvent.click(screen.getByRole("radio", { name: "Test" }));
    await userEvent.click(screen.getByRole("combobox", { name: "Catalogue class" }));
    await userEvent.click(await screen.findByRole("option", { name: "Confirmed (KOI catalogue)" }));
    expect(bodyRows()).toHaveLength(60);
    await userEvent.click(screen.getByRole("combobox", { name: "AstrAI status" }));
    await userEvent.click(await screen.findByRole("option", { name: "False positive" }));
    expect(bodyRows()).toHaveLength(3);
  });

  it("formats a row: mono KOI, status label, 5-decimal periods, match, catalogue class", () => {
    renderWithI18n(<TargetsTable rows={benchmarkFixture().targets} />);
    const row = screen.getByText("K00021.01").closest("tr")!;
    expect(screen.getByText("K00021.01")).toHaveClass("font-mono");
    expect(within(row).getByText("Strong candidate")).toBeInTheDocument();
    expect(within(row).getByText("Confirmed")).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "KOI catalogue class" })).toBeInTheDocument();
    expect(row).toHaveTextContent("3.14159 / 3.14159");
    expect(within(row).getByText("Match")).toBeInTheDocument();
  });

  it("marks values the pipeline did not measure, without an em dash", () => {
    renderWithI18n(<TargetsTable rows={benchmarkFixture().targets} />);
    const row = screen.getByText("K00023.01").closest("tr")!;
    expect(within(row).getByText("No significant signal")).toBeInTheDocument();
    expect(within(row).getAllByText("Not measured").length).toBeGreaterThanOrEqual(3);
    expect(row.textContent).not.toContain(String.fromCodePoint(0x2014));
  });

  it("shows an empty state", () => {
    renderWithI18n(<TargetsTable rows={[]} />);
    expect(screen.getByText("No targets match these filters.")).toBeInTheDocument();
  });
});
