// @vitest-environment jsdom
import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { fixture } from "@/test/packages";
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
    expect(secondary).toHaveTextContent("Limits the status to Candidate");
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
});
