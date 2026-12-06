// @vitest-environment jsdom
import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { en } from "@/lib/i18n/en";
import { tr } from "@/lib/i18n/tr";
import { PipelineDiagram, PipelineSteps } from "./pipeline-diagram";

describe("PipelineDiagram", () => {
  it("draws the six steps in order and the two advisory side branches", () => {
    render(<PipelineDiagram dict={en} />);
    const list = screen.getByRole("list", { name: "Pipeline steps" });
    const names = within(list).getAllByRole("listitem").map((li) => li.querySelector("[data-step-name]")?.textContent);
    expect(names).toEqual([
      "Download",
      "Clean and flatten",
      "BLS search",
      "False-positive checks",
      "MCMC fit",
      "Rule-based status",
    ]);
    const side = screen.getByRole("list", { name: "Advisory side branches" });
    expect(within(side).getAllByRole("listitem")).toHaveLength(2);
    expect(within(side).getAllByText("Advisory")).toHaveLength(2);
  });

  it("calls the language-model branch commentary, never a summary", () => {
    const { container } = render(
      <>
        <PipelineDiagram dict={en} />
        <PipelineSteps dict={en} />
      </>,
    );
    const side = screen.getByRole("list", { name: "Advisory side branches" });
    expect(side).toHaveTextContent("Language model commentary");
    expect(container).toHaveTextContent("Nobody reviews that text, it cannot change the status");
    expect(container.textContent).not.toMatch(/summary/i);
  });
});

describe("PipelineSteps", () => {
  it("shows the real thresholds from vetting.py and transit_analyzer.py", () => {
    const { container } = render(<PipelineSteps dict={en} />);
    for (const text of [
      "SNR ≥ 7.1",
      "short periods (up to 20 d)",
      "Odd-even depth difference ≥ 3σ",
      "Secondary eclipse ≥ 3σ and ≥ 10% of the primary depth",
      "Light-curve centroid shift ≥ 0.4″ and ≥ 3σ (Kepler)",
      "Difference-image offset > 1.5″ and > 5σ (Kepler)",
      "32 walkers × 1500 steps",
      "Benchmark runs: 24 walkers × 600 steps (fast mode)",
      "a/R* < 1.5",
      "Rp > 25 R⊕",
      "330 d < P < 400 d (Kepler)",
      "SNR < 10: at most Candidate",
      "Classifier probability < 50%: at most Candidate",
    ]) {
      expect(container, text).toHaveTextContent(text);
    }
  });

  it("renders in Turkish with the same numbers", () => {
    const { container } = render(<PipelineSteps dict={tr} />);
    expect(container).toHaveTextContent("SNR ≥ 7.1");
    expect(container).toHaveTextContent("a/R* < 1.5");
    expect(container).toHaveTextContent("Rp > 25 R⊕");
    expect(screen.getByRole("heading", { level: 3, name: /Kural tabanlı statü/ })).toBeInTheDocument();
  });
});
