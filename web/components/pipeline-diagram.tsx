// The How it works schema and step list. Pure components (no hooks, no client code): the page renders
// them on the server with the request's dictionary. Every threshold comes from lib/pipeline.ts, which a
// test pins to vetting.py and transit_analyzer.py.

import type { Dict } from "@/lib/i18n";
import { PIPELINE } from "@/lib/pipeline";
import { fill } from "@/lib/template";

type StepKey = keyof Dict["howItWorks"]["steps"];

const STEPS: StepKey[] = ["download", "clean", "search", "checks", "fit", "status"];

function thresholds(dict: Dict, step: StepKey): string[] {
  const s = dict.howItWorks.steps;
  const { clean, search, checks, fit, rules } = PIPELINE;
  switch (step) {
    case "download":
      return [];
    case "clean":
      return [fill(s.clean.clip, { sigma: clean.clipSigmaUpper }), fill(s.clean.window, { days: clean.windowDays })];
    case "search":
      return [
        fill(s.search.snr, { snr: search.snr }),
        fill(s.search.transits, { short: search.minTransitsShort, long: search.minTransitsLong, days: search.shortBandMaxDays }),
      ];
    case "checks":
      return [
        fill(s.checks.oddEven, { sigma: checks.oddEvenSigma }),
        fill(s.checks.secondary, { sigma: checks.secondarySigma, pct: Math.round(checks.secondaryRatio * 100) }),
        fill(s.checks.diffImage, { arcsec: checks.diffImageArcsec, sigma: checks.diffImageZ }),
        fill(s.checks.lcCentroid, { arcsec: checks.lcCentroidArcsec, sigma: checks.lcCentroidSigma }),
      ];
    case "fit":
      return [
        fill(s.fit.chain, { walkers: fit.walkers, steps: fit.steps }),
        fill(s.fit.benchmarkChain, { walkers: fit.fastWalkers, steps: fit.fastSteps }),
      ];
    case "status":
      return [
        fill(s.status.aRs, { value: rules.minARs }),
        fill(s.status.radius, { value: rules.maxRpEarth }),
        fill(s.status.keplerYear, { low: rules.keplerYear[0], high: rules.keplerYear[1] }),
        fill(s.status.snrCap, { value: rules.snrStrong }),
        fill(s.status.mlCap, { value: rules.mlProbCap }),
      ];
  }
}

function StepNumber({ n }: { n: number }) {
  return (
    <span aria-hidden="true" className="font-mono text-xs text-muted-foreground tabular-nums">
      {n}
    </span>
  );
}

/** Horizontal schema on wide screens, a vertical list on phones. Side branches are dashed: advisory only. */
export function PipelineDiagram({ dict }: { dict: Dict }) {
  const h = dict.howItWorks;
  return (
    <div className="grid gap-3 rounded-lg border bg-card p-4 sm:p-6 lg:grid-cols-6">
      <ol aria-label={h.diagramLabel} className="grid gap-3 lg:col-span-6 lg:grid-cols-6">
        {STEPS.map((key, i) => (
          <li
            key={key}
            // The status step carries the accent: it is the only step that decides the result.
            className={`relative flex items-baseline gap-2 rounded-md border bg-background px-3 py-3 ${key === "status" ? "border-primary" : ""} after:absolute after:top-full after:left-5 after:h-3 after:w-px after:bg-foreground/30 last:after:hidden lg:flex-col lg:gap-1 lg:after:top-1/2 lg:after:left-full lg:after:h-px lg:after:w-3`}
          >
            <StepNumber n={i + 1} />
            <span data-step-name className="text-sm font-medium">
              {h.steps[key].name}
            </span>
          </li>
        ))}
      </ol>
      <ul aria-label={h.sideLabel} className="grid gap-3 sm:grid-cols-2 lg:col-span-3 lg:col-start-4">
        <SideBranch name={h.side.ml.name} relation={h.feedsStatus} advisory={h.advisory} />
        <SideBranch name={h.side.llm.name} relation={h.afterStatus} advisory={h.advisory} />
      </ul>
    </div>
  );
}

function AdvisoryTag({ label }: { label: string }) {
  return (
    <span className="inline-flex h-5 items-center rounded-sm border border-dashed px-1.5 align-middle text-xs font-normal text-muted-foreground">
      {label}
    </span>
  );
}

function SideBranch({ name, relation, advisory }: { name: string; relation: string; advisory: string }) {
  return (
    <li className="rounded-md border border-dashed px-3 py-2.5">
      <span className="flex flex-wrap items-center gap-x-2 gap-y-1">
        <span className="text-sm font-medium">{name}</span>
        <AdvisoryTag label={advisory} />
      </span>
      <span className="mt-1 block text-xs text-muted-foreground">{relation}</span>
    </li>
  );
}

/** One short paragraph per step with the thresholds it applies. */
export function PipelineSteps({ dict }: { dict: Dict }) {
  const h = dict.howItWorks;
  return (
    <ol className="divide-y border-y">
      {STEPS.map((key, i) => {
        const limits = thresholds(dict, key);
        return (
          <li key={key} className="grid gap-x-8 gap-y-2 py-5 md:grid-cols-[minmax(0,14rem)_minmax(0,1fr)]">
            <h3 className="flex items-baseline gap-2 text-base font-semibold">
              <StepNumber n={i + 1} />
              {h.steps[key].name}
            </h3>
            <div>
              <p className="max-w-[70ch] text-sm leading-relaxed">
                {fill(h.steps[key].body, { short: PIPELINE.search.shortBandMaxDays })}
              </p>
              {limits.length > 0 && (
                <ul className="mt-3 flex flex-wrap gap-2">
                  {limits.map((text) => (
                    <li key={text} className="rounded-sm border bg-muted/50 px-2 py-1 font-mono text-xs tabular-nums">
                      {text}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </li>
        );
      })}
      {(["ml", "llm"] as const).map((key) => (
        <li key={key} className="grid gap-x-8 gap-y-2 py-5 md:grid-cols-[minmax(0,14rem)_minmax(0,1fr)]">
          <h3 className="text-base font-semibold">
            {h.side[key].name} <AdvisoryTag label={h.advisory} />
          </h3>
          <p className="max-w-[70ch] text-sm leading-relaxed">{fill(h.side[key].body, { value: PIPELINE.rules.mlProbCap })}</p>
        </li>
      ))}
    </ol>
  );
}
