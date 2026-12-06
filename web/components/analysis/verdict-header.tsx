"use client";

import { useI18n } from "@/components/i18n-provider";
import { formatPeriod, formatREarth } from "@/lib/check-format";
import { formatValue } from "@/lib/format";
import { statusTone } from "@/lib/status";
import type { ErrPair, Package } from "@/lib/types";
import { verdictSentence } from "@/lib/verdict";
import { SolarMark } from "./solar-mark";
import { StatusBadge } from "./status-badge";
import { Uncertainty } from "./value-error";

function fill(template: string, values: Record<string, string>) {
  return template.replace(/\{(\w+)\}/g, (_, k: string) => values[k] ?? "");
}

/** Result first: status, one sentence on why, the key numbers, and where the result came from. */
export function VerdictHeader({ pkg }: { pkg: Package }) {
  const { dict, lang } = useI18n();
  const t = dict.analysis;
  const { meta, params, detection, verdict } = pkg;
  const status = verdict.status_code;
  // ISO date straight from the package (no locale formatting: same output on server and client).
  const date = meta.generated_at.slice(0, 10);
  const live = meta.mode === "live";
  const provenance = meta.code_commit
    ? fill(live ? t.provenanceLive : t.provenance, { date, commit: meta.code_commit })
    : fill(live ? t.provenanceLiveNoCommit : t.provenanceNoCommit, { date });

  const depth = formatValue(params.depth_ppm.value, 0);
  const numbers: { label: string; value: string | null; err?: ErrPair | null; solar?: boolean }[] =
    status === "no_signal"
      ? []
      : [
          { label: t.period, value: formatPeriod(params.period_days) },
          {
            label: t.depth,
            value: depth && `${depth} ppm`,
            err: params.depth_ppm.err,
          },
          // Rp depends on the stellar radius, so it carries the same solar-fallback mark as in the parameters table.
          { label: t.planetRadius, value: formatREarth(params.rp_earth), solar: pkg.star.is_fallback },
          { label: t.snr, value: formatValue(detection.snr, 1) },
        ];

  const correction = detection.period_correction;
  const correctionText =
    correction && correction.from_days !== null && correction.to_days !== null
      ? fill(t.periodCorrection[correction.action], {
          from: formatPeriod(correction.from_days) ?? "",
          to: formatPeriod(correction.to_days) ?? "",
        })
      : null;

  return (
    <section aria-labelledby="target-title" className="space-y-5">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <h1 id="target-title" className="text-3xl font-semibold tracking-tight sm:text-4xl">
          {meta.target}
        </h1>
        <StatusBadge tone={statusTone(status)} size="lg">
          {dict.status[status]}
        </StatusBadge>
      </div>

      <p className="max-w-3xl text-lg leading-snug text-pretty sm:text-xl">{verdictSentence(pkg, lang)}</p>

      {numbers.length > 0 && (
        <ul
          aria-label={t.keyNumbers}
          className="grid grid-cols-2 gap-x-8 gap-y-4 border-y py-4 sm:flex sm:flex-wrap sm:gap-x-12"
        >
          {numbers.map((n) => (
            <li key={n.label} className="min-w-0">
              <span className="block text-sm text-muted-foreground">{n.label}</span>
              <span className="mt-0.5 flex items-center gap-1.5 font-mono text-xl tabular-nums">
                {n.value ?? <span className="font-sans text-base text-muted-foreground">{dict.common.notMeasured}</span>}
                {n.value && n.err ? <Uncertainty err={n.err} digits={0} /> : null}
                {n.value && n.solar ? <SolarMark label={t.params.solarWarning} /> : null}
              </span>
            </li>
          ))}
        </ul>
      )}

      {correctionText && <p className="text-sm text-muted-foreground">{correctionText}</p>}

      <p className="text-sm text-muted-foreground">
        <span>{meta.mission}</span>
        <span aria-hidden="true"> · </span>
        <span>{provenance}</span>
      </p>
    </section>
  );
}

