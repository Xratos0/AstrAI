// @vitest-environment jsdom
import { screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { fixture } from "@/test/packages";
import { renderWithI18n } from "@/test/render";
import { ParamsTable } from "./params-table";
import { StarCard } from "./star-card";

describe("ParamsTable", () => {
  it("shows a measured value whose uncertainty is missing as Not measured", () => {
    renderWithI18n(<ParamsTable pkg={fixture("fp-suspect-centroid")} />);
    const rpRs = screen.getByRole("row", { name: /Radius ratio/ });
    expect(rpRs).toHaveTextContent("0.0643");
    expect(within(rpRs).getByText("Not measured")).toBeInTheDocument();
  });

  it("flags Rp and T_eq when the star uses solar values", () => {
    renderWithI18n(<ParamsTable pkg={fixture("fp-suspect-centroid")} />);
    const marks = screen.getAllByRole("button", { name: /solar values/i });
    expect(marks).toHaveLength(2);
    expect(within(screen.getByRole("row", { name: /Planet radius/ })).getByRole("button")).toBeInTheDocument();
    expect(within(screen.getByRole("row", { name: /Equilibrium temperature/ })).getByRole("button")).toBeInTheDocument();
  });

  it("has no solar warning for a catalogued star", () => {
    renderWithI18n(<ParamsTable pkg={fixture("known")} />);
    expect(screen.queryByRole("button", { name: /solar values/i })).toBeNull();
    expect(screen.getByRole("row", { name: /Period/ })).toHaveTextContent("0.83749");
  });
});

describe("StarCard", () => {
  it("shows a visible warning box for the solar fallback", () => {
    renderWithI18n(<StarCard star={fixture("fp-suspect-centroid").star} />);
    expect(screen.getByRole("note")).toHaveTextContent(/solar values/i);
  });

  it("labels the catalogue source", () => {
    renderWithI18n(<StarCard star={fixture("known").star} />);
    expect(screen.getByText("NASA Exoplanet Archive")).toBeInTheDocument();
    expect(screen.queryByRole("note")).toBeNull();
  });
});
