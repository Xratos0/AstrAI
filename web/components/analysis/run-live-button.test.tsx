// @vitest-environment jsdom
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError, ApiUnavailableError } from "@/lib/api";
import { renderWithI18n } from "@/test/render";
import { RunLiveButton } from "./run-live-button";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));
const startLive = vi.fn();
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), startLive: (t: string) => startLive(t) }));

beforeEach(() => {
  push.mockReset();
  startLive.mockReset();
});

describe("RunLiveButton", () => {
  it("offers 'Run live anyway' for a recorded analysis", () => {
    renderWithI18n(<RunLiveButton target="Kepler-10" mode="recorded" />);
    expect(screen.getByRole("button", { name: "Run live anyway" })).toBeInTheDocument();
  });

  it("offers 'Run again' for a live analysis", () => {
    renderWithI18n(<RunLiveButton target="Kepler-9" mode="live" />);
    expect(screen.getByRole("button", { name: "Run again" })).toBeInTheDocument();
  });

  it("starts the same target name and opens the job", async () => {
    startLive.mockResolvedValue({ job_id: "j7", slug: "live-kepler-10" });
    renderWithI18n(<RunLiveButton target="Kepler-10" mode="recorded" />);
    await userEvent.click(screen.getByRole("button", { name: "Run live anyway" }));
    expect(startLive).toHaveBeenCalledWith("Kepler-10");
    await waitFor(() => expect(push).toHaveBeenCalledWith("/live/j7"));
  });

  it("opens the running job when another analysis is busy", async () => {
    startLive.mockResolvedValue({ busy: "j3" });
    renderWithI18n(<RunLiveButton target="Kepler-9" mode="live" />);
    await userEvent.click(screen.getByRole("button", { name: "Run again" }));
    await waitFor(() => expect(push).toHaveBeenCalledWith("/live/j3?busy=1"));
  });

  it("reports start failures", async () => {
    startLive.mockRejectedValue(new ApiError(500, "/api/live"));
    renderWithI18n(<RunLiveButton target="Kepler-9" mode="live" />);
    await userEvent.click(screen.getByRole("button", { name: "Run again" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("The analysis could not be started.");
    expect(push).not.toHaveBeenCalled();
  });

  it("reports an unreachable API", async () => {
    startLive.mockRejectedValue(new ApiUnavailableError());
    renderWithI18n(<RunLiveButton target="Kepler-9" mode="live" />);
    await userEvent.click(screen.getByRole("button", { name: "Run again" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Python API is not running");
  });
});
