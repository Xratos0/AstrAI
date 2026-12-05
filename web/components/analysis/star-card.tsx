"use client";

import { useI18n } from "@/components/i18n-provider";
import { formatValue } from "@/lib/format";
import type { Star } from "@/lib/types";

export function StarCard({ star }: { star: Star }) {
  const { dict } = useI18n();
  const t = dict.analysis.star;
  const rows = [
    { label: t.teff, value: formatValue(star.teff_k, 0), unit: "K" },
    { label: t.radius, value: formatValue(star.radius_rsun, 3), unit: "R☉" },
    { label: t.mass, value: formatValue(star.mass_msun, 2), unit: "M☉" },
    { label: t.logg, value: formatValue(star.logg, 2), unit: "" },
  ];

  return (
    <section aria-labelledby="star-title" className="rounded-lg border bg-card p-4 sm:p-5">
      <h2 id="star-title" className="text-lg font-semibold tracking-tight">
        {t.title}
      </h2>
      <p className="mt-1 text-sm">
        <span className="text-muted-foreground">{t.source}: </span>
        <span>{t[star.source_kind]}</span>
        {star.source_label && <span className="text-muted-foreground"> ({star.source_label})</span>}
      </p>

      {star.is_fallback && (
        <div role="note" className="mt-3 rounded-md border border-foreground/25 bg-muted p-3 text-sm text-foreground">
          <p className="font-medium">{t.fallbackTitle}</p>
          <p className="mt-0.5 leading-relaxed">{t.fallbackBody}</p>
        </div>
      )}

      <dl className="mt-3 divide-y text-sm">
        {rows.map((r) => (
          <div key={r.label} className="flex items-baseline justify-between gap-4 py-1.5">
            <dt className="text-muted-foreground">{r.label}</dt>
            <dd className="font-mono tabular-nums">
              {r.value === null ? (
                <span className="font-sans text-muted-foreground">{dict.common.notMeasured}</span>
              ) : (
                <>
                  {r.value}
                  {r.unit && <span className="text-muted-foreground"> {r.unit}</span>}
                </>
              )}
            </dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
