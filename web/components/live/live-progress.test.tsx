// @vitest-environment jsdom
import { act, fireEvent, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiUnavailableError } from "@/lib/api";
import { renderWithI18n } from "@/test/render";
import type { LiveJob, StepCode, StepState } from "@/lib/types";
import { LiveProgress } from "./live-progress";

const replace = vi.fn();
const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace, push }) }));
const getLiveJob = vi.fn();
const cancelLive = vi.fn();
const startLive = vi.fn();
vi.mock("@/lib/api", async (orig) => ({
  ...(await orig<typeof import("@/lib/api")>()),
  getLiveJob: (id: string) => getLiveJob(id),
  cancelLive: (id: string) => cancelLive(id),
  startLive: (t: string) => startLive(t),
}));

const CODES: StepCode[] = ["star", "download", "search", "checks", "difference_image", "fit", "classify", "note"];
const START = Date.parse("2026-12-06T10:00:00Z");

function job(over: Partial<LiveJob> = {}, states: Partial<Record<StepCode, StepState>> = {}): LiveJob {
  return {
    job_id: "j1",
    target: "Kepler-9",
    slug: "live-kepler-9",
    state: "running",
    started_at: "2026-12-06T10:00:00Z",
    steps: CODES.map((code) => ({ code, state: states[code] ?? "pending" })),
    error_code: null,
    ...over,
  };
}

/** Lets the pending promise callbacks run, then moves the clock. */
async function advance(ms: number) {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms);
  });
}

async function mount(lang: "en" | "tr" = "en") {
  renderWithI18n(<LiveProgress jobId="j1" />, lang);
  await advance(0);
}

beforeEach(() => {
  vi.useFakeTimers({ now: START + 47_000 });
  for (const m of [replace, push, getLiveJob, cancelLive, startLive]) m.mockReset();
});
afterEach(() => vi.useRealTimers());

