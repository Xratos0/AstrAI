"use client";

import { useId } from "react";
import { useI18n } from "@/components/i18n-provider";
import { headlineFractions, KPI_KEYS } from "@/lib/benchmark";
import { formatCI, formatPct } from "@/lib/format";
import { fill } from "@/lib/template";
import type { BenchmarkSummary, RoundMetricKey } from "@/lib/types";

function total(counts: Partial<Record<string, number>> | undefined): number {
  return Object.values(counts ?? {}).reduce<number>((a, n) => a + (n ?? 0), 0);
}

/**
 * The headline: held-out test half, second look (test_v2), each rate with its 95% bootstrap interval and
 * the first look underneath. Dev rounds never appear here. Numbers render as text from the first paint
 * (no count-up animation), so a screenshot always shows the real values.
 */
export function KpiGrid({ summary }: { summary: BenchmarkSummary }) {
  const { dict } = useI18n();
  const t = dict.benchmark.headline;
  const headingId = useId();
  const { headline, first_look } = summary;
  const fractions = headlineFractions(summary);

  return (
    <section aria-labelledby={headingId}>
      <h2 id={headingId} className="text-lg font-semibold tracking-tight">
        {t.title}
      </h2>
      <p className="mt-1 max-w-prose text-sm text-muted-foreground">
        {fill(t.body, {
          n: headline.n,
          confirmed: total(headline.confusion.confirmed),
          fp: total(headline.confusion.false_positive),
        })}
      </p>
      <div className="mt-4 grid rounded-lg border bg-card sm:grid-cols-2 lg:grid-cols-4">
        {KPI_KEYS.map((key, i) => (
          <Kpi
            key={key}
            metric={key}
            value={formatPct(headline.metrics[key])}
            ci={formatCI(headline.ci[key])}
            firstLook={formatPct(first_look.metrics[key])}
            fraction={fractions[key]}
            className={[
              i > 0 ? "border-t" : "",
              i === 1 ? "sm:border-t-0 sm:border-l" : "",
              i === 2 ? "lg:border-t-0 lg:border-l" : "",
              i === 3 ? "sm:border-l lg:border-t-0" : "",
            ].join(" ")}
          />
        ))}
      </div>
    </section>
  );
}

function Kpi({
  metric,
  value,
  ci,
  firstLook,
  fraction,
  className,
}: {
  metric: RoundMetricKey;
  value: string | null;
  ci: string | null;
  firstLook: string | null;
  fraction?: { num: number; den: number };
  className: string;
}) {
  const { dict } = useI18n();
  const t = dict.benchmark.headline;
  const copy = t.kpi[metric];
  const labelId = useId();
  const notMeasured = dict.common.notMeasured;

  return (
    <div role="group" aria-labelledby={labelId} className={`flex flex-col p-4 sm:p-5 ${className}`}>
      <p id={labelId} className="text-sm font-medium">
        {copy.label}
      </p>
      <p className="mt-2 font-mono text-4xl leading-none font-medium tracking-tight tabular-nums">
        {value ?? notMeasured}
      </p>
      <p className="mt-2 font-mono text-xs text-muted-foreground tabular-nums">
        {ci ? fill(t.ci, { range: ci }) : notMeasured}
      </p>
      {fraction && (
        <p className="font-mono text-xs text-muted-foreground tabular-nums">{fill(t.fraction, fraction)}</p>
      )}
      <p className="mt-3 text-xs leading-relaxed text-muted-foreground">{copy.hint}</p>
      {metric === "planet_false_fp_rate" && <p className="mt-1 text-xs font-medium">{t.lowerIsBetter}</p>}
      <div aria-hidden="true" className="min-h-4 flex-1" />
      <p className="border-t pt-2 font-mono text-xs text-muted-foreground tabular-nums">
        {fill(t.firstLook, { value: firstLook ?? notMeasured })}
      </p>
    </div>
  );
}
