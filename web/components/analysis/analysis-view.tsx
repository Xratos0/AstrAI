"use client";

import { useI18n } from "@/components/i18n-provider";
import type { DemoTarget, Package } from "@/lib/types";
import { ChecksList } from "./checks-list";
import { Downloads } from "./downloads";
import { LlmSection } from "./llm-section";
import { MlPanel } from "./ml-panel";
import { ParamsTable } from "./params-table";
import { StarCard } from "./star-card";
import { TargetPicker } from "./target-picker";
import { VerdictHeader } from "./verdict-header";

/** Static frame where the light-curve charts go; nothing is loading, so nothing pulses. */
function LightCurveFrame() {
  const { dict } = useI18n();
  return (
    <section aria-labelledby="lightcurve-title">
      <h2 id="lightcurve-title" className="text-lg font-semibold tracking-tight">
        {dict.analysis.lightCurve.title}
      </h2>
      <div className="mt-3 flex h-56 items-center justify-center rounded-lg border bg-card sm:h-72">
        <p className="text-sm text-muted-foreground">{dict.analysis.lightCurve.pending}</p>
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
        <TargetPicker current={pkg.meta.slug} targets={targets} />
        <VerdictHeader pkg={pkg} />
      </div>

      <LightCurveFrame />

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

      {detected && <LlmSection llm={pkg.llm} />}
    </div>
  );
}
