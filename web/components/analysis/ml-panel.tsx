"use client";

import { useI18n } from "@/components/i18n-provider";
import { fixed, formatProb } from "@/lib/check-format";
import type { Ml } from "@/lib/types";
import { cn } from "@/lib/utils";

/**
 * Classifier probability and SHAP contributions as horizontal bars around a zero axis.
 * Bars use chart colours (accent toward planet, grey away), never pass/fail hues: the
 * classifier is advisory and must not look like a check result.
 */
export function MlPanel({ ml }: { ml: Ml }) {
  const { dict } = useI18n();
  const t = dict.analysis.ml;
  const features = ml.features
    .filter((f) => typeof f.shap === "number" && Number.isFinite(f.shap))
    .sort((a, b) => Math.abs(b.shap!) - Math.abs(a.shap!));
  const max = Math.max(...features.map((f) => Math.abs(f.shap!)), 1e-9);
  const prob = formatProb(ml.planet_prob);

  return (
    <section aria-labelledby="ml-title" className="rounded-lg border bg-card p-4 sm:p-5">
      <h2 id="ml-title" className="text-lg font-semibold tracking-tight">
        {t.title}
      </h2>
      <p className="mt-1 text-sm leading-relaxed text-muted-foreground">{t.note}</p>

      <p className="mt-3 flex items-baseline gap-2">
        <span className="font-mono text-2xl tabular-nums">{prob ?? dict.common.notMeasured}</span>
        <span className="text-sm text-muted-foreground">{t.probability}</span>
      </p>

      {features.length > 0 && (
        <>
          <h3 className="mt-4 text-sm font-medium">{t.shapTitle}</h3>
          <p className="mt-0.5 text-xs leading-relaxed text-muted-foreground">{t.shapCaption}</p>
          <ul className="mt-3 space-y-1.5">
            {features.map((f) => {
              const shap = f.shap!;
              const width = `${(Math.abs(shap) / max) * 50}%`;
              const label = t.features[f.feature as keyof typeof t.features] ?? f.feature;
              return (
                <li key={f.feature} className="grid grid-cols-[minmax(0,9rem)_minmax(0,1fr)_3rem] items-center gap-2 text-xs">
                  <span className="truncate" title={label}>
                    {label}
                  </span>
                  <span aria-hidden="true" className="relative h-3">
                    <span className="absolute inset-y-0 left-1/2 w-px bg-border" />
                    <span
                      className={cn(
                        "absolute inset-y-0.5 rounded-[1px]",
                        shap >= 0 ? "left-1/2 bg-chart-2" : "right-1/2 bg-chart-4",
                      )}
                      style={{ width }}
                    />
                  </span>
                  <span className="text-right font-mono tabular-nums">
                    {shap >= 0 ? "+" : ""}
                    {fixed(shap, 2)}
                  </span>
                </li>
              );
            })}
          </ul>
        </>
      )}
    </section>
  );
}