describe("LiveProgress", () => {
  it("shows the target, elapsed time, the usual duration and the eight steps with their states", async () => {
    getLiveJob.mockResolvedValue(job({}, { star: "done", download: "done", search: "done", checks: "running", difference_image: "running", fit: "skipped" }));
    await mount();
    expect(screen.getByRole("heading", { level: 1, name: /Kepler-9/ })).toBeInTheDocument();
    expect(screen.getByText("0:47")).toBeInTheDocument();
    expect(screen.getByText("A live analysis takes a few minutes, depending on the target and the machine.")).toBeInTheDocument();
    const items = within(screen.getByRole("list", { name: "Analysis steps" })).getAllByRole("listitem");
    expect(items.map((li) =>
        Array.from(li.querySelectorAll(":scope > span:not([aria-hidden])"))
          .map((el) => el.textContent)
          .join(" "),
      )).toEqual([
      "Star parameters Done",
      "Download light curves Done",
      "Transit search (BLS) Done",
      "False-positive checks Running",
      "Difference image Running",
      "Transit model fit (MCMC) Skipped",
      "Classifier and status Waiting",
      "Research note (PDF) Waiting",
    ]);
  });

  it("announces step changes politely and has no spinner or progress bar", async () => {
    getLiveJob.mockResolvedValue(job());
    await mount();
    const list = screen.getByRole("list", { name: "Analysis steps" });
    expect(list.closest("[aria-live]")).toHaveAttribute("aria-live", "polite");
    expect(screen.queryByRole("progressbar")).toBeNull();
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("polls once a second and updates the list and the elapsed time", async () => {
    getLiveJob.mockResolvedValueOnce(job({}, { star: "running" })).mockResolvedValue(job({}, { star: "done", download: "running" }));
    await mount();
    expect(getLiveJob).toHaveBeenCalledTimes(1);
    expect(getLiveJob).toHaveBeenCalledWith("j1");
    await advance(1000);
    expect(getLiveJob).toHaveBeenCalledTimes(2);
    const items = screen.getAllByRole("listitem");
    expect(items[0]).toHaveTextContent("Done");
    expect(items[1]).toHaveTextContent("Running");
    expect(screen.getByText("0:48")).toBeInTheDocument();
  });

  it("formats hours above one hour", async () => {
    vi.setSystemTime(START + 3_725_000);
    getLiveJob.mockResolvedValue(job());
    await mount();
    expect(screen.getByText("1:02:05")).toBeInTheDocument();
  });

  it("replaces the route with the analysis page when the job is done and stops polling", async () => {
    getLiveJob.mockResolvedValue(job({ state: "done" }, { note: "done" }));
    await mount();
    expect(replace).toHaveBeenCalledWith("/analysis/live-kepler-9");
    await advance(5000);
    expect(getLiveJob).toHaveBeenCalledTimes(1);
  });

  it.each([
    ["not_found", "No Kepler or TESS light curve was found for this name in the MAST archive."],
    ["network", "The MAST archive could not be reached."],
    ["timeout", "The analysis stopped after 20 minutes."],
    ["internal", "The analysis stopped with an internal error; details are in the server log."],
  ] as const)("explains a %s failure and stops polling", async (code, sentence) => {
    getLiveJob.mockResolvedValue(job({ state: "failed", error_code: code }));
    await mount();
    expect(screen.getByText(sentence)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Try again" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Cancel" })).toBeNull();
    await advance(5000);
    expect(getLiveJob).toHaveBeenCalledTimes(1);
  });

  it("shows steps of a failed job as stopped, never running", async () => {
    getLiveJob.mockResolvedValue(job({ state: "failed", error_code: "not_found" }, { star: "done", download: "running" }));
    await mount();
    const list = within(screen.getByRole("list", { name: "Analysis steps" }));
    expect(list.queryByText("Running")).toBeNull();
    expect(list.getByText("Stopped")).toBeInTheDocument();
  });

  it("shows steps of a cancelled job as stopped in Turkish", async () => {
    getLiveJob.mockResolvedValue(job({ state: "cancelled", error_code: "cancelled" }, { download: "running" }));
    await mount("tr");
    const list = within(screen.getByRole("list", { name: "Analiz adımları" }));
    expect(list.queryByText("Çalışıyor")).toBeNull();
    expect(list.getByText("Durdu")).toBeInTheDocument();
  });

  it("shows the busy line when opened after a busy answer", async () => {
    getLiveJob.mockResolvedValue(job({ target: "Kepler-5" }, { star: "running" }));
    renderWithI18n(<LiveProgress jobId="j1" busy />);
    await advance(0);
    expect(screen.getByText("An analysis is already running: Kepler-5.")).toBeInTheDocument();
  });

  it("has no busy line without the busy flag", async () => {
    getLiveJob.mockResolvedValue(job());
    await mount();
    expect(screen.queryByText(/already running/)).toBeNull();
  });

  it("Try again starts the same target and opens the new job", async () => {
    getLiveJob.mockResolvedValue(job({ state: "failed", error_code: "network" }));
    startLive.mockResolvedValue({ job_id: "j2", slug: "live-kepler-9" });
    await mount();
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    });
    expect(startLive).toHaveBeenCalledWith("Kepler-9");
    expect(push).toHaveBeenCalledWith("/live/j2");
  });

  it("Try again follows a busy answer to the running job", async () => {
    getLiveJob.mockResolvedValue(job({ state: "failed", error_code: "timeout" }));
    startLive.mockResolvedValue({ busy: "j9" });
    await mount();
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    });
    expect(push).toHaveBeenCalledWith("/live/j9?busy=1");
  });

  it("says so when Try again cannot start the analysis", async () => {
    getLiveJob.mockResolvedValue(job({ state: "failed", error_code: "network" }));
    startLive.mockRejectedValue(new ApiUnavailableError());
    await mount();
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    });
    expect(push).not.toHaveBeenCalled();
    expect(screen.getByRole("alert")).toHaveTextContent("Python API is not running");
  });

  it("Cancel calls cancelLive for the job", async () => {
    getLiveJob.mockResolvedValue(job());
    cancelLive.mockResolvedValue(job({ state: "cancelled", error_code: "cancelled" }));
    await mount();
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    });
    expect(cancelLive).toHaveBeenCalledWith("j1");
    expect(screen.getByText("Analysis cancelled.")).toBeInTheDocument();
  });

  it("ignores a poll answer that arrives after a successful cancel", async () => {
    let late!: (j: LiveJob) => void;
    getLiveJob.mockResolvedValueOnce(job()).mockReturnValueOnce(new Promise<LiveJob>((r) => (late = r))).mockResolvedValue(job());
    cancelLive.mockResolvedValue(job({ state: "cancelled", error_code: "cancelled" }));
    await mount();
    await advance(1000); // second poll is now in flight
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    });
    expect(screen.getByText("Analysis cancelled.")).toBeInTheDocument();
    await act(async () => late(job()));
    expect(screen.getByText("Analysis cancelled.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Cancel" })).toBeNull();
    await advance(5000);
    expect(getLiveJob).toHaveBeenCalledTimes(2);
  });

  it("shows the cancelled state with a link back to the targets", async () => {
    getLiveJob.mockResolvedValue(job({ state: "cancelled", error_code: "cancelled" }));
    await mount();
    expect(screen.getByText("Analysis cancelled.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Back to the analyses" })).toHaveAttribute("href", "/");
    expect(screen.queryByRole("button", { name: "Cancel" })).toBeNull();
  });

  it("says the job is no longer tracked when the server does not know it", async () => {
    getLiveJob.mockResolvedValue(null);
    await mount();
    expect(screen.getByText("This analysis is no longer tracked; the server may have restarted.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Back to the analyses" })).toBeInTheDocument();
    await advance(5000);
    expect(getLiveJob).toHaveBeenCalledTimes(1);
  });

  it("keeps polling through four network errors, then shows the API panel on the fifth", async () => {
    getLiveJob.mockRejectedValue(new ApiUnavailableError());
    await mount();
    for (let i = 0; i < 3; i++) await advance(1000);
    expect(getLiveJob).toHaveBeenCalledTimes(4);
    expect(screen.queryByText("Python API is not running")).toBeNull();
    await advance(1000);
    expect(screen.getByText("Python API is not running")).toBeInTheDocument();
    await advance(5000);
    expect(getLiveJob).toHaveBeenCalledTimes(5);
  });

  it("resets the failure count after a successful poll", async () => {
    getLiveJob
      .mockRejectedValueOnce(new ApiUnavailableError())
      .mockRejectedValueOnce(new ApiUnavailableError())
      .mockRejectedValueOnce(new ApiUnavailableError())
      .mockResolvedValueOnce(job())
      .mockRejectedValue(new ApiUnavailableError());
    await mount();
    for (let i = 0; i < 7; i++) await advance(1000);
    expect(screen.queryByText("Python API is not running")).toBeNull();
    expect(getLiveJob.mock.calls.length).toBeGreaterThan(7);
  });

  it("stops polling when unmounted", async () => {
    getLiveJob.mockResolvedValue(job());
    const { unmount } = renderWithI18n(<LiveProgress jobId="j1" />);
    await advance(0);
    unmount();
    await advance(5000);
    expect(getLiveJob).toHaveBeenCalledTimes(1);
  });

  it("renders in Turkish", async () => {
    getLiveJob.mockResolvedValue(job({}, { star: "done", search: "running" }));
    await mount("tr");
    expect(screen.getByText("Yıldız parametreleri")).toBeInTheDocument();
    expect(screen.getByText("Geçiş araması (BLS)")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "İptal" })).toBeInTheDocument();
  });
});
