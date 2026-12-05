"use client";

import { useI18n } from "@/components/i18n-provider";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { timeSystem } from "@/lib/check-format";
import { formatValue } from "@/lib/format";
import type { Package, ValueWithError } from "@/lib/types";
import { hasUncertainty, Uncertainty } from "./value-error";

interface Row {
  key: string;
  label: string;
  value: number | null;
  digits: number;
  unit?: string;
  /** Present for fitted quantities that carry an uncertainty (null = not measured). */
  fit?: ValueWithError;
  /** Depends on the stellar parameters, so a solar fallback propagates into it. */
  solar?: boolean;
}

/** The solar symbol marks values that inherit the solar-fallback assumption. */
function SolarMark({ label }: { label: string }) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <button
          type="button"
          aria-label={label}
          className="ml-1.5 inline-flex size-6 items-center justify-center rounded-sm align-middle text-foreground outline-none hover:bg-muted focus-visible:ring-2 focus-visible:ring-ring active:bg-accent"
        >
          <span aria-hidden="true" className="text-sm leading-none">
            ☉
          </span>
        </button>
      </TooltipTrigger>
      <TooltipContent>{label}</TooltipContent>
    </Tooltip>
  );
}

export function ParamsTable({ pkg }: { pkg: Package }) {
  const { dict } = useI18n();
  const t = dict.analysis.params;
  const p = pkg.params;
  const fallback = pkg.star.is_fallback;

  const rows: Row[] = [
    { key: "period", label: t.period, value: p.period_days, digits: 5, unit: "d" },
    { key: "t0", label: t.t0, value: p.t0, digits: 5, unit: timeSystem(pkg.meta.mission) },
    { key: "depth", label: t.depth, value: p.depth_ppm.value, digits: 0, unit: "ppm", fit: p.depth_ppm },
    { key: "rp_rs", label: t.rpRs, value: p.rp_rs.value, digits: 4, fit: p.rp_rs },
    { key: "rp_earth", label: t.rpEarth, value: p.rp_earth, digits: 2, unit: "R⊕", solar: true },
    { key: "b", label: t.b, value: p.b.value, digits: 2, fit: p.b },
    { key: "inc", label: t.inclination, value: p.inclination_deg.value, digits: 2, unit: "°", fit: p.inclination_deg },
    { key: "a_rs", label: t.aRs, value: p.a_rs.value, digits: 2, fit: p.a_rs },
    { key: "a_rs_prior", label: t.aRsPrior, value: p.a_rs_prior, digits: 2 },
    { key: "dur", label: t.duration, value: p.duration_hours.value, digits: 2, unit: "h", fit: p.duration_hours },
    { key: "a", label: t.semiMajor, value: p.semi_major_axis_au, digits: 4, unit: "AU" },
    { key: "teq", label: t.teq, value: p.teq_k, digits: 0, unit: "K", solar: true },
    { key: "snr", label: t.snr, value: pkg.detection.snr, digits: 1 },
    { key: "n", label: t.nTransits, value: pkg.detection.n_transits, digits: 0 },
  ];

  return (
    <section aria-labelledby="params-title">
      <h2 id="params-title" className="text-lg font-semibold tracking-tight">
        {t.title}
      </h2>
      <table className="mt-4 w-full border-y text-sm">
        <thead>
          <tr className="border-b text-left text-muted-foreground">
            <th scope="col" className="py-2 pr-3 font-normal">
              {t.parameter}
            </th>
            <th scope="col" className="py-2 pr-3 text-right font-normal">
              {t.value}
            </th>
            <th scope="col" className="py-2 text-left font-normal">
              {t.uncertainty}
            </th>
          </tr>
        </thead>
        <tbody className="divide-y">
          {rows.map((r) => {
            const value = formatValue(r.value, r.digits);
            return (
              <tr key={r.key}>
                <th scope="row" className="py-2 pr-3 text-left font-normal">
                  {r.label}
                  {r.solar && fallback && <SolarMark label={t.solarWarning} />}
                </th>
                <td className="py-2 pr-3 text-right font-mono whitespace-nowrap tabular-nums">
                  {value === null ? (
                    <span className="font-sans text-muted-foreground">{dict.common.notMeasured}</span>
                  ) : (
                    <>
                      {value}
                      {r.unit && <span className="text-muted-foreground"> {r.unit}</span>}
                    </>
                  )}
                </td>
                <td className="py-2 font-mono whitespace-nowrap tabular-nums">
                  {r.fit && value !== null ? (
                    hasUncertainty(r.fit.err) ? (
                      <Uncertainty err={r.fit.err} digits={r.digits} />
                    ) : (
                      <span className="font-sans text-muted-foreground">{dict.common.notMeasured}</span>
                    )
                  ) : null}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className="mt-2 max-w-prose text-xs text-muted-foreground">{t.footnote}</p>
    </section>
  );
}
