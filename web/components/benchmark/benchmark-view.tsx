"use client";

import { useI18n } from "@/components/i18n-provider";
import { fill } from "@/lib/template";
import type { BenchmarkSummary } from "@/lib/types";
import { Breakdown } from "./breakdown";
import { Caveats } from "./caveats";
import { KpiGrid } from "./kpi-grid";
import { PeriodAccuracyChart } from "./period-accuracy-chart";
import { RoundsChart } from "./rounds-chart";
import { TargetsTable } from "./targets-table";

/**
 * Order follows the argument: the honest headline, the limits on it, how it got there (rounds), how
 * close the periods are, where it fails, then every row for anyone who wants to check.
 */
export function BenchmarkView({ summary }: { summary: BenchmarkSummary }) {
  const { dict } = useI18n();
  const t = dict.benchmark;
  return (
    <div className="space-y-10">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight">{t.title}</h1>
        <p className="mt-2 max-w-[75ch] text-sm leading-relaxed text-muted-foreground sm:text-base">{t.lede}</p>
        <p className="mt-2 font-mono text-xs text-muted-foreground">
          {fill(t.provenance, { date: summary.provenance.generated_at.slice(0, 10) })}
        </p>
      </header>

      <div className="space-y-4">
        <KpiGrid summary={summary} />
        <Caveats />
      </div>

      <div className="grid gap-4 xl:grid-cols-2">
        <RoundsChart rounds={summary.rounds} />
        <PeriodAccuracyChart rows={summary.targets} />
      </div>

      <Breakdown headline={summary.headline} />

      <section aria-labelledby="benchmark-targets">
        <h2 id="benchmark-targets" className="text-lg font-semibold tracking-tight">
          {t.targets.title}
        </h2>
        <p className="mt-1 text-sm text-muted-foreground">{t.targets.intro}</p>
        <div className="mt-4">
          <TargetsTable rows={summary.targets} />
        </div>
      </section>
    </div>
  );
}
