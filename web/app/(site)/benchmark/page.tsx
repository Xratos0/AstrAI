import type { Metadata } from "next";
import { ApiUnavailable } from "@/components/api-unavailable";
import { BenchmarkUnavailable } from "@/components/benchmark/benchmark-unavailable";
import { BenchmarkView } from "@/components/benchmark/benchmark-view";
import { ApiUnavailableError, getBenchmark } from "@/lib/api";
import { getRequestDict } from "@/lib/i18n/server";
import type { BenchmarkSummary } from "@/lib/types";

export async function generateMetadata(): Promise<Metadata> {
  const dict = await getRequestDict();
  return { title: dict.benchmark.title };
}

export default async function BenchmarkPage() {
  let summary: BenchmarkSummary | null;
  try {
    summary = await getBenchmark();
  } catch (err) {
    if (err instanceof ApiUnavailableError) return <ApiUnavailable level={1} />;
    throw err;
  }
  // 404 benchmark_unavailable: the API runs but demo/benchmark.json was never built.
  if (!summary) return <BenchmarkUnavailable />;
  return <BenchmarkView summary={summary} />;
}
