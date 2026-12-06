// @vitest-environment jsdom
import { screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { DEMO_SLUGS, demoPackage, fixture } from "@/test/packages";
import { renderWithI18n } from "@/test/render";
import type { DemoTarget } from "@/lib/types";
import { AnalysisView } from "./analysis-view";

const TARGETS: DemoTarget[] = [
  { slug: "kepler-10", target: "Kepler-10", mission: "Kepler", role: "small_rocky", source: "demo", status_code: "known_planet", generated_at: "2026-12-05T20:52:23Z" },
  { slug: "koi-1811", target: "KIC 3966262", mission: "Kepler", role: "background_source", source: "demo", status_code: "fp_suspect", generated_at: "2026-12-05T21:14:49Z" },
];

// uPlot needs a real canvas; the charts have their own tests.
vi.mock("@/components/charts/lightcurve-chart", () => ({
  LightcurveChart: ({ lightcurve }: { lightcurve: { t: unknown[] } }) => (
    <div data-testid="lightcurve-chart" data-points={lightcurve.t.length} />
  ),
}));
vi.mock("@/components/charts/folded-chart", () => ({
  FoldedChart: ({ periodDays }: { periodDays: number | null }) => (
    <div data-testid="folded-chart" data-period={periodDays} />
  ),
}));

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));

afterEach(() => vi.restoreAllMocks());

describe("AnalysisView", () => {
  it("offers 'Run live anyway' on a recorded package", () => {
    renderWithI18n(<AnalysisView pkg={fixture("known")} targets={TARGETS} />);
    expect(screen.getByRole("button", { name: "Run live anyway" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Run again" })).toBeNull();
  });

  it("offers 'Run again' on a live package", () => {
    const pkg = fixture("known");
    renderWithI18n(<AnalysisView pkg={{ ...pkg, meta: { ...pkg.meta, mode: "live" } }} targets={TARGETS} />);
    expect(screen.getByRole("button", { name: "Run again" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Run live anyway" })).toBeNull();
  });

  it("renders only the verdict and the light curve (no folded chart) when there is no signal", () => {
    const errors = vi.spyOn(console, "error");
    renderWithI18n(<AnalysisView pkg={fixture("no-signal")} targets={TARGETS} />);
    expect(screen.getByRole("heading", { level: 1, name: "KIC 1" })).toBeInTheDocument();
    expect(screen.getByText("No significant signal")).toBeInTheDocument();
    const frame = screen.getByRole("region", { name: "Light curve" });
    expect(frame.textContent).toBe("Light curve");
    expect(screen.getByTestId("lightcurve-chart")).toBeInTheDocument();
    expect(screen.queryByTestId("folded-chart")).toBeNull();
    for (const name of ["False-positive checks", "Fitted parameters", "Classifier", "Star", "Downloads"]) {
      expect(screen.queryByRole("heading", { name })).toBeNull();
    }
    expect(errors).not.toHaveBeenCalled();
  });

  it("renders every section for a detected signal", () => {
    renderWithI18n(<AnalysisView pkg={fixture("known")} targets={TARGETS} />);
    for (const name of ["Light curve", "False-positive checks", "Fitted parameters", "Star", "Classifier", "Downloads"]) {
      expect(screen.getByRole("heading", { name })).toBeInTheDocument();
    }
    expect(screen.getByRole("link", { name: /PDF/ })).toHaveAttribute("href", "/api/targets/kepler-10/files/pdf");
    expect(screen.getByTestId("lightcurve-chart")).toBeInTheDocument();
    expect(screen.getByTestId("folded-chart")).toBeInTheDocument();
  });

  for (const slug of DEMO_SLUGS) {
    it(`renders the recorded package ${slug} without console errors`, () => {
      const errors = vi.spyOn(console, "error");
      const pkg = demoPackage(slug);
      renderWithI18n(<AnalysisView pkg={pkg} targets={TARGETS} />);
      expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(pkg.meta.target);
      expect(screen.getAllByRole("listitem", { name: /./ }).length).toBeGreaterThanOrEqual(10);
      expect(errors).not.toHaveBeenCalled();
    });
  }
});
