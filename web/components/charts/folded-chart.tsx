"use client";

import { useMemo } from "react";
import { useI18n } from "@/components/i18n-provider";
import { mergeSeries, toHours } from "@/lib/chart-data";
import type { Folded } from "@/lib/types";
import { axis, legendValue } from "./axes";
import { UPlotChart, type BuildOptions, type ChartColors } from "./uplot-chart";

/** Phase-folded data (points) and the fitted model (line), x in hours from mid-transit. */
export function FoldedChart({ folded, periodDays }: { folded: Folded; periodDays: number | null }) {
  const { dict } = useI18n();
  const d = dict.analysis.lightCurve;
  const { t, f, model_t, model_f, binned } = folded;

  const data = useMemo(
    () => mergeSeries(toHours(t), f, toHours(model_t ?? []), model_f ?? []),
    [t, f, model_t, model_f],
  );

  const build = useMemo<BuildOptions>(
    () => (c: ChartColors) => ({
      scales: { x: { time: false } },
      axes: [axis(c, d.hoursAxis, "x"), axis(c, d.fluxAxis, "y")],
      series: [
        { label: "h", value: legendValue((v) => v.toFixed(2)) },
        {
          label: binned ? d.legendBinnedObserved : d.legendObserved,
          stroke: c.observed,
          fill: c.observed,
          paths: () => null,
          points: { show: true, size: 3, width: 0, stroke: c.observed, fill: c.observed },
          value: legendValue((v) => v.toFixed(5)),
        },
        {
          label: d.legendModel,
          stroke: c.model,
          width: 2,
          spanGaps: true,
          points: { show: false },
          value: legendValue((v) => v.toFixed(5)),
        },
      ],
      cursor: { drag: { x: true, y: false, setScale: true } },
      legend: { live: true },
    }),
    [d.hoursAxis, d.fluxAxis, d.legendObserved, d.legendBinnedObserved, d.legendModel, binned],
  );

  const description = d.foldedDescription
    .replace("{period}", periodDays == null ? dict.common.notMeasured : String(Number(periodDays.toPrecision(6))))
    .replace("{points}", String(t.length));

  return (
    <UPlotChart
      title={d.foldedTitle}
      note={binned ? d.binnedInPhase : undefined}
      description={description}
      resetLabel={d.resetZoom}
      unavailableLabel={d.chartUnavailable}
      data={data}
      build={build}
    />
  );
}
