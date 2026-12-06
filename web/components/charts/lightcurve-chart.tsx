"use client";

import type uPlot from "uplot";
import { useMemo } from "react";
import { useI18n } from "@/components/i18n-provider";
import { timeSystem } from "@/lib/check-format";
import { mergeSeries, thinMarks } from "@/lib/chart-data";
import type { LightCurve, Mission } from "@/lib/types";
import { axis, legendValue } from "./axes";
import { UPlotChart, type BuildOptions, type ChartColors } from "./uplot-chart";

const MARK_HEIGHT_PX = 10;
const MARK_MIN_GAP_PX = 3;

function pointSeries(label: string, color: string, size: number): uPlot.Series {
  return {
    label,
    stroke: color,
    fill: color,
    paths: () => null,
    points: { show: true, size, width: 0, stroke: color, fill: color },
    value: legendValue((v) => v.toFixed(5)),
  };
}

/** Short ticks along the top edge for each transit centre, in one canvas pass. */
function drawMarks(times: readonly number[], color: string): (u: uPlot) => void {
  return (u) => {
    const { min, max } = u.scales.x;
    if (min == null || max == null || !times.length) return;
    const { left, top, width } = u.bbox;
    const dpr = devicePixelRatio;
    const kept = thinMarks(times, min, max, width / dpr, MARK_MIN_GAP_PX);
    if (!kept.length) return;
    const ctx = u.ctx;
    ctx.save();
    ctx.strokeStyle = color;
    ctx.lineWidth = Math.max(1, Math.round(dpr));
    ctx.beginPath();
    for (const t of kept) {
      const x = Math.round(u.valToPos(t, "x", true)) + 0.5;
      if (x < left || x > left + width) continue;
      ctx.moveTo(x, top);
      ctx.lineTo(x, top + MARK_HEIGHT_PX * dpr);
    }
    ctx.stroke();
    ctx.restore();
  };
}

/**
 * Binned out-of-transit series plus full-resolution points near transits, with transit centres marked.
 * Time is in the mission's own system (BKJD for Kepler, BTJD for TESS), as lightkurve returns it.
 */
export function LightcurveChart({
  lightcurve,
  mission,
}: {
  lightcurve: Pick<LightCurve, "t" | "f" | "transit_t" | "transit_f" | "transit_times">;
  mission: Mission;
}) {
  const { dict } = useI18n();
  const d = dict.analysis.lightCurve;
  const system = timeSystem(mission);
  const timeAxis = d.timeAxis.replace("{system}", system);
  const { t, f, transit_t, transit_f, transit_times } = lightcurve;

  const data = useMemo(() => mergeSeries(t, f, transit_t, transit_f), [t, f, transit_t, transit_f]);
  const marks = useMemo(
    () => transit_times.filter((v): v is number => typeof v === "number" && Number.isFinite(v)).sort((a, b) => a - b),
    [transit_times],
  );
  const hasTransits = marks.length > 0;

  const build = useMemo<BuildOptions>(
    () => (c: ChartColors) => ({
      scales: { x: { time: false } },
      axes: [axis(c, timeAxis, "x"), axis(c, d.fluxAxis, "y")],
      series: [
        { label: system, value: legendValue((v) => v.toFixed(4)) },
        pointSeries(d.legendBinned, c.observed, 3),
        pointSeries(d.legendTransit, c.emphasis, 2),
      ],
      cursor: { drag: { x: true, y: false, setScale: true } },
      legend: { live: true },
      hooks: { draw: hasTransits ? [drawMarks(marks, c.marks)] : [] },
    }),
    [timeAxis, system, d.fluxAxis, d.legendBinned, d.legendTransit, marks, hasTransits],
  );

  const description = (hasTransits ? d.seriesDescription : d.seriesDescriptionNoTransits)
    .replace("{system}", system)
    .replace("{binned}", String(t.length))
    .replace("{transit}", String(transit_t.length))
    .replace("{marks}", String(marks.length));

  return (
    <UPlotChart
      title={d.seriesTitle}
      description={description}
      resetLabel={d.resetZoom}
      unavailableLabel={d.chartUnavailable}
      data={data}
      build={build}
    />
  );
}
