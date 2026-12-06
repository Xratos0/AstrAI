// @vitest-environment jsdom
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError, ApiUnavailableError } from "@/lib/api";
import { renderWithI18n } from "@/test/render";
import type { DemoTarget } from "@/lib/types";
import { TargetPicker } from "./target-picker";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));
const startLive = vi.fn();
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), startLive: (t: string) => startLive(t) }));

const TARGETS: DemoTarget[] = [
  { slug: "kepler-10", target: "Kepler-10", mission: "Kepler", role: "small_rocky", source: "demo", status_code: "known_planet", generated_at: "2026-12-05T20:52:23Z" },
  { slug: "koi-754", target: "KIC 10848459", mission: "Kepler", role: "eclipsing_binary", source: "demo", status_code: "false_positive", generated_at: "2026-12-05T21:09:47Z" },
  { slug: "live-kepler-9", target: "Kepler-9", mission: "Kepler", role: null, source: "live", status_code: "candidate", generated_at: "2026-12-06T10:00:00Z" },
];

async function openAndType(text: string) {
  await userEvent.click(screen.getByRole("combobox", { name: /target/i }));
  await userEvent.type(screen.getByPlaceholderText(/search or enter/i), text);
}

beforeEach(() => {
  push.mockReset();
  startLive.mockReset();
});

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

  it("lists live targets in their own group with their real status and a Live tag", async () => {
    renderWithI18n(<TargetPicker current="kepler-10" targets={TARGETS} />);
    await userEvent.click(screen.getByRole("combobox", { name: /target/i }));
    expect(await screen.findByText("Live analyses")).toBeInTheDocument();
    const option = screen.getByRole("option", { name: /Kepler-9/ });
    expect(option).toHaveTextContent("Live");
    expect(option).toHaveTextContent("Candidate");
  });

  it("offers a live item for an unmatched name and starts it on click", async () => {
    startLive.mockResolvedValue({ job_id: "j1", slug: "live-kepler-5" });
    renderWithI18n(<TargetPicker current="kepler-10" targets={TARGETS} />);
    await openAndType("Kepler-5");
    await userEvent.click(await screen.findByRole("option", { name: "Analyze “Kepler-5” live" }));
    expect(startLive).toHaveBeenCalledWith("Kepler-5");
    await waitFor(() => expect(push).toHaveBeenCalledWith("/live/j1"));
  });

  it("starts the live item with Enter", async () => {
    startLive.mockResolvedValue({ job_id: "j2", slug: "live-kepler-5" });
    renderWithI18n(<TargetPicker current="kepler-10" targets={TARGETS} />);
    await openAndType("Kepler-5");
    await screen.findByRole("option", { name: /live/i });
    await userEvent.keyboard("{Enter}");
    await waitFor(() => expect(push).toHaveBeenCalledWith("/live/j2"));
  });

  it("puts the matching demo target first and words the item 'live anyway'", async () => {
    renderWithI18n(<TargetPicker current="koi-754" targets={TARGETS} />);
    await openAndType("kepler 10");
    const options = await screen.findAllByRole("option");
    expect(options[0]).toHaveTextContent("Kepler-10");
    expect(screen.getByRole("option", { name: "Run “kepler 10” live anyway" })).toBeInTheDocument();
    expect(screen.queryByRole("option", { name: /^Analyze/ })).not.toBeInTheDocument();
  });

  it("treats an existing live package as a match too", async () => {
    renderWithI18n(<TargetPicker current="kepler-10" targets={TARGETS} />);
    await openAndType("kepler 9");
    expect(await screen.findByRole("option", { name: /live anyway/ })).toBeInTheDocument();
  });

  it("navigates to the running job when another analysis is busy", async () => {
    startLive.mockResolvedValue({ busy: "j9" });
    renderWithI18n(<TargetPicker current="kepler-10" targets={TARGETS} />);
    await openAndType("Kepler-5");
    await userEvent.click(await screen.findByRole("option", { name: /Analyze/ }));
    await waitFor(() => expect(push).toHaveBeenCalledWith("/live/j9?busy=1"));
  });

  it("shows the busy state while starting", async () => {
    startLive.mockReturnValue(new Promise(() => {}));
    renderWithI18n(<TargetPicker current="kepler-10" targets={TARGETS} />);
    await openAndType("Kepler-5");
    await userEvent.click(await screen.findByRole("option", { name: /Analyze/ }));
    const trigger = screen.getByRole("combobox", { name: /target/i });
    expect(trigger).toHaveAttribute("aria-busy", "true");
    expect(trigger).toHaveTextContent("Starting…");
  });

  it("shows the name rule inline on 422", async () => {
    startLive.mockRejectedValue(new ApiError(422, "/api/live"));
    renderWithI18n(<TargetPicker current="kepler-10" targets={TARGETS} />);
    await openAndType("Kepler-5!");
    await userEvent.click(await screen.findByRole("option", { name: /Analyze/ }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Use letters, digits, spaces and . _ + - (up to 40 characters).");
    expect(push).not.toHaveBeenCalled();
  });

  it("shows the unavailable message inline when the API is down", async () => {
    startLive.mockRejectedValue(new ApiUnavailableError());
    renderWithI18n(<TargetPicker current="kepler-10" targets={TARGETS} />);
    await openAndType("Kepler-5");
    await userEvent.click(await screen.findByRole("option", { name: /Analyze/ }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Python API is not running");
  });

  it("uses Turkish copy", async () => {
    renderWithI18n(<TargetPicker current="kepler-10" targets={TARGETS} />, "tr");
    await userEvent.click(screen.getByRole("combobox", { name: /hedef/i }));
    await userEvent.type(screen.getByPlaceholderText(/hedef ara/i), "Kepler-5");
    expect(await screen.findByRole("option", { name: "“Kepler-5” için canlı analiz başlat" })).toBeInTheDocument();
  });
});
