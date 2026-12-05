import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiUnavailableError, getBenchmark, getHealth, getPackage, getTargets } from "./api";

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

  it("throws ApiUnavailableError on a network error", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => { throw new TypeError("fetch failed"); }));
    await expect(getTargets()).rejects.toBeInstanceOf(ApiUnavailableError);
    await expect(getPackage("kepler-10")).rejects.toBeInstanceOf(ApiUnavailableError);
  });

  it("throws ApiUnavailableError when the proxy answers 5xx", async () => {
    vi.stubGlobal("fetch", respond(502));
    await expect(getBenchmark()).rejects.toBeInstanceOf(ApiUnavailableError);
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
});
