// @vitest-environment jsdom
import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { renderWithI18n } from "@/test/render";
import { Downloads } from "./downloads";

const files = { pdf: "note.pdf", tex: "note.tex" };

describe("Downloads", () => {
  it("says the LaTeX link is source only and names each file's language in the English UI", () => {
    renderWithI18n(<Downloads slug="kepler-10" files={files} />);
    const pdf = screen.getByRole("link", { name: /Review note \(PDF\)/ });
    expect(pdf).toHaveTextContent("in Turkish");
    expect(pdf).toHaveAttribute("href", "/api/targets/kepler-10/files/pdf");
    const tex = screen.getByRole("link", { name: /LaTeX source \(figures not included\)/ });
    expect(tex).toHaveTextContent("English text, Turkish result labels");
    expect(tex).toHaveAttribute("href", "/api/targets/kepler-10/files/tex");
  });

  it("drops the redundant Turkish note on the PDF in the Turkish UI", () => {
    renderWithI18n(<Downloads slug="kepler-10" files={files} />, "tr");
    const pdf = screen.getByRole("link", { name: /İnceleme notu \(PDF\)/ });
    expect(pdf).not.toHaveTextContent("Türkçe");
    const tex = screen.getByRole("link", { name: /LaTeX kaynağı \(şekiller dahil değil\)/ });
    expect(tex).toHaveTextContent("İngilizce metin, Türkçe sonuç etiketleri");
  });

  it("renders nothing when the package has no note files", () => {
    const { container } = renderWithI18n(<Downloads slug="x" files={{ pdf: null, tex: null }} />);
    expect(container).toBeEmptyDOMElement();
  });
});
