// @vitest-environment jsdom
import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { demoPackage, fixture } from "@/test/packages";
import { renderWithI18n } from "@/test/render";
import { ChecksList } from "./checks-list";

function row(name: string) {
  return screen.getByRole("listitem", { name });
}

describe("ChecksList", () => {
  it("shows the failed centroid check with its value and limit", () => {
    renderWithI18n(<ChecksList pkg={fixture("fp-suspect-centroid")} />);
    const centroid = row("Centroid offset");
    expect(centroid).toHaveTextContent("Failed");
    expect(centroid).toHaveTextContent("4.3″");
    expect(centroid).toHaveTextContent("1.5″");
    expect(centroid).toHaveTextContent("Raises false-positive suspicion");
  });

  it("writes Not tested for an untested check, never a zero", () => {
    renderWithI18n(<ChecksList pkg={fixture("fp-suspect-centroid")} />);
    const secondary = row("Secondary eclipse");
    expect(secondary).toHaveTextContent("Not tested");
    expect(secondary.textContent).not.toMatch(/(^|[^\d.])0(\.0+)?σ/);
    // untested caps, but this target is already a suspected false positive (higher priority)
    expect(secondary).toHaveTextContent("No effect here: a higher-priority result sets the status");
  });

  it("gives a passed check its would-be effect", () => {
    renderWithI18n(<ChecksList pkg={fixture("fp-suspect-centroid")} />);
    expect(row("Odd/even depth")).toHaveTextContent("Would rule out a planet");
  });

  it("renders every check with a why-it-matters sentence", () => {
    renderWithI18n(<ChecksList pkg={fixture("known")} />);
    expect(screen.getAllByRole("listitem")).toHaveLength(10);
    expect(row("Catalogue match")).toHaveTextContent("0.83749 d");
    expect(row("Centroid shift")).toHaveTextContent("0.0006″");
  });

  it("uses Turkish copy when the UI is Turkish", () => {
    renderWithI18n(<ChecksList pkg={fixture("fp-suspect-centroid")} />, "tr");
    expect(screen.getByRole("listitem", { name: "Centroid ofseti" })).toHaveTextContent("Kaldı");
  });

  it("does not claim an effect for a failure that a higher-priority result overrides", () => {
    renderWithI18n(<ChecksList pkg={demoPackage("kepler-10")} />);
    const ml = row("Classifier probability");
    expect(ml).toHaveTextContent("Failed");
    expect(ml).not.toHaveTextContent("Limits the status to Candidate");
    expect(ml).toHaveTextContent("Overridden by the catalogue match");
  });

  it("marks a capping failure under a false positive as having no effect", () => {
    renderWithI18n(<ChecksList pkg={demoPackage("koi-754")} />);
    const ml = row("Classifier probability");
    expect(ml).not.toHaveTextContent("Limits the status to Candidate");
    expect(ml).toHaveTextContent("No effect here: a higher-priority result sets the status");
    expect(row("Odd/even depth")).toHaveTextContent("Rules out a planet");
  });

  it("keeps the actual effect when the failure set the status", () => {
    renderWithI18n(<ChecksList pkg={demoPackage("k08030")} />);
    expect(row("Classifier probability")).toHaveTextContent("Limits the status to Candidate");
  });

  it("states both parts of the centroid pass condition for each method", () => {
    renderWithI18n(<ChecksList pkg={fixture("fp-suspect-centroid")} />);
    const diff = row("Centroid offset");
    expect(diff).toHaveTextContent("≤ 1.5″ or ≤ 5σ");
    expect(diff).toHaveTextContent("4.3″, 34.7σ");
  });

  it("uses the light-curve centroid limits when there is no difference image", () => {
    renderWithI18n(<ChecksList pkg={fixture("known")} />);
    expect(row("Centroid shift")).toHaveTextContent("< 0.4″ or < 3σ");
  });

  it("shows the full secondary-eclipse pass condition (a 11.4σ eclipse can pass)", () => {
    renderWithI18n(<ChecksList pkg={demoPackage("kepler-7")} />);
    const secondary = row("Secondary eclipse");
    expect(secondary).toHaveTextContent("Passed");
    expect(secondary).toHaveTextContent("11.4σ");
    expect(secondary).toHaveTextContent("< 3σ or depth < 10% of primary");
  });

  it("says a significant secondary eclipse passed because it is shallow (Kepler-7, 11.4σ)", () => {
    renderWithI18n(<ChecksList pkg={demoPackage("kepler-7")} />);
    const secondary = row("Secondary eclipse");
    expect(secondary).toHaveTextContent("Significant, but shallower than 10% of the transit depth");
    expect(secondary).not.toHaveTextContent("No dip at phase 0.5");
  });

  it("says there is no dip when the secondary-eclipse value is negative (KOI-754, −3.66σ)", () => {
    renderWithI18n(<ChecksList pkg={demoPackage("koi-754")} />);
    const secondary = row("Secondary eclipse");
    expect(secondary).toHaveTextContent("−3.66σ");
    expect(secondary).toHaveTextContent("No dip at phase 0.5");
    expect(secondary).not.toHaveTextContent("Significant, but shallower");
  });

  it("adds no qualifier to an ordinary secondary-eclipse pass (Kepler-10, 2.47σ)", () => {
    renderWithI18n(<ChecksList pkg={demoPackage("kepler-10")} />);
    const secondary = row("Secondary eclipse");
    expect(secondary).toHaveTextContent("2.47σ");
    expect(secondary).not.toHaveTextContent("Significant, but shallower");
    expect(secondary).not.toHaveTextContent("No dip at phase 0.5");
  });

  it("uses the Turkish secondary-eclipse qualifiers", () => {
    const { unmount } = renderWithI18n(<ChecksList pkg={demoPackage("kepler-7")} />, "tr");
    expect(screen.getByRole("listitem", { name: "İkincil tutulma" })).toHaveTextContent(
      "Anlamlı, ancak geçiş derinliğinin %10'undan sığ",
    );
    unmount();
    renderWithI18n(<ChecksList pkg={demoPackage("koi-754")} />, "tr");
    expect(screen.getByRole("listitem", { name: "İkincil tutulma" })).toHaveTextContent("Faz 0.5'te düşüş yok");
  });

  it("shows SNR as a plain number with a plain limit, no σ", () => {
    renderWithI18n(<ChecksList pkg={demoPackage("koi-1811")} />);
    const snr = row("Signal-to-noise");
    expect(snr).toHaveTextContent("149.9");
    expect(snr).toHaveTextContent("≥ 10");
    expect(snr.textContent).not.toContain("σ");
  });
});
