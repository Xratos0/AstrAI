import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, ApiUnavailableError, getBenchmark, getHealth, getPackage, getTargets, HEALTH_TIMEOUT_MS } from "./api";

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
