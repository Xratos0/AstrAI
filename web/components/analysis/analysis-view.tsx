"use client";

import { useI18n } from "@/components/i18n-provider";
import type { DemoTarget, Package } from "@/lib/types";
import { FoldedChart } from "@/components/charts/folded-chart";
import { LightcurveChart } from "@/components/charts/lightcurve-chart";
import { ChecksList } from "./checks-list";
import { Downloads } from "./downloads";
import { MlPanel } from "./ml-panel";
import { ParamsTable } from "./params-table";
import { RunLiveButton } from "./run-live-button";
import { StarCard } from "./star-card";
import { TargetPicker } from "./target-picker";
import { VerdictHeader } from "./verdict-header";

/** The two charts. Only the arrays they draw cross into the chart components. */
function LightCurveSection({ pkg }: { pkg: Package }) {
  const { dict } = useI18n();
  const { lightcurve, folded, params } = pkg;
  return (
    <section aria-labelledby="lightcurve-title" className="space-y-3">
      <h2 id="lightcurve-title" className="text-lg font-semibold tracking-tight">
        {dict.analysis.lightCurve.title}
      </h2>
      <div className={folded ? "grid gap-4 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]" : undefined}>
        <LightcurveChart
          lightcurve={{
            t: lightcurve.t,
            f: lightcurve.f,
            transit_t: lightcurve.transit_t,
            transit_f: lightcurve.transit_f,
            transit_times: lightcurve.transit_times,
          }}
          mission={pkg.meta.mission}
        />
        {folded && <FoldedChart folded={folded} periodDays={params.period_days} />}
      </div>
    </section>
  );
}

/**
 * The target analysis page body. Order follows the spec: result first, then evidence.
 * A target without a signal shows only the verdict and its light curve.
 */
export function AnalysisView({ pkg, targets }: { pkg: Package; targets: DemoTarget[] }) {
  const detected = pkg.verdict.status_code !== "no_signal";
  return (
    <div className="space-y-10 sm:space-y-12">
      <div className="space-y-6">
        <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-3">
          <TargetPicker current={pkg.meta.slug} targets={targets} />
          <RunLiveButton target={pkg.meta.target} mode={pkg.meta.mode} />
        </div>
        <VerdictHeader pkg={pkg} />
      </div>

      <LightCurveSection pkg={pkg} />

      {detected && (
        <div className="grid gap-10 lg:grid-cols-[minmax(0,1fr)_20rem] lg:gap-12">
          <div className="min-w-0 space-y-10">
            <ChecksList pkg={pkg} />
            <ParamsTable pkg={pkg} />
          </div>
          <div className="min-w-0 space-y-6">
            <StarCard star={pkg.star} />
            {pkg.ml && <MlPanel ml={pkg.ml} />}
            <Downloads slug={pkg.meta.slug} files={pkg.files} />
          </div>
        </div>
      )}
    </div>
  );
}
