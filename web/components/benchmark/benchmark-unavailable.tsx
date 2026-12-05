"use client";

import { useI18n } from "@/components/i18n-provider";
import { Code, fillNodes } from "@/lib/template";

/** The API answered 404 benchmark_unavailable: it runs, but demo/benchmark.json has not been built. */
export function BenchmarkUnavailable() {
  const { dict } = useI18n();
  const t = dict.benchmark.unavailable;
  return (
    <section role="status" aria-labelledby="benchmark-unavailable-title" className="max-w-xl rounded-lg border bg-card p-5 sm:p-6">
      <h1 id="benchmark-unavailable-title" className="text-base font-semibold">
        {t.title}
      </h1>
      <p className="mt-2 text-sm leading-relaxed">
        {fillNodes(t.body, { file: <Code>demo/benchmark.json</Code>, command: <Code>python -m scripts.build_benchmark</Code> })}
      </p>
    </section>
  );
}
