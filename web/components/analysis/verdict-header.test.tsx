// @vitest-environment jsdom
import { screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { demoPackage, fixture } from "@/test/packages";
import { renderWithI18n } from "@/test/render";
import { AnalysisView } from "./analysis-view";
import { VerdictHeader } from "./verdict-header";

describe("VerdictHeader", () => {
  it("leads with the status and the determining check for a centroid suspect", () => {
    renderWithI18n(<VerdictHeader pkg={fixture("fp-suspect-centroid")} />);
    const header = screen.getByRole("region", { name: "KIC 3966262" });
    expect(header).toHaveTextContent("Suspected false positive");
    expect(header).toHaveTextContent("4.3″");
  });

  it("shows the recorded-analysis provenance line", () => {
    renderWithI18n(<VerdictHeader pkg={fixture("known")} />);
    expect(screen.getByText("Recorded analysis · 2026-12-05 · code 60668c9")).toBeInTheDocument();
  });

  it("labels a live package as a live analysis", () => {
    const pkg = fixture("known");
    renderWithI18n(<VerdictHeader pkg={{ ...pkg, meta: { ...pkg.meta, mode: "live" } }} />);
    expect(screen.getByText("Live analysis · 2026-12-05 · code 60668c9")).toBeInTheDocument();
    expect(screen.queryByText(/Recorded analysis/)).toBeNull();
  });

  it("shows key numbers with their uncertainties", () => {
    renderWithI18n(<VerdictHeader pkg={fixture("fp-suspect-centroid")} />);
    const numbers = screen.getByRole("list", { name: "Key numbers" });
    expect(numbers).toHaveTextContent("4.92710 d");
    expect(numbers).toHaveTextContent("2647");
    expect(numbers).toHaveTextContent("+192");
    expect(numbers).toHaveTextContent("−249");
    expect(numbers).toHaveTextContent("9.33 R⊕");
    expect(numbers).toHaveTextContent("149.9");
  });

  it("marks the planet radius with the solar-fallback symbol only when the star fell back to solar values", () => {
    const pkg = fixture("fp-suspect-centroid");
    const { unmount } = renderWithI18n(<VerdictHeader pkg={{ ...pkg, star: { ...pkg.star, is_fallback: false } }} />);
    expect(screen.queryByRole("button", { name: "Based on solar values assumed for the star" })).toBeNull();
    unmount();

    renderWithI18n(<VerdictHeader pkg={{ ...pkg, star: { ...pkg.star, is_fallback: true } }} />);
    const mark = screen.getByRole("button", { name: "Based on solar values assumed for the star" });
    expect(mark.closest("li")).toHaveTextContent("Planet radius");
    expect(mark.closest("li")).toHaveTextContent("9.33 R⊕");
  });

  it("shows SNR the same way in the header, the parameters table and the checks (KOI-1811)", () => {
    renderWithI18n(<AnalysisView pkg={demoPackage("koi-1811")} targets={[]} />);
    const header = within(screen.getByRole("list", { name: "Key numbers" })).getByText("SNR").closest("li")!;
    expect(header).toHaveTextContent(/^SNR149\.9$/);
    const paramsRow = screen.getByRole("rowheader", { name: "Signal-to-noise ratio" }).closest("tr")!;
    expect(paramsRow).toHaveTextContent(/^Signal-to-noise ratio149\.9$/);
    const check = screen.getByRole("listitem", { name: "Signal-to-noise" });
    expect(check).toHaveTextContent("149.9");
    expect(check.textContent).not.toContain("σ");
  });

  for (const name of ["known", "fp-suspect-centroid", "no-signal"] as const) {
    it(`never says "confirmed" (${name})`, () => {
      const { container } = renderWithI18n(<AnalysisView pkg={fixture(name)} targets={[]} />);
      expect(container.textContent).not.toMatch(/confirm/i);
    });
  }
});
