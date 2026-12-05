// @vitest-environment jsdom
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { fixture } from "@/test/packages";
import { renderWithI18n } from "@/test/render";
import { LlmSection, stripEmoji } from "./llm-section";

describe("LlmSection", () => {
  it("is not rendered at all when there is no language-model text", () => {
    const { container } = renderWithI18n(<LlmSection llm={null} />);
    expect(container).toBeEmptyDOMElement();
  });

  it("is collapsed by default and says it cannot change the status", () => {
    renderWithI18n(<LlmSection llm={fixture("known").llm} />);
    expect(screen.getByRole("button", { name: /Language model summary/ })).toHaveAttribute("aria-expanded", "false");
    expect(screen.getByText(/cannot change the status/)).toBeInTheDocument();
    expect(screen.queryByText(/SİSTEM KARARI/)).toBeNull();
  });

  it("labels a Turkish text in the English UI and renders markdown without emoji", async () => {
    renderWithI18n(<LlmSection llm={fixture("known").llm} />);
    expect(screen.getByText("Turkish")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /Language model summary/ }));
    const heading = screen.getByRole("heading", { name: /SİSTEM KARARI/ });
    expect(heading.textContent).not.toMatch(/\p{Extended_Pictographic}|\uFE0F/u);
    expect(screen.getByText("Kepler-10 b").tagName).toBe("STRONG");
  });

  it("has no language label when the text matches the UI language", () => {
    renderWithI18n(<LlmSection llm={fixture("known").llm} />, "tr");
    expect(screen.queryByText("Türkçe")).toBeNull();
    expect(screen.queryByText("İngilizce")).toBeNull();
  });

  it("strips emoji and variation selectors but keeps the rest", () => {
    expect(stripEmoji("## 🏛️ AJAN 1 ⚖ x ✓ $a$")).toBe("## AJAN 1 x ✓ $a$");
  });

  it("keeps TeX spans verbatim instead of reading them as emphasis", async () => {
    renderWithI18n(<LlmSection llm={fixture("known").llm} />);
    await userEvent.click(screen.getByRole("button", { name: /Language model summary/ }));
    const tex = screen.getByText(String.raw`a \approx 0.0169`);
    expect(tex.tagName).toBe("CODE");
    expect(document.body.textContent).not.toContain("$");
  });
});
