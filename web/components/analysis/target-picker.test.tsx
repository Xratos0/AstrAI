// @vitest-environment jsdom
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { renderWithI18n } from "@/test/render";
import type { DemoTarget } from "@/lib/types";
import { TargetPicker } from "./target-picker";

const TARGETS: DemoTarget[] = [
  { slug: "kepler-10", target: "Kepler-10", mission: "Kepler", role: "small_rocky", status_code: "known_planet", generated_at: "2026-12-05T20:52:23Z" },
  { slug: "koi-754", target: "KIC 10848459", mission: "Kepler", role: "eclipsing_binary", status_code: "false_positive", generated_at: "2026-12-05T21:09:47Z" },
];

describe("TargetPicker", () => {
  it("lists the demo targets with status and role", async () => {
    renderWithI18n(<TargetPicker current="kepler-10" targets={TARGETS} />);
    const trigger = screen.getByRole("combobox", { name: /target/i });
    expect(trigger).toHaveTextContent("Kepler-10");
    await userEvent.click(trigger);
    const option = await screen.findByRole("option", { name: /KIC 10848459/ });
    expect(option).toHaveTextContent("False positive");
    expect(option).toHaveTextContent("Eclipsing binary");
  });
});
