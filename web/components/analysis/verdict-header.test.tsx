// @vitest-environment jsdom
import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { fixture } from "@/test/packages";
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

  for (const name of ["known", "fp-suspect-centroid", "no-signal"] as const) {
    it(`never says "confirmed" (${name})`, () => {
      const { container } = renderWithI18n(<AnalysisView pkg={fixture(name)} targets={[]} />);
      expect(container.textContent).not.toMatch(/confirm/i);
    });
  }
});
