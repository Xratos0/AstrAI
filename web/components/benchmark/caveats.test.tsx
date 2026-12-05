// @vitest-environment jsdom
import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { renderWithI18n } from "@/test/render";
import { Caveats } from "./caveats";

describe("Caveats", () => {
  it("states that the test half was used twice and that dev rounds 4 and 5 are in-sample", () => {
    const { container } = renderWithI18n(<Caveats />);
    expect(screen.getByRole("heading", { level: 2 })).toBeInTheDocument();
    expect(container).toHaveTextContent(/test half was used twice/i);
    expect(container).toHaveTextContent("313fdca");
    expect(container).toHaveTextContent("1b5b4d5");
    expect(container).toHaveTextContent(/dev rounds 4 and 5 are in-sample/i);
    expect(container).toHaveTextContent(/5 of the 100 test stars/);
    expect(container).toHaveTextContent(/never confirms a planet/);
    expect(screen.getByText("docs/benchmark-writeup.md")).toBeInTheDocument();
    expect(screen.getAllByRole("listitem")).toHaveLength(4);
  });

  it("renders in Turkish", () => {
    const { container } = renderWithI18n(<Caveats />, "tr");
    expect(container).toHaveTextContent(/test yarısı iki kez kullanıldı/i);
    expect(container).toHaveTextContent(/örneklem içi/);
  });
});
