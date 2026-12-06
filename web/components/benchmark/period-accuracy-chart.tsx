"use client";

import type uPlot from "uplot";
import { useMemo } from "react";
import { axis } from "@/components/charts/axes";
import { UPlotChart, type BuildOptions, type ChartColors } from "@/components/charts/uplot-chart";
import { useI18n } from "@/components/i18n-provider";
import { periodRatioSeries } from "@/lib/benchmark";
import { fill } from "@/lib/template";
import type { BenchmarkRow } from "@/lib/types";

const REFERENCES: { ratio: number; label: string }[] = [
  { ratio: 0.5, label: "0.5×" },
  { ratio: 1, label: "1×" },
  { ratio: 2, label: "2×" },
];

function logTicks(min: number, max: number): number[] {
  const out: number[] = [];
  for (let e = Math.floor(Math.log10(min)); e <= Math.ceil(Math.log10(max)); e++) out.push(10 ** e);
  return out;
}

const tickLabel = (v: number) => (v >= 1 ? String(Math.round(v)) : String(Number(v.toPrecision(1))));

/**
 * Found / catalogue period (log y) against catalogue period (log x) for detected confirmed planets.
 * Test half filled, dev round 5 hollow (in-sample), both in neutral chart colours.
 */
export function PeriodAccuracyChart({ rows }: { rows: readonly BenchmarkRow[] }) {
  const { dict } = useI18n();
  const t = dict.benchmark.period;
  const { data, nTest, nDev } = useMemo(() => periodRatioSeries(rows), [rows]);

  const build = useMemo<BuildOptions>(() => {
    const finite = (a: readonly (number | null | undefined)[]) => a.filter((v): v is number => v != null && v > 0);
    const xs = finite(data[0]);
    const xFirst = data[0][0];
    const xLast = data[0][data[0].length - 1];
    const ys = [...finite(data[1]), ...finite(data[2])];
    const xMin = xs.length ? Math.min(...xs) / 1.5 : 0.5;
    const xMax = xs.length ? Math.max(...xs) * 1.5 : 1000;
    const yMin = Math.min(0.25, ...ys.map((v) => v / 1.5));
    const yMax = Math.max(4, ...ys.map((v) => v * 1.5));
    // Empty before hover, so the legend starts as a plain key (no "--").
    const fmt = (v: number | null) => (v == null ? "" : String(Number(v.toPrecision(6))));

    return (c: ChartColors) => ({
      scales: {
        // A fixed [min, max] array would also override drag-zoom (uPlot re-ranges explicit x limits), so pad
        // only the full extent and let a zoomed window through unchanged.
        x: {
          time: false,
          distr: 3,
          range: (_u: uPlot, min: number, max: number) =>
            min == null || max == null || (min <= xFirst && max >= xLast) ? [xMin, xMax] : [min, max],
        },
        y: { distr: 3, range: [yMin, yMax] },
      },
      axes: [
        { ...axis(c, t.catalogueAxis, "x"), splits: () => logTicks(xMin, xMax).filter((v) => v >= xMin && v <= xMax), values: (_u: uPlot, s: number[]) => s.map(tickLabel) },
        { ...axis(c, t.ratioAxis, "y"), splits: () => logTicks(yMin, yMax).filter((v) => v >= yMin && v <= yMax), values: (_u: uPlot, s: number[]) => s.map(tickLabel) },
      ],
      series: [
        { label: t.catalogueAxis, value: (_u: uPlot, v: number | null) => fmt(v) },
        {
          label: t.test,
          stroke: c.emphasis,
          fill: c.emphasis,
          paths: () => null,
          points: { show: true, size: 6, width: 0, stroke: c.emphasis, fill: c.emphasis },
          value: (_u: uPlot, v: number | null) => fmt(v),
        },
        {
          label: t.dev,
          stroke: c.observed,
          paths: () => null,
          points: { show: true, size: 7, width: 1.25, stroke: c.observed, fill: c.background },
          value: (_u: uPlot, v: number | null) => fmt(v),
        },
      ],
      cursor: { drag: { x: true, y: false, setScale: true } },
      legend: { live: true },
      hooks: {
        // Reference ratios under the points: 1× solid, the 0.5× and 2× aliases dashed.
        drawClear: [
          (u: uPlot) => {
            const ctx = u.ctx;
            const { left, width } = u.bbox;
            ctx.save();
            ctx.font = `${11 * devicePixelRatio}px ${c.font}`;
            ctx.fillStyle = c.axis;
            ctx.textBaseline = "bottom";
            ctx.textAlign = "right";
            for (const ref of REFERENCES) {
              const y = Math.round(u.valToPos(ref.ratio, "y", true)) + 0.5;
              ctx.beginPath();
              ctx.strokeStyle = ref.ratio === 1 ? c.model : c.marks;
              ctx.lineWidth = devicePixelRatio;
              ctx.setLineDash(ref.ratio === 1 ? [] : [4 * devicePixelRatio, 3 * devicePixelRatio]);
              ctx.moveTo(left, y);
              ctx.lineTo(left + width, y);
              ctx.stroke();
              ctx.fillText(ref.label, left + width - 4 * devicePixelRatio, y - 2 * devicePixelRatio);
            }
            ctx.restore();
          },
        ],
      },
    });
  }, [data, t]);

  return (
    <UPlotChart
      title={t.title}
      description={fill(t.description, { test: nTest, dev: nDev })}
      resetLabel={dict.analysis.lightCurve.resetZoom}
      unavailableLabel={dict.analysis.lightCurve.chartUnavailable}
      data={data}
      build={build}
    />
  );
}
