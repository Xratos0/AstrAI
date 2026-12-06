// Typed client for the Python API (api/main.py).
// Server components call the API directly (ASTRAI_API_URL, default http://127.0.0.1:8765);
// the browser goes through the Next rewrite at /api/*.

import type { BenchmarkSummary, DemoTarget, Health, LiveJob, Package } from "./types";

export const DEFAULT_API_URL = "http://127.0.0.1:8765";

/** The API could not be reached: a network error, or a gateway answered 502 / 503 / 504. */
export class ApiUnavailableError extends Error {
  constructor(cause?: unknown) {
    super("AstrAI API is unavailable", { cause });
    this.name = "ApiUnavailableError";
  }
}

/** The API answered with an unexpected status (a 4xx other than 404, or a real 500). */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly path: string,
  ) {
    super(`AstrAI API returned ${status} for ${path}`);
    this.name = "ApiError";
  }
}

function baseUrl(): string {
  if (typeof window !== "undefined") return "";
  return (process.env.ASTRAI_API_URL || DEFAULT_API_URL).replace(/\/+$/, "");
}

/** Statuses that mean "nothing is answering behind the gateway". A 500 is the API's own error. */
const GATEWAY_DOWN = new Set([502, 503, 504]);

async function send(path: string, init: RequestInit = {}): Promise<Response> {
  try {
    return await fetch(`${baseUrl()}${path}`, { cache: "no-store", ...init });
  } catch (err) {
    throw new ApiUnavailableError(err);
  }
}

/** Resolves to null on 404 so callers can render "not found" instead of an error. */
async function request<T>(path: string, signal?: AbortSignal, init?: RequestInit): Promise<T | null> {
  const res = await send(path, { ...init, signal });
  if (res.status === 404) return null;
  if (GATEWAY_DOWN.has(res.status)) throw new ApiUnavailableError(`HTTP ${res.status}`);
  if (!res.ok) throw new ApiError(res.status, path);
  return (await res.json()) as T;
}

async function requestRequired<T>(path: string): Promise<T> {
  const data = await request<T>(path);
  if (data === null) throw new ApiError(404, path);
  return data;
}

export function getTargets(): Promise<DemoTarget[]> {
  return requestRequired<DemoTarget[]>("/api/targets");
}

export function getPackage(slug: string): Promise<Package | null> {
  return request<Package>(`/api/targets/${encodeURIComponent(slug)}`);
}

/** Resolves to null on 404 (`benchmark_unavailable`: demo/benchmark.json has not been built). */
export function getBenchmark(): Promise<BenchmarkSummary | null> {
  return request<BenchmarkSummary>("/api/benchmark");
}

/** The header waits at most this long for /api/health before rendering without the demo badge. */
export const HEALTH_TIMEOUT_MS = 1500;

/**
 * Health never throws: null means the API is not reachable or did not answer (body included) within
 * HEALTH_TIMEOUT_MS, so a hung API cannot hold up every page render.
 */
export async function getHealth(): Promise<Health | null> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(new DOMException("health check timed out", "TimeoutError")), HEALTH_TIMEOUT_MS);
  try {
    return await request<Health>("/api/health", controller.signal);
  } catch {
    return null;
  } finally {
    clearTimeout(timer);
  }
}

/** Browser-facing download URL for the recorded PDF / LaTeX note. */
export function fileUrl(slug: string, kind: "pdf" | "tex"): string {
  return `/api/targets/${encodeURIComponent(slug)}/files/${kind}`;
}

/**
 * Starts a live analysis. 202 -> { job_id, slug }; 409 (another run is active) -> { busy: job_id };
 * 422 (invalid target name) and 500 throw ApiError.
 */
export async function startLive(target: string): Promise<{ job_id: string; slug: string } | { busy: string }> {
  const path = "/api/live";
  const res = await send(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ target }),
  });
  if (GATEWAY_DOWN.has(res.status)) throw new ApiUnavailableError(`HTTP ${res.status}`);
  if (res.status === 409) {
    const body = (await res.json().catch(() => null)) as { job_id?: unknown } | null;
    if (typeof body?.job_id !== "string") throw new ApiError(409, path);
    return { busy: body.job_id };
  }
  if (!res.ok) throw new ApiError(res.status, path);
  return (await res.json()) as { job_id: string; slug: string };
}

/** Resolves to null when the job id is unknown (404). */
export function getLiveJob(id: string): Promise<LiveJob | null> {
  return request<LiveJob>(`/api/live/${encodeURIComponent(id)}`);
}

/** Cancels a running job; resolves to the updated summary, or null when the job id is unknown. */
export function cancelLive(id: string): Promise<LiveJob | null> {
  return request<LiveJob>(`/api/live/${encodeURIComponent(id)}`, undefined, { method: "DELETE" });
}
