import { afterEach, describe, expect, it, vi } from "vitest";
import {
  ApiError,
  ApiUnavailableError,
  cancelLive,
  getBenchmark,
  getHealth,
  getLiveJob,
  getPackage,
  getTargets,
  HEALTH_TIMEOUT_MS,
  startLive,
} from "./api";

function respond(status: number, body: unknown = {}) {
  return vi.fn<typeof fetch>(async () => new Response(JSON.stringify(body), { status }));
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

describe("api client", () => {
  it("returns null for an unknown package (404)", async () => {
    vi.stubGlobal("fetch", respond(404, { detail: "unknown_target" }));
    await expect(getPackage("nope")).resolves.toBeNull();
  });

  it("returns null when the benchmark summary was never built (404 benchmark_unavailable)", async () => {
    vi.stubGlobal("fetch", respond(404, { detail: "benchmark_unavailable" }));
    await expect(getBenchmark()).resolves.toBeNull();
  });

  it("throws ApiUnavailableError on a network error", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => { throw new TypeError("fetch failed"); }));
    await expect(getTargets()).rejects.toBeInstanceOf(ApiUnavailableError);
    await expect(getPackage("kepler-10")).rejects.toBeInstanceOf(ApiUnavailableError);
  });

  it("throws ApiUnavailableError when a gateway answers 502, 503 or 504", async () => {
    for (const status of [502, 503, 504]) {
      vi.stubGlobal("fetch", respond(status));
      await expect(getBenchmark()).rejects.toBeInstanceOf(ApiUnavailableError);
    }
  });

  it("throws ApiError (not ApiUnavailableError) for a real 500 from the API", async () => {
    vi.stubGlobal("fetch", respond(500));
    const err = await getPackage("kepler-10").catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err).not.toBeInstanceOf(ApiUnavailableError);
    expect((err as ApiError).status).toBe(500);
  });

  it("calls the server-side base URL and returns JSON", async () => {
    const fetchMock = respond(200, [{ slug: "kepler-10" }]);
    vi.stubGlobal("fetch", fetchMock);
    await expect(getTargets()).resolves.toEqual([{ slug: "kepler-10" }]);
    expect(fetchMock.mock.calls[0][0]).toBe("http://127.0.0.1:8765/api/targets");
  });

  it("honours ASTRAI_API_URL and encodes the slug", async () => {
    vi.stubEnv("ASTRAI_API_URL", "http://localhost:9000/");
    const fetchMock = respond(200, { meta: {} });
    vi.stubGlobal("fetch", fetchMock);
    await getPackage("a b");
    expect(fetchMock.mock.calls[0][0]).toBe("http://localhost:9000/api/targets/a%20b");
  });

  it("reports health, or null when the API is down", async () => {
    vi.stubGlobal("fetch", respond(200, { ok: true, mode: "demo" }));
    await expect(getHealth()).resolves.toEqual({ ok: true, mode: "demo" });
    vi.stubGlobal("fetch", vi.fn(async () => { throw new TypeError("fetch failed"); }));
    await expect(getHealth()).resolves.toBeNull();
  });

  it("gives up on a hung health check after HEALTH_TIMEOUT_MS and reports it as unavailable", async () => {
    vi.useFakeTimers();
    try {
      // A server that accepts the connection and never answers: the promise settles only on abort.
      const fetchMock = vi.fn<typeof fetch>(
        (_url, init) =>
          new Promise<Response>((_resolve, reject) => {
            init?.signal?.addEventListener("abort", () => reject(init.signal!.reason));
          }),
      );
      vi.stubGlobal("fetch", fetchMock);
      let settled: unknown = "pending";
      const health = getHealth().then((h) => (settled = h));
      await vi.advanceTimersByTimeAsync(HEALTH_TIMEOUT_MS - 1);
      expect(settled).toBe("pending");
      await vi.advanceTimersByTimeAsync(1);
      await health;
      expect(settled).toBeNull();
      expect(fetchMock.mock.calls[0][1]?.signal).toBeInstanceOf(AbortSignal);
    } finally {
      vi.useRealTimers();
    }
  });

  it("does not time out the other requests", async () => {
    const fetchMock = respond(200, []);
    vi.stubGlobal("fetch", fetchMock);
    await getTargets();
    expect(fetchMock.mock.calls[0][1]?.signal).toBeUndefined();
  });
});

describe("live client", () => {
  it("startLive posts the target and returns job_id and slug on 202", async () => {
    const fetchMock = respond(202, { job_id: "abc", slug: "live-kepler-5" });
    vi.stubGlobal("fetch", fetchMock);
    await expect(startLive("Kepler-5")).resolves.toEqual({ job_id: "abc", slug: "live-kepler-5" });
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("http://127.0.0.1:8765/api/live");
    expect(init?.method).toBe("POST");
    expect(init?.headers).toMatchObject({ "Content-Type": "application/json" });
    expect(JSON.parse(String(init?.body))).toEqual({ target: "Kepler-5" });
  });

  it("startLive maps 409 busy to { busy: job_id }", async () => {
    vi.stubGlobal("fetch", respond(409, { detail: "busy", job_id: "run-1" }));
    await expect(startLive("Kepler-5")).resolves.toEqual({ busy: "run-1" });
  });

  it("startLive throws ApiError(422) for an invalid target", async () => {
    vi.stubGlobal("fetch", respond(422, { detail: "invalid_target" }));
    const err = await startLive("!!").catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect((err as ApiError).status).toBe(422);
  });

  it("startLive throws ApiError for 500 and ApiUnavailableError for network errors and 503", async () => {
    vi.stubGlobal("fetch", respond(500, { detail: "internal" }));
    expect(((await startLive("x").catch((e: unknown) => e)) as ApiError).status).toBe(500);
    vi.stubGlobal("fetch", respond(503));
    await expect(startLive("x")).rejects.toBeInstanceOf(ApiUnavailableError);
    vi.stubGlobal("fetch", vi.fn(async () => { throw new TypeError("fetch failed"); }));
    await expect(startLive("x")).rejects.toBeInstanceOf(ApiUnavailableError);
  });

  it("getLiveJob returns the summary, or null on 404", async () => {
    const job = { job_id: "abc", state: "running" };
    const fetchMock = respond(200, job);
    vi.stubGlobal("fetch", fetchMock);
    await expect(getLiveJob("abc")).resolves.toEqual(job);
    expect(fetchMock.mock.calls[0][0]).toBe("http://127.0.0.1:8765/api/live/abc");
    vi.stubGlobal("fetch", respond(404, { detail: "unknown_job" }));
    await expect(getLiveJob("nope")).resolves.toBeNull();
  });

  it("cancelLive sends DELETE and returns the summary, or null on 404", async () => {
    const fetchMock = respond(200, { job_id: "abc", state: "cancelled" });
    vi.stubGlobal("fetch", fetchMock);
    await expect(cancelLive("abc")).resolves.toMatchObject({ state: "cancelled" });
    expect(fetchMock.mock.calls[0][1]?.method).toBe("DELETE");
    vi.stubGlobal("fetch", respond(404, { detail: "unknown_job" }));
    await expect(cancelLive("nope")).resolves.toBeNull();
  });
});
